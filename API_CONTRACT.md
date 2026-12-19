```markdown
# API Contract — AI Service (A26-CS300: Toko Listrik Bina Harja)

Dokumen ini menyelaraskan format komunikasi layanan **AI Service (FastAPI)** dengan kesepakatan data tim dan kontrak API **Backend (Express.js)**, **Frontend (Vite/React)**, **Bot Telegram (`@bina_harja_ai_bot`)**, serta **Data Science** pada proyek **A26-CS300**.

## 1. Informasi Dasar, Deployment & Penyelarasan Rute
- **Repositori GitHub:** `https://github.com/AamPryambadha/ai-service`
- **AI Service Base URL (Lokal):** `http://127.0.0.1:8000`
- **AI Service Base URL (Cloud / Vercel):** `https://bina-harja-ai-service.vercel.app`
- **Swagger / OpenAPI Docs (Lokal):** `http://127.0.0.1:8000/docs`
- **Swagger / OpenAPI Docs (Cloud / Vercel):** `https://bina-harja-ai-service.vercel.app/docs`
- **Backend Base URL (Lokal / Produksi):** `http://localhost:5000/api/v1` (proxy/integrasi ke `/ai/parse-transaction`, `/ai/ask-catalog`, dan `/ai/analyze-sentiment`)
- **Format Request & Response:** `application/json` (UTF-8), seluruh *key* menggunakan `snake_case`.

### Konfigurasi Variabel Lingkungan
- `GEMINI_API_KEY` *(opsional)*: API key Gemini untuk mengaktifkan sintesis jawaban katalog generatif pada `POST /api/v1/ai/ask-catalog`. Jika belum diatur atau terjadi gangguan/kuota habis, layanan tetap berjalan menggunakan *fallback* lokal berbasis `catalog_master.json`.
- `GEMINI_MODEL` *(opsional)*: Nama model Gemini yang digunakan; standar: `gemini-3.5-flash-lite`.
- `AI_SERVICE_URL` *(untuk bot Telegram)*: *Base URL* AI Service yang dituju oleh skrip *polling* bot (`http://127.0.0.1:8000` untuk lokal atau `https://bina-harja-ai-service.vercel.app` untuk *cloud*).
- `TELEGRAM_BOT_TOKEN` *(untuk bot Telegram)*: Token bot dari `@BotFather` saat menjalankan `python -m src.telegram_bot` di luar lingkungan *serverless* Vercel.

## 2. Konvensi Pemetaan Produk & Batas Cakupan Data
- Pemetaan produk memakai 20 SKU kanonikal: `sku` (`P0001`–`P0020`) dan `product_id` bertipe `integer` (`1–20`) sesuai urutan *seeding* database Backend dan keluaran pasca-pemrosesan Data Science.
- Nilai uang dan kuantitas menggunakan bilangan bulat (`integer`) tanpa pemisah ribuan/simbol mata uang.
- Field khusus ekstraksi/operasional AI (`raw_text`, `payment_method`, `confidence`, `needs_review`, `warning_message`) dikelola oleh AI Service / Backend dan tidak dicampur ke dalam JSON keluaran pasca-pemrosesan Data Science.
- Mutasi stok persisten, pencatatan transaksi final, dan validasi stok tidak minus ditangani oleh **Backend (Express.js)** setelah konfirmasi pengguna.
- Saat *input* kurang lengkap (`incomplete`), *out of scope* (`out_of_scope`), atau layanan AI mengalami gangguan/latensi/batas kuota, respons menyertakan `fallback_to_manual: true` agar kasir dapat memakai form manual.

## 3. Endpoint AI Service

### 3.1 `GET /health`
Memeriksa status aktif layanan AI dan jumlah item katalog yang termuat.

**Response (`200 OK`):**
```json
{
  "status": "ok",
  "service": "bina-harja-ai-service",
  "version": "0.2.1",
  "catalog_items_loaded": 20
}
```

### 3.2 `GET /api/v1/ai/catalog`
Mengambil daftar 20 produk kanonikal (`P0001`–`P0020`) beserta harga, kategori, merek, dan *aliases* dari `catalog_master.json`.

**Response (`200 OK`):**
```json
{
  "total": 20,
  "items": [
    {
      "product_id": 1,
      "sku": "P0001",
      "canonical_name": "Philip LED 3W",
      "category": "Lampu",
      "brand": "Philip",
      "product_type": "LED 3W",
      "price": 32500,
      "aliases": ["philip led 3w", "lampu led 3w", "led 3w"]
    }
  ]
}
```

### 3.3 `POST /api/v1/ai/parse-transaction`
Mengekstrak teks catatan kasir menjadi draf transaksi terstruktur, mendeteksi kuantitas yang belum lengkap (`incomplete`), atau menolak input di luar konteks usaha (`out_of_scope`).

**Request Body (`application/json`):**
```json
{
  "raw_text": "jual 2 Philip LED 3W dan 5 Broco Plafon, bayar QRIS",
  "store_context": {
    "merchant_name": "Toko Listrik Bina Harja",
    "allowed_payment_methods": ["Tunai", "QRIS"]
  }
}
```

