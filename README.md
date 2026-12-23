# Sensereine: Analisis Kepercayaan Publik & Explainable AI Kosmetik Halal UMKM

Aplikasi **NLP** berbasis **IndoBERT** (`indobenchmark/indobert-base-p1`) dan **Explainable AI (`PartitionSHAP`)** untuk menganalisis tingkat kepercayaan publik (`High Trust`, `Moderate Trust`, `Low Trust`) terhadap komunikasi produk **5 brand kosmetik lokal** (`Roro Mendut`, `Envygreen`, `Raiku Beauty`, `Bio Beauty Lab`, `Kleveru Organics`), lalu menyusun **saran komunikasi & branding praktis untuk pelaku UMKM**. Kelima brand memiliki produk di direktori sertifikat halal BPJPH; bukti per brand, termasuk yang belum ditemukan, ada di [registri](./docs/registri-halal-umkm.md).

## Arsitektur Inti
1. **Tiga model IndoBERT *single-task*** (sentimen, 7 aspek, tingkat kepercayaan), masing-masing dilatih terpisah dengan **Focal Loss** ($\gamma = 2,0$) berbobot kelas, 128 token, dan AdamW `2e-5` sesuai CD-3. Diuji sekali pada `3.896` ulasan `test.csv`:

   | Model | Accuracy | Macro F1 | Target >= 85% | Kata penting vs acak |
   | --- | --- | --- | --- | --- |
   | Tingkat kepercayaan | 92,20% | 85,38% | tercapai | 0,3124 vs 0,0465 |
   | Sentimen | 92,76% | 67,22% | belum tercapai | 0,1549 vs 0,0224 |
   | 7 aspek komunikasi | 98,59% (`1 - Hamming Loss`) | 81,64% | belum tercapai | 0,1512 vs 0,0251 |

   - **Sumber label:** *silver label* dari rubrik teks, bukan label manusia. Accuracy tinggi pada sentimen dan aspek dipengaruhi data yang timpang, jadi baca Macro F1. Rincian per kelas: [`models/evaluation_metrics.json`](./models/evaluation_metrics.json) dan [`docs/log/`](./docs/log/).
   - **Data:** `19.485` ulasan dari `188` produk pada 5 brand. Split bersama 70/10/20: `13.633` latih, `1.948` validasi, `3.896` uji. Model aspek mendapat tambahan `1.554` ulasan arsip brand lain, khusus untuk latih.
   - **Di dashboard:** proporsi kepercayaan, sentimen, dan jumlah aspek berasal dari prediksi model yang disimpan di katalog (`19.485 / 19.485` ulasan). Aturan teks menentukan arah positif atau keluhan tiap aspek serta jumlah ulasan yang membahas Halal dan BPOM.
2. **XAI tunggal (`PartitionSHAP`)** untuk ketiga model, dengan cache terpisah per model. Kolom terakhir tabel membandingkan penurunan keyakinan saat 5 kata terpenting dihapus dengan saat kata acak sejumlah yang sama dihapus, pada `400` ulasan uji acak.
3. **Deteksi kalimat Halal kontekstual & ekstraksi klausa 7 aspek komunikasi**: menyorot kalimat utuh yang membahas status/sertifikasi/kenyamanan ibadah tanpa menyamaratakan pujian umum (*"bagus"*, *"ori"*) atau kiasan (*"susuk halal"*), serta memecah klausa kontras untuk memetakan **7 Aspek Komunikasi ke 3 Dimensi Kepercayaan Publik** (Tabel 3.1 CD-3: `Kualitas dan keamanan produk` [`Kualitas`, `Keamanan`, `BPOM`]; `Integritas klaim kehalalan` [`Kehalalan`, `Sertifikasi Halal`, `Klaim Produk`]; `Transparansi dan responsivitas` [`Transparansi Informasi`]) dengan pemisahan arah `Kepercayaan tinggi` vs `Ragu atau keluhan` terdeduplikasi per ulasan (`./backend/services/communication_aspects.py`).
4. **Alur Web UI 3 Tingkat Bahasa UMKM**: Tingkat 1 (`/` Direktori 5 Brand UMKM), Tingkat 2 (`/{brand}/produk` Daftar Produk & Penjelasan Kepercayaan + Cuplikan Ulasan Brand dengan tag aspek), dan Tingkat 3 (`/{brand}/produk/{produk}-review` 2 Panel Konklusi Kepercayaan & Halal/BPOM + Panel `Grafik Tiga Dimensi Kepercayaan` & Sub-Ringkasan 7 Aspek + Daftar Ulasan Bersorotan dengan tag aspek), bebas istilah teknis ML/XAI.

