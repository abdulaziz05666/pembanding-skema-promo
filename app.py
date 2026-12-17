import sqlite3
from contextlib import closing

import numpy as np
import pandas as pd
import streamlit as st
from scipy.optimize import brentq


def rupiah(angka):
    return f"Rp {angka:,.0f}".replace(",", ".")


class Database:
    """SQLite: tabel daftar (1) -> barang (banyak) dan riwayat (banyak)."""

    def __init__(self, path="promo.db"):
        self.path = path
        with closing(sqlite3.connect(path)) as con:
            con.executescript("""
                CREATE TABLE IF NOT EXISTS daftar(
                    id INTEGER PRIMARY KEY, nama TEXT NOT NULL UNIQUE);
                CREATE TABLE IF NOT EXISTS barang(
                    id INTEGER PRIMARY KEY,
                    daftar_id INTEGER NOT NULL REFERENCES daftar(id) ON DELETE CASCADE,
                    nama TEXT NOT NULL, harga REAL CHECK(harga >= 0),
                    jumlah INTEGER CHECK(jumlah >= 1));
                CREATE TABLE IF NOT EXISTS riwayat(
                    id INTEGER PRIMARY KEY,
                    daftar_id INTEGER NOT NULL REFERENCES daftar(id) ON DELETE CASCADE,
                    waktu TEXT DEFAULT (datetime('now','localtime')),
                    total_a REAL, total_b REAL, hasil TEXT);
            """)
        if self.baca("SELECT * FROM daftar").empty:
            i = self.jalankan("INSERT INTO daftar(nama) VALUES(?)", ("Belanja Contoh",))
            self.simpan_barang(i, pd.DataFrame(
                [("Kopi Arabika 500g", 120000, 1), ("Tumbler Stainless", 85000, 2),
                 ("Headset Gaming", 450000, 1)], columns=["nama", "harga", "jumlah"]))

    def _connect(self):
        con = sqlite3.connect(self.path)
        con.execute("PRAGMA foreign_keys = ON")
        return con

    def baca(self, sql, params=()):
        with closing(self._connect()) as con:
            return pd.read_sql_query(sql, con, params=params)

    def jalankan(self, sql, params=()):
        with closing(self._connect()) as con, con:
            return con.execute(sql, params).lastrowid

    def simpan_barang(self, daftar_id, df):
        data = [(daftar_id, str(r.nama), float(r.harga), int(r.jumlah)) for r in df.itertuples()]
        with closing(self._connect()) as con, con:
            con.execute("DELETE FROM barang WHERE daftar_id=?", (daftar_id,))
            con.executemany("INSERT INTO barang(daftar_id,nama,harga,jumlah) VALUES(?,?,?,?)", data)


class Promo:
    """Kelas induk. Turunan hanya mengganti rumus potongan_awal."""

    def __init__(self, nilai, maks=0.0):
        self.nilai, self.maks = nilai, maks

    def potongan_awal(self, harga, jumlah, nilai):
        raise NotImplementedError

    def potongan(self, harga, jumlah, nilai=None, pakai_batas=True):
        nilai = self.nilai if nilai is None else nilai
        pot = self.potongan_awal(harga, jumlah, nilai)
        if pakai_batas and self.maks > 0:
            pot = np.minimum(pot, self.maks)
        return np.minimum(pot, harga * jumlah)


class PromoDiskon(Promo):
    def potongan_awal(self, harga, jumlah, nilai):
        return harga * jumlah * min(nilai, 100) / 100


class PromoPotongan(Promo):
    def potongan_awal(self, harga, jumlah, nilai):
        return nilai * jumlah


JENIS_PROMO = {"Diskon (%)": PromoDiskon, "Potongan (Rp)/item": PromoPotongan}


def nilai_setara(promo, harga, jumlah, target):
    """SciPy: nilai promo terkecil agar total potongannya menyamai target."""
    atas = 100.0 if isinstance(promo, PromoDiskon) else float(harga.max())

    def f(v):
        return promo.potongan(harga, jumlah, v).sum() - target + 0.5

    return brentq(f, 0.0, atas) if f(atas) >= 0 else None


st.set_page_config(page_title="Pembanding Skema Promo", layout="wide")
st.title("🏷️ Pembanding Skema Promo")
st.write("Dua voucher, hanya boleh pakai satu. Lihat mana yang lebih murah dan **kenapa**.")
db = Database()

# ---------- CRUD daftar belanja ----------
with st.sidebar:
    st.header("Daftar belanja")
    baru = st.text_input("Nama daftar baru").strip()
    if st.button("Buat daftar") and baru:
        try:
            db.jalankan("INSERT INTO daftar(nama) VALUES(?)", (baru,))
            st.rerun()
        except sqlite3.IntegrityError:
            st.warning("Nama sudah dipakai.")
    daftar = db.baca("SELECT * FROM daftar ORDER BY id")
    if daftar.empty:
        st.stop()
    nama_daftar = dict(zip(daftar.id.tolist(), daftar.nama))
    did = st.selectbox("Pilih daftar", list(nama_daftar), format_func=nama_daftar.get)
    ubah = st.text_input("Ganti nama", nama_daftar[did], key=f"ubah{did}").strip()
    if st.button("Simpan nama") and ubah:
        try:
            db.jalankan("UPDATE daftar SET nama=? WHERE id=?", (ubah, did))
            st.rerun()
        except sqlite3.IntegrityError:
            st.warning("Nama sudah dipakai.")
    if st.button("Hapus daftar ini"):
        db.jalankan("DELETE FROM daftar WHERE id=?", (did,))
        st.rerun()

