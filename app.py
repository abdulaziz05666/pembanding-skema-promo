import pandas as pd
import streamlit as st

st.set_page_config(page_title="Pembanding Skema Promo", layout="wide")

st.title("🏷️ Pembanding Skema Promo")
st.write(
    "Bayangkan kalian punya dua voucher tetapi hanya boleh memakai satu. "
    "Masukkan daftar belanja, atur Promo A dan Promo B (termasuk batas potongan maksimal), "
    "lalu lihat promo mana yang membuat total bayar lebih murah dan **kenapa**."
)

JENIS_PROMO = ["Diskon (%)", "Potongan (Rp)/item"]


# --- FUNGSI BANTU ---
def rupiah(angka: float) -> str:
    """Format angka ke gaya Indonesia: Rp 1.250.000"""
    return f"Rp {angka:,.0f}".replace(",", ".")


def hitung_potongan_item(harga_satuan: float, qty: int, jenis: str, nilai: float, maks_potongan: float) -> float:
    """Total potongan untuk satu baris barang (batas maks berlaku per barang, tidak melebihi subtotal)."""
    subtotal = harga_satuan * qty
    if subtotal <= 0 or nilai <= 0:
        return 0.0

    if jenis == "Diskon (%)":
        potongan = subtotal * (min(nilai, 100.0) / 100.0)
    else:  # Potongan (Rp) per item
        potongan = nilai * qty

    if maks_potongan > 0:
        potongan = min(potongan, maks_potongan)

    return min(potongan, subtotal)


def hitung_promo(items: list, jenis: str, nilai: float, maks: float) -> dict:
    """Hitung ringkasan satu promo untuk seluruh barang."""
    subtotal = potongan = tanpa_batas = 0.0
    terbatas = 0
    for it in items:
        subtotal += it["harga"] * it["qty"]
        pot = hitung_potongan_item(it["harga"], it["qty"], jenis, nilai, maks)
        pot_bebas = hitung_potongan_item(it["harga"], it["qty"], jenis, nilai, 0.0)
        potongan += pot
        tanpa_batas += pot_bebas
        if pot_bebas - pot > 0.5:
            terbatas += 1
    return {
        "subtotal": subtotal,
        "potongan": potongan,
        "potongan_tanpa_batas": tanpa_batas,
        "jumlah_terbatas": terbatas,
        "total": subtotal - potongan,
    }


# --- INISIALISASI DAFTAR BARANG ---
if "daftar_barang" not in st.session_state:
    st.session_state.daftar_barang = [
        {"id": 1, "nama": "Kopi Arabika 500g", "harga": 120000.0, "qty": 1},
        {"id": 2, "nama": "Tumbler Stainless", "harga": 85000.0, "qty": 2},
        {"id": 3, "nama": "Headset Gaming", "harga": 450000.0, "qty": 1},
    ]
if "next_id" not in st.session_state:
    st.session_state.next_id = 4


# --- FORM TAMBAH BARANG ---
with st.expander("➕ Tambah Barang ke Daftar", expanded=False):
    c_nama, c_harga, c_qty, c_btn = st.columns([3, 2, 1, 1.5])
    with c_nama:
        nama_baru = st.text_input("Nama barang", placeholder="Contoh: Keyboard Mechanical")
    with c_harga:
        harga_baru = st.number_input("Harga satuan (Rp)", min_value=0, value=150000, step=5000)
    with c_qty:
        qty_baru = st.number_input("Jumlah", min_value=1, value=1, step=1)
    with c_btn:
        st.write("")
        st.write("")
        if st.button("Tambah", use_container_width=True, type="primary"):
            if nama_baru.strip():
                st.session_state.daftar_barang.append(
                    {
                        "id": st.session_state.next_id,
                        "nama": nama_baru.strip(),
                        "harga": float(harga_baru),
                        "qty": int(qty_baru),
                    }
                )
                st.session_state.next_id += 1
                st.rerun()
            else:
                st.warning("Isi nama barang terlebih dahulu.")


# --- KELOLA DAFTAR BARANG ---
st.subheader("📦 Daftar Belanja")

if not st.session_state.daftar_barang:
    st.info("Belum ada barang di daftar. Tambahkan barang di atas untuk mulai membandingkan.")
    st.stop()

h1, h2, h3, h4, h5 = st.columns([3, 2, 1.2, 2, 0.8])
h1.caption("Nama barang")
h2.caption("Harga satuan (Rp)")
h3.caption("Jumlah")
h4.caption("Subtotal")

for idx, item in enumerate(st.session_state.daftar_barang):
    k1, k2, k3, k4, k5 = st.columns([3, 2, 1.2, 2, 0.8])
    with k1:
        nama_edit = st.text_input("Nama", value=item["nama"], key=f"nama_{item['id']}", label_visibility="collapsed")
    with k2:
        harga_edit = st.number_input(
            "Harga", min_value=0.0, value=float(item["harga"]), step=5000.0, key=f"harga_{item['id']}", label_visibility="collapsed"
        )
    with k3:
        qty_edit = st.number_input(
            "Qty", min_value=1, value=int(item["qty"]), step=1, key=f"qty_{item['id']}", label_visibility="collapsed"
        )
    with k4:
        st.markdown(f"**{rupiah(harga_edit * qty_edit)}**")
    with k5:
        if st.button("🗑️", key=f"hapus_{item['id']}", help="Hapus barang"):
            st.session_state.daftar_barang.pop(idx)
            st.rerun()

    st.session_state.daftar_barang[idx].update({"nama": nama_edit, "harga": harga_edit, "qty": qty_edit})