Daftar fitur lengkap: [`docs/feature-list.md`](./docs/feature-list.md).

## Struktur Direktori
```text
Kosmetik Halal/
├── .agents/                            # Aturan & 12 skill AI agent (.claude/skills = junction)
├── backend/
│   ├── __init__.py
│   ├── main.py                         # Server FastAPI: mode publik (bawaan) atau development
│   ├── config.py                       # Satu-satunya sumber path data/used/ & models/ (membaca .env)
│   ├── api/
│   │   ├── answer_cache.py             # Jawaban data yang disimpan di memori & dipakai bersama pengunjung
│   │   ├── browser_protection.py       # Aturan browser: tolak skrip asing & penempelan di situs lain
│   │   ├── data_links.py               # Alamat data acak /x/... yang kedaluwarsa & batas permintaan
│   │   └── routes.py                   # Data halaman & endpoint khusus pengembangan: health, page, brands, brand-reviews, overview, products, product-detail, review-words, evaluation
│   └── services/
│       ├── __init__.py
│       ├── aspect_lexicon.py           # Pemetaan baku Tabel 3.1 & leksikon regex 7 aspek komunikasi
│       ├── sentiment_annotator.py      # Rubrik silver label sentimen dari teks (tanpa rating)
│       ├── dataset_builder.py          # Anotasi katalog (trust, sentimen, 7 aspek)
│       ├── dataset_splits.py           # Split bersama 70/10/20 & data latih arsip khusus aspek
│       ├── aspect_polarity.py          # Pembeda keluhan produk vs kondisi kulit awal, membaik, atau negasi
│       ├── catalog_queries.py          # Query direktori brand, daftar produk & penjelasan bahasa UMKM
│       ├── communication_aspects.py    # Pemecah klausa kontras & arah 7 aspek
│       ├── aspect_summary.py           # Agregasi 7 aspek ke 3 dimensi & tag kartu ulasan
│       ├── trust_summary.py            # Proporsi kepercayaan dari prediksi (Persamaan 12)
│       ├── sentiment_summary.py        # Proporsi sentimen & aspek paling dibahas
│       ├── period_filter.py            # Saringan periode ulasan (WIB)
│       ├── preprocessor.py             # Cleaning teks, emotikon -> kata, typo & slang
│       ├── halal_detector.py           # Deteksi kalimat Halal, BPOM, & isu keamanan kontekstual
│       ├── product_detail_service.py   # Perakitan detail produk Tingkat 3 & penyimpanan POST /products
│       ├── page_urls.py                # Alamat /{brand}/produk/{produk}-review dari nama katalog
│       ├── review_presenter.py         # Nama tersamar, jenis kulit, & sorotan teks ulasan
│       ├── trust_annotator.py          # Rubrik label 3 kelas Trust
│       ├── model_targets.py            # Label, folder, & ambang ketiga model
│       ├── indobert_training.py        # Latihan satu target dengan early stopping
│       ├── indobert_evaluation.py      # Evaluasi satu target pada test.csv
│       ├── indobert_model.py           # Pemuatan model & inferensi
│       ├── catalog_inference.py        # Kolom prediksi & keyakinan (Tabel 3.4)
│       ├── indobert_utils.py           # Class-Weighted Focal Loss, Dataset, & helper tokenisasi
│       ├── xai_explainer.py            # PartitionSHAP model kepercayaan & cache
│       ├── xai_targets.py              # PartitionSHAP model sentimen & aspek, cache terpisah
│       ├── xai_fidelity.py             # Uji fidelitas dengan pembanding kata acak
│       └── umkm_advisor.py             # Saran komunikasi & branding UMKM berbasis aspek dominan
├── data/
│   ├── used/                           # SATU-SATUNYA DATA AKTIF (5 brand lokal, Opsi 1B)
│   │   ├── raw/
│   │   │   └── cosmetics_reviews_umkm.csv      # 1. Mentah bersih: 19.485 ulasan (8,83 MB; 5 brand, 190 nama produk, 38 kategori)
│   │   ├── processed/
│   │   │   └── catalog_reviews_umkm.csv        # 2. Bersih + label rubrik + prediksi 3 model: 19.485 ulasan (dibaca dashboard)
│   │   ├── splits/                             # 3. Siap latih 70/10/20 alami (19.477 ulasan; diabaikan git)
│   │   │   ├── train.csv                       #    13.633 ulasan (70%)
│   │   │   ├── val.csv                         #     1.948 ulasan (10%)
│   │   │   └── test.csv                        #     3.896 ulasan (20%)
│   │   └── gold_set/                           # 4. Lembar anotasi manual buta 120 sampel uji 5 brand UMKM
│   └── archive/                        # ARSIP TERISOLASI 245/240 brand lama (>100 MB; diabaikan git)
├── docs/
│   ├── DESIGN.md                       # Acuan visual UI Balanced Stone & Sage (Alur 3 Tingkat UMKM)
│   ├── Daftar_Urutan_Ulasan_Brand_dan_Produk_UMKM.pdf  # Peringkat ulasan 5 brand & 188 produk UMKM aktif
│   ├── NEXT_AND_ENHANCEMENT.md         # Baseline & backlog task
│   ├── feature-list.md                 # Katalog fitur aktif
│   ├── registri-halal-umkm.md          # Bukti halal, BPOM, & skala usaha tiap brand
│   ├── usabilitas/                     # Perangkat uji usabilitas ISO 9241-11 (siap cetak)
│   ├── wireframe/                      # Prototipe hierarki 3 halaman & diagram alur kerja UI
│   └── log/                            # Log setiap iterasi (YYYY-MM-DD-HHmm-<trigger>.md)
├── frontend/
│   ├── index.html                      # Halaman tunggal 3 tingkat UMKM (Home -> Brand -> Produk)
│   ├── style.css                       # Token warna Balanced Stone & Sage + tata letak 3 breakpoint
│   ├── app.js                          # Tingkat 1 (Direktori Brand) & Tingkat 2 (Produk + Ulasan Brand)
│   ├── product.css                     # Tata letak halaman produk
│   ├── product_summary.js              # Panel atas produk & konklusi Halal/BPOM
│   ├── product_sentiment.js            # Proporsi sentimen, aspek dominan, & keyakinan sistem
│   ├── period_filter.js                # Pilihan periode & status periode kosong
│   ├── review_words.js                 # Kata penentu sentimen & aspek per ulasan
│   ├── dimension_chart.js              # Perender Grafik Tiga Dimensi Kepercayaan & Sub-Ringkasan 7 Aspek
│   ├── detail_xai.js                   # Tingkat 3 (Konklusi Produk + Daftar Ulasan)
│   ├── router.js                       # Alamat halaman, riwayat browser, & pengalihan tautan lama #/
│   ├── logo.svg, favicon.svg           # Logo Sensereine untuk header & tab browser
│   └── images/products/                # Direktori packshot resmi terverifikasi
├── models/
│   ├── indobert_trust/                 # Model tingkat kepercayaan (bobot ±475 MB per model diabaikan git)
│   ├── indobert_sentiment/             # Model sentimen
│   ├── indobert_aspect/                # Model 7 aspek + ambang per aspek
│   ├── indobert_trust_lama/            # Model kepercayaan sebelum parameter CD-3 (pembanding, lokal)
│   ├── shap_cache*.json                # Cache PartitionSHAP per model (19.485 ulasan; diabaikan git)
│   ├── evaluation_metrics.json         # Metrik 3.896 ulasan test.csv & uji fidelitas ketiga model
│   └── efficiency_benchmark.json       # Hasil benchmark latensi riil IndoBERT + PartitionSHAP vs manual
├── scripts/
│   ├── local_brands.py                 # SELECTED_UMKM_BRANDS (5 brand fokus) & allowlist lokal Indonesia
│   ├── harvest_reviews.py              # Langkah 1: panen penuh Opsi 1B 5 brand UMKM -> data/used/raw/
│   ├── build_dataset.py                # Langkah 2: catalog_reviews_umkm.csv + split 70/10/20 -> data/used/
│   ├── train_and_evaluate.py           # Langkah 3: latih atau evaluasi satu model (--target)
│   ├── infer_catalog.py                # Langkah 4: simpan prediksi ketiga model ke katalog
│   ├── build_shap_cache.py             # Langkah 5: cache PartitionSHAP satu model (--target)
│   ├── evaluate_explanations.py        # Langkah 6: uji fidelitas satu model (--target)
│   ├── score_usability.py              # Penghitung hasil uji usabilitas
│   ├── benchmark_low_ram.py            # RAM puncak & waktu respons tanpa GPU
│   ├── gold_set_kappa.py               # Validasi Gold Set buta 120 ulasan & evaluator Cohen's kappa
│   └── benchmark_efficiency.py         # Benchmark efisiensi waktu sistem Sensereine vs pembacaan manual UMKM
├── tests/                              # Suite pytest (TDD, 390 test)
├── .env.example                        # Template konfigurasi data/used/; salin menjadi .env (diabaikan git)
├── .gitignore
├── AGENTS.md                           # Aturan main & peran eksekusi AI agent
├── README.md
├── pytest.ini
└── requirements.txt
```
Folder hasil generate yang tidak di-commit: `.venv/`, `.pytest_cache/`, `__pycache__/`, `graphify-out/`, `.taste-skill/`, `data/archive/`, `data/used/splits/`. Hanya lokal: `data/used/raw/`, `data/used/processed/`, dan `z. Dokumen Capstone Design/`.

