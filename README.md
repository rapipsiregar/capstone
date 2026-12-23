# CHARM: Analisis Kepercayaan Publik & Explainable AI Kosmetik Halal UMKM

Aplikasi **NLP** berbasis **IndoBERT** (`indobenchmark/indobert-base-p1`) dan **Explainable AI (`PartitionSHAP`)** untuk menganalisis tingkat kepercayaan publik (`High Trust`, `Moderate Trust`, `Low Trust`) terhadap komunikasi produk **5 brand UMKM kosmetik lokal bersertifikat Halal & BPOM** (`Roro Mendut`, `Envygreen`, `Raiku Beauty`, `Bio Beauty Lab`, `Kleveru Organics`), lalu menyusun **saran komunikasi & branding praktis untuk pelaku UMKM**.

## Arsitektur Inti
> **Status:** rancangan final (CD-3) memakai tiga model IndoBERT *single-task*: sentimen, 7 aspek, dan tingkat kepercayaan. Yang sudah tersedia baru model tingkat kepercayaan; aspek masih memakai aturan klausa dan sentimen belum ada.

1. **Model tingkat kepercayaan**: satu IndoBERT di-*fine-tune* dengan **Class-Weighted Focal Loss ($\gamma = 2,0$, bobot kelas aktif `[2,1296; 0,5656; 0,3048]`)** untuk 3 kelas: `High Trust` (kepercayaan tinggi), `Moderate Trust` (bersyarat/campuran), `Low Trust` (keraguan/keluhan kritis).
   - **Sumber data & label (`./data/used/`, Opsi 1B)**: seluruh `19.485` ulasan bersih dari `190` produk lintas `38` kategori pada 5 brand UMKM fokus (`Raiku Beauty` `6.955`, `Roro Mendut` `5.597`, `Envygreen` `3.836`, `Kleveru Organics` `1.765`, `Bio Beauty Lab` `1.332`) dilabeli rubrik teks (`./backend/services/trust_annotator.py`, *silver label*: `13.675` High, `5.014` Moderate, `796` Low; `38` ulasan Halal, `114` ulasan BPOM, `7` isu keamanan). IndoBERT dilatih dan diuji pada 100% data trainable (`17.869` ulasan, split stratifikasi alami 70/10/20: `12.508` train / `1.787` val / `3.574` test tanpa undersampling 1:1:1), mencapai **`Accuracy 94,29%`** dan **`Macro F1 86,14%`** pada `3.574` sampel `test.csv` terhadap label rubrik.
   - **Di dashboard (3 tingkat UMKM)**: ringkasan produk menghitung label rubrik; prediksi IndoBERT tampil per ulasan pada halaman produk (Tingkat 3) dan untuk ulasan baru dari `POST /api/v1/products`.
2. **XAI tunggal (`PartitionSHAP`)**: atribusi nilai Shapley hierarkis (`algorithm="partition"`) dievaluasi dengan uji *coverage* (**`100,0%`**) dan *deletion faithfulness* (**$\Delta P = 0,3170$**, *positive faithfulness* **`90,83%`**) pada `120` sampel uji terstratifikasi. Atribusi disimpan di `./models/shap_cache.json` (**`1.786 / 19.485` ulasan**, mencakup `100%` ulasan Halal, BPOM, dan isu keamanan serta perwakilan seluruh `190` produk 5 brand UMKM).
3. **Deteksi kalimat Halal kontekstual & ekstraksi klausa 7 aspek komunikasi**: menyorot kalimat utuh yang membahas status/sertifikasi/kenyamanan ibadah tanpa menyamaratakan pujian umum (*"bagus"*, *"ori"*) atau kiasan (*"susuk halal"*), serta memecah klausa kontras untuk memetakan **7 Aspek Komunikasi ke 3 Dimensi Kepercayaan Publik** (Tabel 3.1 CD-3: `Kualitas dan keamanan produk` [`Kualitas`, `Keamanan`, `BPOM`]; `Integritas klaim kehalalan` [`Kehalalan`, `Sertifikasi Halal`, `Klaim Produk`]; `Transparansi dan responsivitas` [`Transparansi Informasi`]) dengan pemisahan arah `Kepercayaan tinggi` vs `Ragu atau keluhan` terdeduplikasi per ulasan (`./backend/services/communication_aspects.py`).
4. **Alur Web UI 3 Tingkat Bahasa UMKM**: Tingkat 1 (`#/` Direktori 5 Brand UMKM), Tingkat 2 (`#/brand?name=...` Daftar Produk & Penjelasan Kepercayaan + Cuplikan Ulasan Brand dengan tag aspek), dan Tingkat 3 (`#/product?...` 2 Panel Konklusi Kepercayaan & Halal/BPOM + Panel `Grafik Tiga Dimensi Kepercayaan` & Sub-Ringkasan 7 Aspek + Daftar Ulasan Bersorotan dengan tag aspek), bebas istilah teknis ML/XAI.