if st.button("Kosongkan Semua Barang"):
    st.session_state.daftar_barang = []
    st.rerun()

st.divider()


# --- PENGATURAN PROMO A & B ---
st.subheader("⚙️ Atur Promo A dan Promo B")
kol_a, kol_b = st.columns(2)

with kol_a:
    st.markdown("### Promo A")
    jenis_a = st.selectbox("Jenis promo A", JENIS_PROMO, key="jenis_a")
    nilai_a = st.number_input("Nilai promo A", min_value=0.0, value=40.0, step=1.0 if jenis_a == "Diskon (%)" else 5000.0, key="nilai_a")
    maks_a = st.number_input("Maks. potongan per barang (Rp, 0 = tanpa batas)", min_value=0.0, value=50000.0, step=5000.0, key="maks_a")
    if jenis_a == "Diskon (%)" and nilai_a > 100:
        st.warning("Diskon di atas 100% dianggap 100%.")

with kol_b:
    st.markdown("### Promo B")
    jenis_b = st.selectbox("Jenis promo B", JENIS_PROMO, index=1, key="jenis_b")
    nilai_b = st.number_input("Nilai promo B", min_value=0.0, value=25000.0, step=1.0 if jenis_b == "Diskon (%)" else 5000.0, key="nilai_b")
    maks_b = st.number_input("Maks. potongan per barang (Rp, 0 = tanpa batas)", min_value=0.0, value=0.0, step=5000.0, key="maks_b")
    if jenis_b == "Diskon (%)" and nilai_b > 100:
        st.warning("Diskon di atas 100% dianggap 100%.")


# --- KALKULASI UTAMA ---
items = st.session_state.daftar_barang
A = hitung_promo(items, jenis_a, nilai_a, maks_a)
B = hitung_promo(items, jenis_b, nilai_b, maks_b)

rows = []
for it in items:
    sub = it["harga"] * it["qty"]
    pot_a = hitung_potongan_item(it["harga"], it["qty"], jenis_a, nilai_a, maks_a)
    pot_b = hitung_potongan_item(it["harga"], it["qty"], jenis_b, nilai_b, maks_b)
    rows.append(
        {
            "Barang": it["nama"],
            "Harga Satuan": rupiah(it["harga"]),
            "Qty": it["qty"],
            "Subtotal": rupiah(sub),
            "Potongan A": rupiah(pot_a),
            "Net A": rupiah(sub - pot_a),
            "Potongan B": rupiah(pot_b),
            "Net B": rupiah(sub - pot_b),
        }
    )

st.divider()


# --- RINGKASAN & KESIMPULAN ---
st.subheader("📊 Hasil Perbandingan")
m1, m2, m3 = st.columns(3)
m1.metric("Subtotal Belanja", rupiah(A["subtotal"]))
m2.metric("Total Bayar dengan Promo A", rupiah(A["total"]), f"Hemat {rupiah(A['potongan'])}")
m3.metric("Total Bayar dengan Promo B", rupiah(B["total"]), f"Hemat {rupiah(B['potongan'])}")

selisih_total = A["total"] - B["total"]
if abs(selisih_total) < 0.5:
    st.info("⚖️ **Kedua promo menghasilkan total bayar yang sama.**")
else:
    menang = "A" if selisih_total < 0 else "B"
    kalah = "B" if menang == "A" else "A"
    st.success(f"✅ **Promo {menang} lebih hemat {rupiah(abs(selisih_total))}.**")

    # --- PENJELASAN OTOMATIS ---
    data = {"A": A, "B": B}
    alasan = [
        f"Promo {menang} memberi potongan {rupiah(data[menang]['potongan'])}, "
        f"sedangkan Promo {kalah} memberi {rupiah(data[kalah]['potongan'])}."
    ]

    for kode in ("A", "B"):
        hilang = data[kode]["potongan_tanpa_batas"] - data[kode]["potongan"]
        if hilang > 0.5:
            alasan.append(
                f"Promo {kode} terkena batas maksimal pada {data[kode]['jumlah_terbatas']} barang, "
                f"sehingga kehilangan potongan {rupiah(hilang)}."
            )

    st.markdown("**💡 Kenapa hasilnya begitu?**")
    for teks in alasan:
        st.markdown(f"- {teks}")


# --- TABEL RINCIAN & EKSPOR CSV ---
st.subheader("🧾 Rincian Per Barang")
df_rincian = pd.DataFrame(rows)
st.dataframe(df_rincian, use_container_width=True, hide_index=True)

csv_data = df_rincian.to_csv(index=False).encode("utf-8")
st.download_button(
    label="⬇️ Unduh Rincian (CSV)",
    data=csv_data,
    file_name="perbandingan_promo.csv",
    mime="text/csv",
)
