# Dataset awal (sebelum penyeimbangan kelas / augmentasi)
RAW_INTENT_SAMPLES = [
    # transaction (12 sampel)
    ("jual 2 Philip LED 3W bayar tunai", "transaction"),
    ("beli 5 Broco Plafon bayar QRIS", "transaction"),
    ("order kabel eterna 10 meter cash", "transaction"),
    ("transaksi 1 MCB Schneider 6A tunai", "transaction"),
    ("beli 3 saklar tanam bright-g bayar qris", "transaction"),
    ("jual 4 baterai alkaline aa tunai", "transaction"),
    ("beli stop kontak uticon 2 pcs cash", "transaction"),
    ("pesan solder dekko 40w 1 unit qris", "transaction"),
    ("jual 6 fitting lampu broco bayar tunai", "transaction"),
    ("beli remote joker multi 2 buah qris", "transaction"),
    ("transaksi 3 steker arde morgen tunai", "transaction"),
    ("beli antena digital aoki 1 unit cash", "transaction"),
    # catalog_qa (8 sampel)
    ("harga lampu philip led 3w berapa", "catalog_qa"),
    ("apa saja daftar saklar yang tersedia", "catalog_qa"),
    ("jual kabel merk apa saja", "catalog_qa"),
    ("cek katalog produk kategori lampu", "catalog_qa"),
    ("berapa harga mcb schneider", "catalog_qa"),
    ("ada stok baterai alkaline tidak", "catalog_qa"),
    ("spesifikasi dan tipe stop kontak yang ada", "catalog_qa"),
    ("rekomendasi lampu led paling terang", "catalog_qa"),
    # out_of_scope (6 sampel)
    ("bagaimana cara membuat nasi goreng spesial", "out_of_scope"),
    ("prakiraan cuaca dan hujan hari ini", "out_of_scope"),
    ("film apa yang sedang tayang di bioskop", "out_of_scope"),
    ("obat apa yang bagus untuk sakit kepala", "out_of_scope"),
    ("buatkan puisi pendek tentang senja", "out_of_scope"),
    ("apakah harga bitcoin sedang naik hari ini", "out_of_scope"),
    # unknown (4 sampel - kelas minoritas)
    ("tes", "unknown"),
    ("halo", "unknown"),
    ("...", "unknown"),
    ("cek123", "unknown"),
]

# Tambahan sampel augmentasi untuk menyeimbangkan kelas minoritas & variasi bahasa kasir
AUGMENTED_INTENT_SAMPLES = [
    ("catalog_qa", "merek fitting lampu apa yang ready"),
    ("catalog_qa", "daftar harga steker dan terminal"),
    ("catalog_qa", "produk solder ada tipe apa saja"),
    ("catalog_qa", "berapa harga remote tv multi"),
    ("out_of_scope", "siapa pemenang pertandingan bola tadi malam"),
    ("out_of_scope", "berita terbaru pemilu hari ini"),
    ("out_of_scope", "cara memasak rendang daging sapi empuk"),
    ("out_of_scope", "buatkan cerpen fiksi ilmiah ke mars"),
    ("out_of_scope", "rekomendasi tempat wisata di wonosobo"),
    ("out_of_scope", "jadwal kereta api menuju yogyakarta"),
    ("unknown", "oke"),
    ("unknown", "permisi"),
    ("unknown", "abcd"),
    ("unknown", "hmm"),
    ("unknown", "ya"),
    ("unknown", "sip"),
    ("unknown", "tolong"),
    ("unknown", "bantu"),
]

# Dataset terpisah (unseen test set) untuk evaluasi F1-score
TEST_INTENT_SAMPLES = [
    ("jual 3 Philip ESSENTIAL 14W bayar QRIS", "transaction"),
    ("beli 2 saklar gantung meiko tunai", "transaction"),
    ("order 4 morgen terminal 1l cash", "transaction"),
    ("transaksi 1 luby led 30w qris", "transaction"),
    ("harga kabel supreme berapa per meter", "catalog_qa"),
    ("apa saja produk merek broco di toko", "catalog_qa"),
    ("daftar produk kategori mcb dan harga", "catalog_qa"),
    ("ada jual antena tv digital tidak", "catalog_qa"),
    ("resep ayam goreng lengkuas renyah", "out_of_scope"),
    ("prediksi skor liga inggris malam ini", "out_of_scope"),
    ("harga emas antam hari ini berapa", "out_of_scope"),
    ("buatkan pantun lucu untuk teman", "out_of_scope"),
    ("hai", "unknown"),
    ("xyz", "unknown"),
    ("test", "unknown"),
    ("...", "unknown"),
]

# Dataset model tambahan: Analisis Sentimen Pelanggan (2 kelas: positif / negatif)
SENTIMENT_TRAIN_SAMPLES = [
    ("lampu philips terang banget dan awet dipakai", "positif"),
    ("pelayanan kasir cepat ramah dan harga terjangkau", "positif"),
    ("kabel tebal kualitas bagus sesuai pesanan", "positif"),
    ("stok alat listrik lengkap mudah dicari", "positif"),
    ("saklar broco kokoh pemasangan gampang", "positif"),
    ("transaksi praktis pakai qris langsung beres", "positif"),
    ("baterai tahan lama pengiriman sangat cepat", "positif"),
    ("stop kontak aman tidak panas saat dipakai", "positif"),
    ("lampu baru dipasang dua hari sudah mati redup", "negatif"),
    ("antrean lama pencatatan manual bikin salah hitung", "negatif"),
    ("barang yang dicari sering kosong stok habis", "negatif"),
    ("kabel tipis mudah panas kurang memuaskan", "negatif"),
    ("harga kurang jelas dan struk sering keliru", "negatif"),
    ("steker longgar saat dicolokkan ke stop kontak", "negatif"),
    ("pelayanan lambat menunggu lama di kasir", "negatif"),
    ("remote multi susah disambungkan ke tv", "negatif"),
]

SENTIMENT_TEST_SAMPLES = [
    ("lampu led sangat terang dan hemat listrik", "positif"),
    ("kasir ramah proses bayar cepat dan akurat", "positif"),
    ("kualitas mcb bagus original dan terpercaya", "positif"),
    ("barang cepat rusak baru dipakai sebentar mati", "negatif"),
    ("stok barang sering kosong dan hitungannya salah", "negatif"),
    ("kualitas fitting kurang bagus mudah kendor", "negatif"),
]