Daftar fitur lengkap: [`docs/feature-list.md`](./docs/feature-list.md).

## Struktur Direktori
```text
Kosmetik Halal/
├── .agents/                            # Aturan & 12 skill AI agent (.claude/skills = junction)
├── backend/
│   ├── __init__.py
│   ├── main.py                         # Server FastAPI (REST API /api/v1 + Web UI statis)
│   ├── config.py                       # Satu-satunya sumber path data/used/ & models/ (membaca .env)
│   ├── api/
│   │   └── routes.py                   # Endpoint /api/v1: health, brands, brand-reviews, overview, products, product-detail, evaluation
│   └── services/
│       ├── __init__.py
│       ├── aspect_lexicon.py           # Pemetaan baku Tabel 3.1 & leksikon regex 7 aspek komunikasi
│       ├── sentiment_annotator.py      # Rubrik silver label sentimen dari teks (tanpa rating)
│       ├── dataset_builder.py          # Anotasi katalog (trust, sentimen, 7 aspek)
│       ├── dataset_splits.py           # Split bersama 70/10/20 & data latih arsip khusus aspek
│       ├── aspect_polarity.py          # Pembeda keluhan produk vs kondisi kulit awal, membaik, atau negasi
│       ├── catalog_queries.py          # Query direktori brand, daftar produk & penjelasan bahasa UMKM
│       ├── communication_aspects.py    # Pemecah klausa kontras, arah 7 aspek, agregator 3 dimensi, & tag
│       ├── preprocessor.py             # Cleaning teks, emotikon -> kata, typo & slang
│       ├── halal_detector.py           # Deteksi kalimat Halal, BPOM, & isu keamanan kontekstual
│       ├── product_detail_service.py   # Perakitan detail produk Tingkat 3 & penyimpanan POST /products
│       ├── trust_annotator.py          # Rubrik label 3 kelas Trust + pengayaan katalog + split 70/10/20
│       ├── indobert_model.py           # Fine-tuning, evaluasi 20% test.csv, & inferensi IndoBERT
│       ├── indobert_utils.py           # Class-Weighted Focal Loss, Dataset, & helper tokenisasi
│       ├── xai_explainer.py            # PartitionSHAP, cache, highlight HTML, & uji fidelitas
│       └── umkm_advisor.py             # Saran komunikasi & branding UMKM berbasis aspek dominan
├── data/
│   ├── used/                           # SATU-SATUNYA DATA AKTIF (5 brand UMKM Halal & BPOM, Opsi 1B)
│   │   ├── raw/
│   │   │   └── cosmetics_reviews_umkm.csv      # 1. Mentah bersih: 19.485 ulasan (8,83 MB; 5 brand, 190 produk, 38 kategori)
│   │   ├── processed/
│   │   │   └── catalog_reviews_umkm.csv        # 2. Bersih + label rubrik: 19.485 ulasan (15,18 MB; dibaca dashboard)
│   │   ├── splits/                             # 3. Siap latih 70/10/20 alami (17.869 trainable; diabaikan git)
│   │   │   ├── train.csv                       #    12.508 ulasan (70,00%)
│   │   │   ├── val.csv                         #     1.787 ulasan (10,00%)
│   │   │   └── test.csv                        #     3.574 ulasan (20,00%)
│   │   └── gold_set/                           # 4. Lembar anotasi manual buta 120 sampel uji 5 brand UMKM
│   └── archive/                        # ARSIP TERISOLASI 245/240 brand lama (>100 MB; diabaikan git)
├── docs/
│   ├── DESIGN.md                       # Acuan visual UI Balanced Stone & Sage (Alur 3 Tingkat UMKM)
│   ├── Daftar_Urutan_Ulasan_Brand_dan_Produk_UMKM.pdf  # Peringkat ulasan 5 brand & 190 produk UMKM aktif
│   ├── NEXT_AND_ENHANCEMENT.md         # Baseline & backlog task
│   ├── feature-list.md                 # Katalog fitur aktif
│   ├── wireframe/                      # Prototipe hierarki 3 halaman & diagram alur kerja UI
│   └── log/                            # Log setiap iterasi (YYYY-MM-DD-HHmm-<trigger>.md)
├── frontend/
│   ├── index.html                      # Halaman tunggal 3 tingkat UMKM (Home -> Brand -> Produk)
│   ├── style.css                       # Token warna Balanced Stone & Sage + tata letak 3 breakpoint
│   ├── app.js                          # Tingkat 1 (Direktori Brand) & Tingkat 2 (Produk + Ulasan Brand)
│   ├── dimension_chart.js              # Perender Grafik Tiga Dimensi Kepercayaan & Sub-Ringkasan 7 Aspek
│   ├── detail_xai.js                   # Routing hash & Tingkat 3 (Konklusi Produk + Daftar Ulasan)
│   ├── favicon.svg
│   └── images/products/                # Direktori packshot resmi terverifikasi
├── models/
│   ├── indobert_trust/                 # Model IndoBERT 3 kelas Trust (model.safetensors ±474,7 MB diabaikan git)
│   ├── shap_cache.json                 # Cache atribusi PartitionSHAP (1.786 entri, ±6,0 MB; diabaikan git)
│   ├── evaluation_metrics.json         # Metrik 3.574 sampel test.csv & uji fidelitas PartitionSHAP
│   └── efficiency_benchmark.json       # Hasil benchmark latensi riil IndoBERT + PartitionSHAP vs manual
├── scripts/
│   ├── local_brands.py                 # SELECTED_UMKM_BRANDS (5 brand fokus) & allowlist lokal Indonesia
│   ├── harvest_reviews.py              # Langkah 1: panen penuh Opsi 1B 5 brand UMKM -> data/used/raw/
│   ├── build_dataset.py                # Langkah 2: catalog_reviews_umkm.csv + split 70/10/20 -> data/used/
│   ├── train_and_evaluate.py           # Langkah 3: latih, evaluasi, uji fidelitas, & cache SHAP -> models/
│   ├── gold_set_kappa.py               # Validasi Gold Set buta 120 ulasan & evaluator Cohen's kappa
│   └── benchmark_efficiency.py         # Benchmark efisiensi waktu sistem CHARM vs pembacaan manual UMKM
├── tests/                              # Suite pytest (TDD, 73 test)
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
- **Berkas besar yang diabaikan `.gitignore`**: `data/archive/` (arsip dataset 245 brand lama `> 100 MB`), `data/used/splits/` (dibangun ulang kapan saja dengan `scripts\build_dataset.py`), `models/indobert_trust/model.safetensors` (`±474,7 MB`), dan `models/shap_cache.json` diabaikan oleh `.gitignore`. Jika menjalankan di mesin baru, jalankan `scripts\build_dataset.py` lalu `scripts\train_and_evaluate.py` (atau salin folder `models/` dari penyimpanan tim).

## Pipeline Data -> Model (`data/used/`)
```powershell
# 1. Panen penuh Opsi 1B seluruh produk & halaman 5 brand UMKM -> data/used/raw/cosmetics_reviews_umkm.csv (butuh FD_CLIENT_KEY di .env)
.\.venv\Scripts\python.exe scripts\harvest_reviews.py --workers 8

