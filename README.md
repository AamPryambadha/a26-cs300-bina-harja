# Bina Harja AI Service (`ai-service`)

Layanan **AI Service (FastAPI)** untuk proyek capstone **A26-CS300 — Toko Listrik Bina Harja** (Asah 2026 led by Dicoding supported by GoTo). Layanan ini menangani ekstraksi draf transaksi dari teks bebas (*Smart Text-to-Transaction*), tanya jawab katalog berbasis retrieval + Gemini RAG dengan *fallback* lokal, klasifikasi *intent*, klasifikasi sentimen ulasan pelanggan, serta integrasi bot Telegram (`@bina_harja_ai_bot`).

---

## 1. Informasi Dasar, Deployment & Penyelarasan Rute

- **Repositori GitHub:** `[https://github.com/AamPryambadha/ai-service](https://github.com/AamPryambadha/ai-service)`
- **AI Service Base URL (Lokal):** `[http://127.0.0.1:8000](http://127.0.0.1:8000)`
- **AI Service Base URL (Cloud / Vercel):** `[https://bina-harja-ai-service.vercel.app](https://bina-harja-ai-service.vercel.app)`
- **Swagger / OpenAPI Docs (Lokal):** `[http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)`
- **Swagger / OpenAPI Docs (Cloud / Vercel):** `[https://bina-harja-ai-service.vercel.app/docs](https://bina-harja-ai-service.vercel.app/docs)`
- **Backend Base URL (Lokal / Produksi):** `http://localhost:5000/api/v1` (proxy/integrasi ke `/ai/parse-transaction`, `/ai/ask-catalog`, dan `/ai/analyze-sentiment`)
- **Format Request & Response:** `application/json` (UTF-8), seluruh *key* menggunakan `snake_case`.

### Konfigurasi Variabel Lingkungan
- `GEMINI_API_KEY` *(opsional)*: API key Gemini untuk mengaktifkan sintesis jawaban katalog generatif pada `POST /api/v1/ai/ask-catalog`. Jika belum diatur atau terjadi gangguan/kuota habis, layanan tetap berjalan menggunakan *fallback* lokal berbasis `catalog_master.json`.
- `GEMINI_MODEL` *(opsional)*: Nama model Gemini yang digunakan; standar: `gemini-3.5-flash-lite`.
- `AI_SERVICE_URL` *(untuk bot Telegram)*: *Base URL* AI Service yang dituju oleh skrip *polling* bot (`[http://127.0.0.1:8000](http://127.0.0.1:8000)` untuk lokal atau `[https://bina-harja-ai-service.vercel.app](https://bina-harja-ai-service.vercel.app)` untuk *cloud*).
- `TELEGRAM_BOT_TOKEN` *(untuk bot Telegram)*: Token bot dari `@BotFather` saat menjalankan `python -m src.telegram_bot` di luar lingkungan *serverless* Vercel.

---

## 2. Latar Belakang, Permasalahan & Sumber Data

- **Permasalahan:** Pencatatan penjualan tunai/QRIS dan mutasi stok di Toko Listrik Bina Harja sebelumnya dilakukan manual di buku catatan sehingga rawan selisih hitung dan memakan waktu.
- **Konvensi Produk & Cakupan:** 20 SKU kanonikal (`P0001`–`P0020`), `product_id` bertipe `integer` (`1–20`) selaras dengan *seeding* database Backend dan keluaran Data Science. Nilai uang dan kuantitas menggunakan `integer` tanpa pemisah ribuan/simbol mata uang.
- **Sumber Data & Library:**
  - `data/processed/catalog_master.json` (katalog 20 SKU simulasi/standarisasi domain alat listrik)
  - `data/intent_sentiment_dataset.py` & ulasan simulasi pada `src/train_sentiment_model.py` (label **Dummy / Sintetis**; belum mencakup transkrip operasional riil skala besar)
  - FastAPI, Uvicorn, Scikit-learn, Joblib, serta Google Gemini API (`gemini-3.5-flash-lite`).
- **Batas Tanggung Jawab:** Mutasi stok persisten, pencatatan transaksi final, validasi stok tidak minus, dan penyimpanan riwayat log (`/api/v1/ai/logs`) ditangani oleh **Backend (Express.js + PostgreSQL)**. Saat *input* kurang lengkap (`incomplete`), di luar konteks (`out_of_scope`), atau layanan AI gagal, respons menyertakan `fallback_to_manual: true`.

---

## 3. Kontrak Endpoint AI Service

Rincian penuh kontrak ada di `API_CONTRACT.md` (dengan penyelarasan `product_id` bertipe `integer` `1–20` pada `GET /api/v1/ai/catalog`):