## Instalasi & Penempatan `data/used/`
Semua perintah dijalankan dari folder root proyek (PowerShell).
```powershell
uv venv .venv --python 3.12
uv pip install -r requirements.txt
Copy-Item .env.example .env        # mengarah otomatis ke data/used/...; isi FD_CLIENT_KEY bila ingin memanen ulang API
```
- **Data aktif tidak ada di repo publik ini**: `data/used/raw/` dan `data/used/processed/` memuat nama pengulas, jadi hanya disimpan lokal oleh tim. Minta salinannya ke tim, atau panen ulang dengan `scripts\harvest_reviews.py` lalu `scripts\build_dataset.py`. Tanpa data ini dashboard kosong dan test berbasis data gagal.
- **Berkas besar yang diabaikan `.gitignore`**: `data/archive/` (arsip dataset 245 brand lama `> 100 MB`), `data/used/splits/` (dibangun ulang kapan saja dengan `scripts\build_dataset.py`), `model.safetensors` ketiga model (masing-masing `±475 MB`), dan `models/shap_cache*.json`. Di mesin baru, jalankan pipeline di bawah atau salin folder `models/` dari penyimpanan tim.

## Pipeline Data -> Model (`data/used/`)
```powershell
# 1. Panen penuh Opsi 1B seluruh produk & halaman 5 brand UMKM -> data/used/raw/cosmetics_reviews_umkm.csv (butuh FD_CLIENT_KEY di .env)
.\.venv\Scripts\python.exe scripts\harvest_reviews.py --workers 8

# 2. Bersihkan + labeli + perkaya 7 aspek komunikasi -> data/used/processed/catalog_reviews_umkm.csv, lalu split 70/10/20 alami -> data/used/splits/
.\.venv\Scripts\python.exe scripts\build_dataset.py
# (Opsional: perbarui kolom katalog saja tanpa menyentuh berkas split latih/uji)
.\.venv\Scripts\python.exe scripts\build_dataset.py --catalog-only

# 3. Latih lalu uji tiap model secara terpisah (sentiment, aspect, trust)
.\.venv\Scripts\python.exe scripts\train_and_evaluate.py train --target trust
.\.venv\Scripts\python.exe scripts\train_and_evaluate.py evaluate --target trust

# 4. Simpan prediksi ketiga model ke katalog (ulangi setiap kali langkah 2 atau 3 dijalankan)
.\.venv\Scripts\python.exe scripts\infer_catalog.py

# 5. Cache penjelasan dan uji fidelitas, per model
.\.venv\Scripts\python.exe scripts\build_shap_cache.py --target trust --workers 3   # hanya mengisi yang belum ada; bisa dihentikan lalu dilanjutkan
# setelah model dilatih ulang, tambahkan --rebuild agar penjelasan model lama tidak terpakai
.\.venv\Scripts\python.exe scripts\evaluate_explanations.py --target trust --samples 400
```