# 2. Bersihkan + labeli + perkaya 7 aspek komunikasi -> data/used/processed/catalog_reviews_umkm.csv, lalu split 70/10/20 alami -> data/used/splits/
.\.venv\Scripts\python.exe scripts\build_dataset.py
# (Opsional: perbarui kolom katalog saja tanpa menyentuh berkas split latih/uji)
.\.venv\Scripts\python.exe scripts\build_dataset.py --catalog-only

# 3. Fine-tune IndoBERT, evaluasi 20% test.csv (3.574 sampel), uji fidelitas, & bangun ulang models/shap_cache.json (1.786 ulasan prioritas UMKM)
.\.venv\Scripts\python.exe scripts\train_and_evaluate.py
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
Dokumentasi API interaktif tersedia di `http://127.0.0.1:8000/docs`.

## Dokumen Proyek
| Dokumen | Isi |
| --- | --- |
| [`AGENTS.md`](./AGENTS.md) | Aturan coding, data, desain, workflow `e`/`n`, dan peran eksekusi AI agent |
| [`docs/DESIGN.md`](./docs/DESIGN.md) | Acuan visual UI 3 tingkat UMKM (*Balanced Stone & Sage*) |
| [`docs/Daftar_Urutan_Ulasan_Brand_dan_Produk_UMKM.pdf`](./docs/Daftar_Urutan_Ulasan_Brand_dan_Produk_UMKM.pdf) | Laporan urutan jumlah ulasan 5 brand & 190 produk UMKM aktif |
| [`docs/NEXT_AND_ENHANCEMENT.md`](./docs/NEXT_AND_ENHANCEMENT.md) | Baseline dan backlog task |
| [`docs/feature-list.md`](./docs/feature-list.md) | Katalog fitur aktif |
| [`docs/log/`](./docs/log/) | Log setiap iterasi |
