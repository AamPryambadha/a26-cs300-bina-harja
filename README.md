# a26-cs300-bina-harja
Capstone Project A26-CS300 - Sistem Pencatatan Transaksi dan Inventaris Pintar Berbasis AI dan Analisis Data untuk Optimalisasi Restok Toko Listrik Bina Harja

Gen AI – Smart Text-to-Transaction (PJ: Najib Alfa Rojaya)
0. Data

bina_harja_dataset.csv berisi data penjualan/stok (14.620 baris, 20 produk, 2022-01-01 s.d. 2024-01-01), bukan teks berlabel. Karena itu dataset intent dibuat sintetis (make_dataset.py) dari 20 nama produk tersebut: variasi alias, singkatan (rb, w), angka dalam kata, huruf kapital, dan typo ringan.

5 intent: tambah_item, hapus_item, cek_stok, cek_harga, bayar
Train: 3.606 kalimat (template set A). Test: 377 kalimat dengan struktur kalimat berbeda (template set B) dan tidak ada yang sama persis dengan train.
Keterbatasan: data sintetis, bukan ucapan kasir asli. Distribusi kelas sengaja dibuat tidak seimbang. Test set sebaiknya diganti/ditambah kalimat tulisan manual tim.
1. Pemeriksaan data tidak seimbang
Intent	Jumlah (train)
tambah_item	1596
cek_harga	849
cek_stok	666
bayar	346
hapus_item	149

Rasio kelas terbesar : terkecil = 10,7 : 1. Grafik: class_distribution.png. Penanganan yang dibandingkan: tanpa penanganan, class_weight=balanced, dan random oversampling (hanya pada data latih, dilakukan setelah pemisahan validasi/test agar tidak bocor).

2. Preprocessing dan model awal

Preprocessing (clean() di train_intent.py): lowercase, "100rb/20.000" menjadi angka, angka kata ("dua") menjadi digit, normalisasi singkatan (watt→w, batre→baterai, dll.), hapus simbol. Fitur: TF-IDF kata (1-2 gram) + TF-IDF karakter (2-5 gram, tahan typo). 5 intent (syarat minimal 4 terpenuhi).

3. Perbandingan model (validasi 20% dari train, metrik sama)
Model	Acc	Macro-F1	F1 hapus_item
LR tanpa penanganan	0,9958	0,9914	0,9655
LR + class_weight	0,9972	0,9925	0,9655
LR + oversampling	0,9986	0,9963	0,9831
LinearSVC + class_weight	0,9972	0,9925	0,9655
ComplementNB	0,9945	0,9907	0,9655

Model terbaik: LR + oversampling (Macro-F1 tertinggi dan terbaik pada kelas minoritas). Selisih antar model kecil karena validasi memakai template yang sama dengan train, jadi skor ini terlalu optimis. Pemilihan model sebaiknya dibaca bersama hasil test di bawah.

7. Hasil uji (test, template berbeda) – dijalankan sekali

Accuracy 0,891, Macro-F1 0,861.

Intent	Precision	Recall	F1	n
bayar	1,000	0,674	0,806	43
cek_harga	0,989	0,989	0,989	90
cek_stok	1,000	0,671	0,803	70
hapus_item	0,765	0,867	0,812	15
tambah_item	0,814	0,994	0,895	159

Confusion matrix: confusion_matrix.png. Daftar salah prediksi: test_errors.csv. Analisis: 33 dari 41 kesalahan adalah cek_stok/bayar yang diprediksi tambah_item. Penyebabnya kosakata baru yang tidak ada di data latih ("kosong", "lunasin", "uangnya"). Model belum paham makna, baru mengenali pola kata. Perbaikan: tambah variasi kata dan data kasir asli (tugas no. 6).

Status
[x] No. 1 imbalance, No. 2 model awal, No. 3 perbandingan, No. 7 uji (versi awal)
[ ] No. 4 model sentimen (butuh dataset ulasan), No. 5 REST API, No. 6 peningkatan (augmentasi/tuning)