**Aturan Field & Flag Penting:**
- `product_id`: `integer` (`1–20`) untuk konsumsi langsung Backend / database.
- `sku`: `string` (`P0001–P0020`) sesuai katalog kanonikal.
- `confidence`: `number` (`0.0–1.0`); jika `< 0.80`, maka `needs_review: true` dan `warning_message` diisi peringatan verifikasi kasir.
- `total_amount`: `integer` penjumlahan `subtotal` seluruh item jika semua `quantity` valid; bernilai `null` jika ada item dengan `quantity: null` (`status: "incomplete"`).

**Response — Berhasil & Lengkap (`200 OK`, `status: "parsed"`):**
```json
{
  "status": "parsed",
  "is_complete": true,
  "needs_confirmation": true,
  "message": "Berhasil mengekstrak draf transaksi. Silakan periksa sebelum disimpan.",
  "data": {
    "transaction_type": "sale",
    "payment_method": "QRIS",
    "items": [
      {
        "raw_item_text": "2 philip led 3w",
        "product_id": 1,
        "sku": "P0001",
        "canonical_product_name": "Philip LED 3W",
        "category": "Lampu",
        "quantity": 2,
        "unit_price": 32500,
        "subtotal": 65000,
        "confidence": 0.92,
        "needs_review": false,
        "warning_message": null
      }
    ],
    "total_amount": 65000
  },
  "missing_fields": [],
  "fallback_to_manual": false
}
```

**Response — Informasi Kurang Lengkap (`200 OK`, `status: "incomplete"`):**
```json
{
  "status": "incomplete",
  "is_complete": false,
  "needs_confirmation": true,
  "message": "Jumlah barang belum lengkap. Mohon lengkapi kuantitas sebelum transaksi disimpan.",
  "data": {
    "transaction_type": "sale",
    "payment_method": "Tunai",
    "items": [
      {
        "raw_item_text": "saklar tanam",
        "product_id": 8,
        "sku": "P0008",
        "canonical_product_name": "Bright-G Saklar Tanam 1",
        "category": "Saklar",
        "quantity": null,
        "unit_price": 10000,
        "subtotal": null,
        "confidence": 0.65,
        "needs_review": true,
        "warning_message": "Perlu verifikasi kasir: kecocokan nama produk atau jumlah di bawah ambang batas 0.80."
      }
    ],
    "total_amount": null
  },
  "missing_fields": ["items[0].quantity"],
  "fallback_to_manual": true
}
```

**Response — Di Luar Konteks Usaha (`200 OK`, `status: "out_of_scope"`):**
```json
{
  "status": "out_of_scope",
  "is_complete": false,
  "needs_confirmation": false,
  "message": "Maaf, produk tidak dikenali dalam katalog Toko Listrik Bina Harja atau input di luar konteks transaksi.",
  "data": null,
  "missing_fields": [],
  "fallback_to_manual": true
}
```

### 3.4 `POST /api/v1/ai/ask-catalog`
Menjawab pertanyaan seputar katalog, kategori, merek, dan harga produk berdasarkan `catalog_master.json` (dengan sintesis generatif Gemini bila `GEMINI_API_KEY` dan `GEMINI_MODEL` tersedia, serta *fallback* lokal otomatis).

**Request Body (`application/json`):**
```json
{
  "question": "Ada lampu LED apa saja dan berapa harganya?"
}
```

**Response (`200 OK`):**
```json
{
  "status": "answered",
  "answer": "Informasi produk terkait di Toko Listrik Bina Harja: Philip LED 3W (P0001, kategori Lampu, harga Rp32500); Philip ESSENTIAL 14W (P0002, kategori Lampu, harga Rp65000).",
  "matched_products": [],
  "fallback_to_manual": false
}
```

### 3.5 `POST /api/v1/ai/analyze-sentiment`
Mengklasifikasikan sentimen ulasan atau masukan pelanggan ke dalam 2 kelas (`"positif"` atau `"negatif"`) menggunakan model `sentiment_classifier.joblib`.

**Request Body (`application/json`):**
```json
{
  "review_text": "Lampu LED terang banget dan pelayanan kasir ramah"
}
```

**Response (`200 OK`):**
```json
{
  "status": "analyzed",
  "review_text": "Lampu LED terang banget dan pelayanan kasir ramah",
  "sentiment": "positif",
  "confidence": 0.61
}
```

## 4. Status HTTP & Penanganan Error / Fallback
- `200 OK`: Permintaan diproses dengan status domain (`parsed`, `incomplete`, `out_of_scope`, `answered`, atau `analyzed`).
- `400 Bad Request` / `422 Unprocessable Entity`: Input kosong/tidak valid atau gagal validasi skema.
- `503 Service Unavailable`: Artefak model (seperti `sentiment_classifier.joblib`) belum tersedia/belum dilatih; layanan tidak mengembalikan data palsu.
- `429 Too Many Requests` / `500` / `502`: Gangguan layanan AI atau batas kuota; Backend/Frontend mengarahkan pengguna ke form manual (`fallback_to_manual: true`).
```

### Simpan & Commit Cepat ke `ai-service`
```bash
# Di folder root repositori ai-service
git add API_CONTRACT.md
git commit -m "docs: restore API_CONTRACT.md with integer product_id and fallback rules"
git push origin main
```