## Menjalankan Aplikasi & Pengujian
```powershell
# Server Web Dashboard & API, lalu buka http://127.0.0.1:8000
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000

# Seluruh pengujian otomatis pytest
.\.venv\Scripts\python.exe -m pytest -v

# Sekali saja: browser untuk verifikasi UI (AGENTS.md §8, skill playwright)
.\.venv\Scripts\python.exe -m playwright install chromium
```

### Mode publik dan mode pengembangan
Secara bawaan server berjalan dalam **mode publik**: yang terbuka hanya halaman web, file tampilannya, dan alamat data acak `/x/...` yang berlaku 30 menit. `/docs`, `/redoc`, `/openapi.json`, `/api/v1`, dan tambah produk tidak dipasang. Untuk menyalakannya di laptop:
```powershell
$env:APP_MODE = "development"; .\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```
Dokumentasi API lalu tersedia di `http://127.0.0.1:8000/docs`.

### Catatan hosting
- Jangan isi `APP_MODE=development` di server online. Pakai HTTPS.
- Bila ada proxy di depan server, jalankan Uvicorn dengan `--proxy-headers --forwarded-allow-ips <alamat semua proxy>`. Contoh untuk Cloudflare di depan Nginx pada mesin yang sama: `--forwarded-allow-ips "127.0.0.1,<rentang IP dari cloudflare.com/ips>"`. Tanpa rentang Cloudflare, pengunjung dari satu titik Cloudflare dihitung sebagai satu orang dan bersama-sama terkena batas `RATE_LIMIT_PER_MINUTE`.
- Server publik **tidak menjalankan model AI**. Lengkapi dulu cache penjelasan di laptop (langkah 5 di atas), lalu unggah `models/shap_cache.json`, `models/shap_cache_sentiment.json`, dan `models/shap_cache_aspect.json`. Folder model, PyTorch, Transformers, dan SHAP tidak dibutuhkan di server.
- Setelah data atau cache diganti, nyalakan ulang server, karena jawaban disimpan di memori selama server hidup.
- Bila memakai `--workers` lebih dari satu, isi `DATA_LINK_SECRET` dengan teks acak yang sama untuk semua proses; batas permintaan dihitung per proses.
- Produk atau ulasan baru ditambahkan di laptop, lalu versi datanya diunggah ke hosting.

## Dokumen Proyek
| Dokumen | Isi |
| --- | --- |
| [`AGENTS.md`](./AGENTS.md) | Aturan coding, data, desain, workflow `e`/`n`, dan peran eksekusi AI agent |
| [`docs/DESIGN.md`](./docs/DESIGN.md) | Acuan visual UI 3 tingkat UMKM (*Balanced Stone & Sage*) |
| [`docs/Daftar_Urutan_Ulasan_Brand_dan_Produk_UMKM.pdf`](./docs/Daftar_Urutan_Ulasan_Brand_dan_Produk_UMKM.pdf) | Laporan urutan jumlah ulasan 5 brand & 188 produk UMKM aktif |
| [`docs/NEXT_AND_ENHANCEMENT.md`](./docs/NEXT_AND_ENHANCEMENT.md) | Baseline dan backlog task |
| [`docs/feature-list.md`](./docs/feature-list.md) | Katalog fitur aktif |
| [`docs/log/`](./docs/log/) | Log setiap iterasi |