| Endpoint | Metode | Fungsi Utama | Status Domain / Catatan |
| :--- | :---: | :--- | :--- |
| `/health` | `GET` | Cek status layanan & jumlah item katalog termuat | `200 OK` (`catalog_items_loaded: 20`) |
| `/api/v1/ai/catalog` | `GET` | Mengambil daftar 20 produk kanonikal (`P0001`–`P0020`) | `200 OK` (`product_id` integer `1–20`, `sku` string) |
| `/api/v1/ai/parse-transaction` | `POST` | Ekstraksi teks catatan kasir menjadi draf transaksi | `parsed`, `incomplete`, `out_of_scope` |
| `/api/v1/ai/ask-catalog` | `POST` | Tanya jawab katalog, merek, & harga berbasis RAG + Gemini | `answered` + *fallback* lokal otomatis |
| `/api/v1/ai/analyze-sentiment` | `POST` | Klasifikasi sentimen ulasan pelanggan (`positif` / `negatif`) | `analyzed` + `confidence` |

Contoh payload utama:
- **Request `POST /api/v1/ai/parse-transaction`:** `{"raw_text": "jual 2 Philip LED 3W dan 5 Broco Plafon, bayar QRIS", "store_context": {"merchant_name": "Toko Listrik Bina Harja", "allowed_payment_methods": ["Tunai", "QRIS"]}}`
- **Respons `out_of_scope` (`200 OK`):** `status: "out_of_scope"`, `is_complete: false`, `needs_confirmation: false`, `data: null`, `fallback_to_manual: true`.
- **Respons `analyze-sentiment` (`200 OK`):** `status: "analyzed"`, `sentiment: "positif"`, `confidence: 0.61`.

---

## 4. Evaluasi & Perbandingan Model

### 4.1 Klasifikasi Intent (4 Kelas: `transaction`, `catalog_qa`, `out_of_scope`, `unknown`)
- **Dataset & Imbalance:** Pemeriksaan 14.620 baris menunjukkan rasio ketimpangan `5.0` (kategori `Lampu` 3.655 baris vs kategori lain 731–1.462), ditangani melalui *stratified sampling* dan augmentasi *template* (`transaction`: 469, `catalog_qa`: 402, `out_of_scope`: 469, `unknown`: 469).
- **Perbandingan Model (Data Uji 20%):**

| Model / Konfigurasi | Accuracy | Precision | Recall | F1-Score | Keputusan |
| :--- | :---: | :---: | :---: | :---: | :--- |
| TF-IDF (1-gram) + MultinomialNB | 0.9945 | 0.9948 | 0.9947 | 0.9947 | Pembanding |
| TF-IDF (1–2 gram) + LogisticRegression (Tuned) | 1.0000 | 1.0000 | 1.0000 | 1.0000 | Terpilih (`models/intent_classifier.joblib`) |

### 4.2 Klasifikasi Sentimen Ulasan (2 Kelas: `positif` / `negatif`)
- **Evaluasi (`src/train_sentiment_model.py`):** `TF-IDF + LogisticRegression` pada 44 sampel ulasan simulasi dengan *Stratified 5-Fold CV* menghasilkan **Accuracy `0.6364`**, **F1-Score `0.5000`**, dan **5-Fold CV Macro F1 `0.5832`** (`models/sentiment_classifier.joblib`).
- **Keterbatasan:** Data uji intent dan sentimen masih berbasis simulasi/augmentasi *template* (bukan ulasan asli pelanggan toko); ambang `confidence < 0.80` memicu `needs_review: true` untuk verifikasi kasir.

### 4.3 RAG Katalog (`src/rag_engine.py`)
- Menggunakan TF-IDF (*n-gram* 1–2) + *Cosine Similarity* atas `catalog_master.json` yang dipadukan dengan sintesis Gemini (`gemini-3.5-flash-lite`) serta *fallback* lokal deterministik (tanpa *vector database* eksternal agar ringan di *serverless* Vercel).

---

## 5. Status HTTP, Error Handling & Menjalankan Lokal

- `200 OK`: Diproses dengan status domain (`parsed`, `incomplete`, `out_of_scope`, `answered`, atau `analyzed`).
- `400 Bad Request` / `422 Unprocessable Entity`: Input kosong/tidak valid atau gagal validasi skema.
- `503 Service Unavailable`: Artefak model (seperti `sentiment_classifier.joblib`) belum tersedia/belum dilatih; tidak mengembalikan data palsu.
- `429 Too Many Requests` / `500` / `502`: Gangguan layanan AI atau batas kuota; Backend/Frontend mengarahkan pengguna ke form manual (`fallback_to_manual: true`).

```bash
# Menjalankan API lokal
uvicorn src.main:app --reload --port 8000

# Melatih / mengevaluasi model
python -m src.train_intent_models
python -m src.train_sentiment_model

# Menjalankan bot Telegram (opsional)
python -m src.telegram_bot