# ---------- CRUD barang ----------
st.subheader("📦 Barang")
st.caption("Tambah di baris kosong, ubah langsung di tabel, hapus dengan mencentang baris. Lalu klik Simpan.")
awal = db.baca("SELECT nama, harga, jumlah FROM barang WHERE daftar_id=? ORDER BY id", (did,))
awal = awal.astype({"nama": "object", "harga": "float", "jumlah": "int"})
edit = st.data_editor(
    awal, num_rows="dynamic", hide_index=True, key=f"editor{did}",
    column_config={
        "nama": st.column_config.TextColumn("Nama barang", required=True),
        "harga": st.column_config.NumberColumn("Harga satuan (Rp)", min_value=0, required=True),
        "jumlah": st.column_config.NumberColumn("Jumlah", min_value=1, step=1, default=1, required=True),
    })
df = edit.dropna()
df = df[df.nama.astype(str).str.strip() != ""]
if st.button("Simpan barang", type="primary"):
    db.simpan_barang(did, df)
    del st.session_state[f"editor{did}"]
    st.rerun()
if df.empty:
    st.info("Tambahkan barang untuk mulai membandingkan.")
    st.stop()

# ---------- Pengaturan promo ----------
promo = {}
for kolom, kode, idx, maks_awal in zip(st.columns(2), "AB", (0, 1), (50000.0, 0.0)):
    with kolom:
        st.subheader(f"Promo {kode}")
        jenis = st.selectbox("Jenis", list(JENIS_PROMO), index=idx, key=f"jenis{kode}")
        persen = jenis == "Diskon (%)"
        nilai = st.number_input("Nilai", min_value=0.0, value=40.0 if persen else 25000.0,
                                step=1.0 if persen else 5000.0, key=f"nilai{kode}{persen}")
        maks = st.number_input("Maks. potongan per barang (0 = tanpa batas)", min_value=0.0,
                               value=maks_awal, step=5000.0, key=f"maks{kode}")
        promo[kode] = JENIS_PROMO[jenis](nilai, maks)

# ---------- Perhitungan (NumPy) ----------
harga = df.harga.to_numpy(dtype=float)
jumlah = df.jumlah.to_numpy(dtype=float)
subtotal = harga * jumlah
pot = {k: p.potongan(harga, jumlah) for k, p in promo.items()}
total = {k: float(subtotal.sum() - v.sum()) for k, v in pot.items()}

st.subheader("📊 Hasil")
m1, m2, m3 = st.columns(3)
m1.metric("Subtotal", rupiah(subtotal.sum()))
for m, k in ((m2, "A"), (m3, "B")):
    m.metric(f"Total bayar Promo {k}", rupiah(total[k]), f"Hemat {rupiah(pot[k].sum())}")

selisih = total["A"] - total["B"]
if abs(selisih) < 0.5:
    hasil = "Seri"
    st.info("Kedua promo menghasilkan total bayar yang sama.")
else:
    menang, kalah = ("A", "B") if selisih < 0 else ("B", "A")
    hasil = f"Promo {menang} lebih hemat {rupiah(abs(selisih))}"
    st.success(f"✅ {hasil}")
    st.markdown(f"- Potongan Promo {menang} {rupiah(pot[menang].sum())}, "
                f"Promo {kalah} {rupiah(pot[kalah].sum())}.")
    v = nilai_setara(promo[kalah], harga, jumlah, pot[menang].sum())
    if v is None:
        st.markdown(f"- Dengan batas sekarang, Promo {kalah} tidak bisa menyamai Promo {menang}.")
    else:
        teks = f"{v:.1f}%" if isinstance(promo[kalah], PromoDiskon) else f"{rupiah(v)} per item"
        st.markdown(f"- Agar menyamai, nilai Promo {kalah} harus sekitar **{teks}**.")

for k, p in promo.items():
    bebas = p.potongan(harga, jumlah, pakai_batas=False)
    kena = int(np.sum(bebas - pot[k] > 0.5))
    if kena:
        st.markdown(f"- Promo {k} terkena batas pada {kena} barang, "
                    f"kehilangan potongan {rupiah(np.sum(bebas - pot[k]))}.")

rincian = pd.DataFrame({
    "Barang": df.nama.to_numpy(), "Harga": harga, "Jumlah": jumlah.astype(int),
    "Subtotal": subtotal, "Potongan A": pot["A"], "Net A": subtotal - pot["A"],
    "Potongan B": pot["B"], "Net B": subtotal - pot["B"]})
st.dataframe(rincian, hide_index=True)
st.download_button("⬇️ Unduh CSV", rincian.to_csv(index=False), "perbandingan_promo.csv", "text/csv")

# ---------- Riwayat ----------
st.subheader("🕘 Riwayat")
if st.button("Simpan hasil ke riwayat"):
    db.jalankan("INSERT INTO riwayat(daftar_id,total_a,total_b,hasil) VALUES(?,?,?,?)",
                (did, total["A"], total["B"], hasil))
riwayat = db.baca("""SELECT r.id, d.nama AS daftar, r.waktu, r.total_a, r.total_b, r.hasil
                     FROM riwayat r JOIN daftar d ON d.id = r.daftar_id ORDER BY r.id DESC""")
st.dataframe(riwayat, hide_index=True)
if not riwayat.empty:
    hapus = st.selectbox("ID riwayat", riwayat.id.tolist())
    if st.button("Hapus riwayat"):
        db.jalankan("DELETE FROM riwayat WHERE id=?", (hapus,))
        st.rerun()
