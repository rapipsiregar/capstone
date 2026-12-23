# Guidelines & Project Rules: Capstone Design Kosmetik Halal

Dokumen ini berisi pedoman utama, standar pengkodean, dan aturan yang WAJIB dipatuhi oleh AI Agent dan pengembang selama mengerjakan proyek skripsi/capstone ini.

---

## 1. Identitas & Standar Proyek
* **Judul Proyek**: Pengembangan Aplikasi NLP dan Explainable AI untuk Analisis Kepercayaan Publik terhadap Komunikasi UMKM Kosmetik Halal
* **Target Utama**: Aplikasi Web Dashboard Interaktif, 3 Model *Single-Task* Fine-Tuned IndoBERT (sentimen, 7 aspek, dan trust; trust 3 kelas: `High Trust`, `Moderate Trust`, `Low Trust` dengan *Class-Weighted Focal Loss* $\gamma = 2,0$), Visualisasi Tunggal Explainable AI (`PartitionSHAP`), Deteksi & Highlight Kalimat Halal Kontekstual, Ekstraksi Klausa Kontekstual 7 Aspek Komunikasi ke 3 Dimensi Kepercayaan Publik (`Grafik Tiga Dimensi Kepercayaan`), serta Saran Komunikasi & Branding UMKM.
* **Model (target, sesuai Alternatif 3 CD-3 final yang sudah di-ACC dosen pembimbing)**: **tiga model `indobenchmark/indobert-base-p1` *single-task*** yang di-fine-tune terpisah: sentimen (Softmax 3 kelas: positif, netral, negatif), aspek komunikasi (Sigmoid multi-label 7 aspek), dan tingkat kepercayaan (Softmax 3 kelas), masing-masing dengan *Class-Weighted Focal Loss* $\gamma = 2,0$. Dilarang *Multi-Task Learning*.
* **Model (kondisi per 2026-12-23)**: ketiga model tersedia di `./models/indobert_sentiment/`, `./models/indobert_aspect/`, dan `./models/indobert_trust/`. Macro F1 pada `3.896` ulasan uji terhadap *silver label*: trust `85,38%`, sentimen `67,22%`, aspek `81,64%` (target `>= 85%` baru tercapai pada trust). Model aspek hanya menentukan aspek apa yang dibahas; arah positif atau keluhan tetap dari aturan klausa (`./backend/services/communication_aspects.py`) dan tidak boleh disebut prediksi model.
* **Acuan Dokumen Capstone (`./z. Dokumen Capstone Design/`, final per 2026-12-23, tidak boleh diubah)**: CD-3 paling spesifik dan menjadi acuan utama implementasi; CD-2 berisi riset, batasan, dan spesifikasi; CD-1 bersifat umum; LKS hanya brainstorming awal penentuan scope. Bila berbeda, ikuti yang paling spesifik (CD-3 > CD-2 > CD-1 > LKS).
* **Aspek Komunikasi**: tepat **7** sesuai Tabel 3.1 CD-3 (`Kualitas`, `Keamanan`, `BPOM`, `Kehalalan`, `Sertifikasi Halal`, `Klaim Produk`, `Transparansi Informasi`). `Pelayanan` tidak dipakai.
* **Bahasa Pemrograman Utama**: Python 3.10+ (`.venv` memakai 3.12), JavaScript / HTML5 / CSS3.
* **Framework & Library Utama**:
  * **NLP / ML**: `PyTorch`, `Hugging Face Transformers`, `scikit-learn` (metrik evaluasi), `pandas`, `numpy`, `shap` (`PartitionSHAP`).
  * **Backend**: `FastAPI`, `Uvicorn`, `Pydantic`.
  * **Frontend**: Vanilla JS / HTML5 / CSS3 semantik murni tanpa build tool dan tanpa library grafik canvas eksternal, font Google Fonts (`Inter`) via CDN.
  * **Pengujian**: `pytest`, `httpx` (klien uji FastAPI), `playwright` (verifikasi browser §8). Semua dependensi Python ada di `requirements.txt`.

---

## 2. Aturan Pengkodean (Coding Standards)
1. **Kebersihan Kode (Clean Code)**:
   * Gunakan type hinting pada Python (misal: `def predict_sentiment(text: str) -> dict:`).
   * Sertakan docstring pada setiap fungsi backend dan model.
   * Hindari hardcode API key, kredensial, atau path lokal absolut. Rahasia di `.env` (template `.env.example`); path data & model hanya didefinisikan di `backend/config.py`, modul lain mengimpornya. Path aset frontend (`frontend/`, `frontend/images/products/`) saat ini ditulis di `backend/main.py` dan `backend/api/routes.py`.
2. **Penanganan Bahasa & Teks (NLP Standard)**:
   * Semua data ulasan harus melalui tahap cleaning standar (lowercase, hapus URL/mention, emoji/emoticon diubah menjadi kata bersentimen, normalisasi kata slang Bahasa Indonesia).
   * Tanda kehalalan & klaim BPOM harus diperlakukan sebagai entitas kata kunci penting: tidak boleh terhapus saat cleaning (`backend/services/preprocessor.py`) dan tidak boleh dimasukkan ke `STOPWORDS` penyaring kata driver SHAP (`backend/services/xai_explainer.py`). Preprocessor tidak melakukan stopword removal.
3. **Standar Explainable AI (XAI) & Anti-Penyamarataan Makna**:
   * Modul XAI menggunakan satu metode tunggal **PartitionSHAP** (`algorithm="partition"`) berbasis matematika *Game Theory* untuk mengukur bobot kontribusi kata/frasa terhadap prediksi IndoBERT (terutama alasan ulasan masuk `Low Trust`). Bobot linear (`coef_`) atau daftar kata statis tidak boleh disebut SHAP.
   * Modul XAI (`backend/services/xai_explainer.py`) menghasilkan atribusi per kata dalam JSON (disimpan di `models/shap_cache.json`), lalu backend merender HTML sorotan dari maksimal 5 kata penguat `High Trust` (**Hijau**) dan 5 kata pemicu `Low Trust` (**Merah**), dipadukan dengan sorotan khusus **Kalimat Halal Kontekstual**. API mengirim HTML sorotan dan daftar kata tersebut, bukan bobot mentah. Dilarang menyamaratakan kata pujian umum seperti *"bagus"*/*"ori"* atau kiasan *"susuk halal"* sebagai klaim Halal/BPOM.
4. **Integritas Metrik Model**:
   * Metrik evaluasi (accuracy, F1, confusion matrix) wajib dihitung dari prediksi model pada `test.csv`. Dilarang menulis angka metrik literal di kode backend maupun frontend.
   * **Sumber label harus disebut dengan benar**: kolom `label_trust` di `catalog_reviews_umkm.csv` dan di split berasal dari rubrik teks `backend/services/trust_annotator.py` (*silver label*), bukan prediksi IndoBERT. Karena itu akurasi = kesesuaian IndoBERT terhadap label rubrik. Proporsi kepercayaan, sentimen, dan jumlah aspek di dashboard dihitung dari kolom prediksi model di katalog (`pred_sentiment`, `pred_aspect`, `pred_trust_level`, beserta `conf_*`), yang diisi `scripts/infer_catalog.py` dan `POST /api/v1/products`. Jalankan ulang skrip itu setelah katalog dibangun ulang atau model berubah.

---

## 3. Struktur Proyek (Directory Layout)
Ringkasan folder; tree per file ada di `README.md` bagian "Struktur Direktori".
```text
Kosmetik Halal/
├── .agents/
│   ├── skills/                     <-- Seluruh 12 Skill Proyek (dibaca otomatis agent; .claude/skills = junction ke sini)
│   ├── rules/                      <-- Aturan always-on (graphify)
│   └── workflows/                  <-- Workflow (graphify)
├── .claude/skills                  <-- Junction ke .agents/skills (tidak di-commit)
├── AGENTS.md                       <-- Aturan Main, Peran Eksekusi, Shortcut & Standards
├── README.md                       <-- Ringkasan Arsitektur & Cara Menjalankan Proyek
├── requirements.txt, pytest.ini, .env.example, .gitignore
├── docs/                           <-- Dokumentasi Proyek
│   ├── DESIGN.md                   <-- Acuan Desain UI & Temuan Selisih (F*)
│   ├── NEXT_AND_ENHANCEMENT.md     <-- Roadmap TODO & DONE Checklist
│   ├── feature-list.md             <-- Katalog Fitur Aktif
│   └── log/                        <-- Log Setiap Iterasi e/n (Project Diary)
├── data/                           <-- Isolasi data aktif vs arsip
│   ├── used/                       <-- Satu-satunya data aktif (5 brand lokal, Opsi 1B: 19.485 ulasan)
│   │   ├── raw/                    <-- 1. Mentah: cosmetics_reviews_umkm.csv (5 brand, 190 nama produk, 38 kategori)
│   │   ├── processed/              <-- 2. Bersih + label: catalog_reviews_umkm.csv (dibaca dashboard)
│   │   └── splits/                 <-- 3. Siap latih: train/val/test.csv (70/10/20 dari 19.477 ulasan: 13.633 / 1.948 / 3.896) + aspect_extra_train.csv dari arsip, khusus latih aspek (diabaikan git)
│   └── archive/                    <-- Arsip terisolasi 245/240 brand lama (340.993 & 336.482 baris; diabaikan git)
├── models/                         <-- Model & Explainable AI
│   ├── indobert_sentiment/, indobert_aspect/, indobert_trust/  <-- Tiga model single-task (bobot diabaikan git)
│   ├── shap_cache*.json            <-- Cache PartitionSHAP per model (19.485 / 19.485 ulasan; diabaikan git)
│   └── evaluation_metrics.json     <-- Metrik Ketiga Model pada test.csv (3.896 ulasan) & Uji Fidelitas PartitionSHAP
├── backend/                        <-- Source Code Server API (Python)
│   ├── main.py                     <-- Entrypoint Server FastAPI (REST API + Static Web UI)
│   ├── config.py                   <-- Satu-satunya sumber path data & model (bisa di-override via .env)
│   ├── api/answer_cache.py         <-- Jawaban data tersimpan di memori (mode publik); nyalakan ulang server setelah data berubah
│   ├── api/browser_protection.py   <-- Header penolak skrip asing & iframe (mode publik); sumber skrip/font baru wajib didaftarkan di sini
│   ├── api/data_links.py           <-- Alamat data acak /x/... yang kedaluwarsa & batas permintaan (mode publik)
│   ├── api/routes.py               <-- Endpoint tipis (/api/v1 & /docs hanya bila APP_MODE=development): health, page, brands, brand-reviews, overview, products, product-detail, review-words, evaluation
│   └── services/                   <-- preprocessor, halal_detector, aspect_lexicon, aspect_polarity, communication_aspects, trust_annotator, sentiment_annotator, dataset_builder, dataset_splits, indobert_model, indobert_utils, xai_explainer, umkm_advisor, catalog_queries, product_detail_service, aspect_summary, trust_summary, sentiment_summary, period_filter, catalog_inference, model_targets, indobert_training, indobert_evaluation, xai_targets, xai_fidelity, review_presenter, page_urls
├── scripts/                        <-- harvest_reviews.py, local_brands.py, build_dataset.py, train_and_evaluate.py, infer_catalog.py, build_shap_cache.py, evaluate_explanations.py, gold_set_kappa.py, benchmark_efficiency.py, benchmark_low_ram.py, score_usability.py
├── tests/                          <-- Test Suite pytest (TDD, 390 test)
└── frontend/                       <-- Web Dashboard (index.html, style.css, app.js, product.css, dimension_chart.js, product_summary.js, product_sentiment.js, period_filter.js, review_words.js, detail_xai.js, router.js, logo.svg, favicon.svg, images/products/)
```

## 4. Peran Eksekusi (Roles)
Lima peran yang dijalankan saat `n`/`next`, berurutan: Architect → Backend/Frontend → QA → Hardware. Satu agent boleh memainkan semuanya; harness multi-agent boleh menjalankan tiap peran sebagai subagent dengan konteks segar.
1. **Software Architect**: menentukan letak kode dan menjaga batas modul; memilih sedikit modul yang dalam daripada banyak file kecil; pemilik aturan 256 LOC (Agent Instructions §3) dan struktur seksi `docs/NEXT_AND_ENHANCEMENT.md`. Dipanggil di awal setiap `e` dan `n`; menyerahkan target layout file dan kontrak antarmuka ke Backend/Frontend.
2. **Backend Engineer**: FastAPI + Pydantic di atas artefak CSV/JSON yang path-nya hanya didefinisikan di `backend/config.py`; data asli saja (§12) dan endpoint dinamis (§13); inferensi IndoBERT dan PartitionSHAP sungguhan, metrik dihitung dari `test.csv`. Logika bisnis di `backend/services/`, handler di `backend/api/` tetap tipis. Menyerahkan kontrak JSON ke Frontend dan daftar endpoint berubah beserta mode error-nya ke QA.
3. **Frontend Engineer**: Vanilla JS/HTML/CSS semantik murni tanpa canvas eksternal; patuh §15 (anti-slop, taste-skill app-screen, `./docs/DESIGN.md`), placeholder jujur (§14), tanpa data hardcoded (§13), aturan 256 LOC. Menyerahkan alur utama dan edge case ke QA.
4. **QA / Test Engineer**: mengubah jawaban §2a menjadi kriteria selesai; menulis test pytest lebih dulu (§9); menegakkan definisi selesai UI 4 lapis (§15). Menolak pekerjaan yang belum memenuhi kriteria, disertai output terminal/screenshot.
5. **Hardware & Performance Reviewer**: memeriksa RTX 3050 Laptop 6 GB VRAM, RAM ~15 GB, latensi inferensi < 1,5 detik, kompatibilitas CUDA/CPU, bobot berat (>100 MB) tidak masuk git, dan breakpoint 1440/768/390. Menahan status `[x]` sampai masalah selesai atau dicatat sebagai risiko di log iterasi (§2b) dan sebagai task di `docs/NEXT_AND_ENHANCEMENT.md`.

---

# Agent Instructions

You must follow these workflow rules strictly to support rapid, iterative enhancements of the platform:

## 1. Trigger "e" or "enhance"
If the user types "e", "enhance", or requests an enhancement plan:
- Read `docs/NEXT_AND_ENHANCEMENT.md` to understand the current platform structure, history, and active tasks.
- Overwrite or update the active tasks list inside `docs/NEXT_AND_ENHANCEMENT.md`.
- The plan must cover each main section/module of the application.
- Inside the tasks list, define **exactly 3 new enhancements per section** with:
  1. A unique number (e.g., `1.1`, `1.2`, `1.3`).
  2. A clear, specific description of the functional change, small enough for one goal and one proof.
  3. A provable acceptance criterion (*Kriteria selesai*).
  4. A status checkbox (initially `[ ]`; `[x]` = done; `[~]` = merged/cancelled with reason).
- Present this plan to the user in your final summary response.

## 2. Trigger "n", "next", or "n{x}"
If the user types "n", "next", "n{x}" (where `{x}` is a positive integer representing the number of enhancements, e.g., "n3"), or requests execution of the next enhancement task(s):
- Read `docs/NEXT_AND_ENHANCEMENT.md` to check the status of tasks.
- If no task is marked `[ ]` in `docs/NEXT_AND_ENHANCEMENT.md`, automatically execute the **Trigger "e" or "enhance"** workflow to generate a new set of tasks.
- Otherwise, execute the first `[ ]` task from the top of the TODO area (the backlog order is already the priority order). If `{x}` is specified, execute the next `{x}` tasks sequentially.
### 2a. Clarify before building ("Grill Me" step)
Before implementing a task, check whether its scope or acceptance criteria are genuinely ambiguous (multiple valid interpretations, unspecified UI/data behavior, no clear "done" condition). If so:
- Ask clarifying questions **one at a time** until the task is unambiguous: use your tool's native mechanism (`ask_question` / `AskUserQuestion`) where available, otherwise ask inline and wait for the answer before continuing.
- Record the resolved acceptance criteria as a short 1-3 line note next to the task entry in `./docs/NEXT_AND_ENHANCEMENT.md` before writing any code.
- Skip this step entirely when the task is already unambiguous; don't grill the user on obvious work.

- Implement the selected enhancement task(s) fully in the codebase, applying the relevant role(s) from "Peran Eksekusi" above (Architect, Backend, Frontend, QA, Hardware/Compatibility).
- Once completed:
  1. Update the specific task(s) checkbox in `docs/NEXT_AND_ENHANCEMENT.md` to `[x]` and add a short evidence line.
  2. Document the new or updated feature(s) in the `docs/feature-list.md` file (maintaining an organized list of all platform features under the appropriate section heading).
  3. Do **not** push to GitHub (`origin`). During the current large restructuring the work stays local; the GitHub repo is only a checkpoint that the user updates. Commit locally on the active branch, with a message that names the task number, only when the user asks for it.
- Verify the build integrity of the workspace (automated tests + browser verification per §8; for UI tasks also the UI definition of done in §15).
- In your final response, state which task(s) have been completed and inform the user of the exact menu or navigation path where they can view and interact with the new/updated feature(s).
- Write an iteration log per §2b before finishing.

### 2b. Iteration Log (`docs/log/`)
Every run of "e"/"enhance" or "n"/"next"/"n{x}" must produce its own log file in `docs/log/`, in addition to (not instead of) the `docs/feature-list.md` update:
- **Filename**: `docs/log/<YYYY-MM-DD-HHmm>-<trigger>.md`, e.g. `docs/log/2026-10-15-1730-n1.md`.
- **Content**:
  - What was requested, and which task/section numbers were touched.
  - Steps taken, in order: what was tried.
  - Outcome: what succeeded, what failed, and resolution.
  - Current state of the codebase/feature after this iteration.
  - Considerations for next time: open risks, deferred items.

## 3. File Size & Refactoring Rules
- **Threshold Rule**: Any new or refactored file exceeding 256 lines of code (LOC) must be refactored and split into multiple smaller, modular, and logical components/files.


## 4. Ad-hoc Feature Requests
- For direct feature requests not using "n"/"next", implement the feature and document it in `docs/feature-list.md`.

## 5. Relative Paths in Documentation
- Do not use absolute full paths or root-slashed paths in markdown files/documentation. Always use relative paths (e.g., `./` or `../` relative to the file's directory).

## 6. Self-Correction & Context Reset (Dump Zone Rule)
- **Dump Zone Awareness**: Jika agent mengalami disorientasi lokasi folder, kebingungan konteks repositori, atau menerima indikasi "dump zone" dari user:
  - Agent harus **segera melakukan verifikasi ulang lokasi working directory aktif** (proyek ini dikenali dari `AGENTS.md`, `requirements.txt`, dan `backend/config.py` di root; proyek ini tidak memakai `package.json` atau `pyproject.toml`).
  - Agent wajib **melakukan reset pemahaman konteks (refresh state)** seolah-olah memulai percakapan baru (*new chat fresh state*), tanpa mengulangi asumsi dari percakapan atau repositori sebelumnya.
  - Berikan respon yang lugas, tepat sasaran, dan langsung berfokus pada repositori serta file aktif yang sedang dikerjakan user.

## 7. Prinsip Verifikasi Empiris & Etika Komunikasi Lugas (Precision & Zero-Assumption Protocol)
- **DILARANG BERSPEKULASI / ASUMSI**: Agent DILARANG KERAS memberikan klaim bahwa server berjalan, kode berhasil, data lengkap, atau foto asli tanpa bukti verifikasi empiris riil.
- **KOMUNIKASI LUGAS & PRESISI**: Jika pengguna meminta jawaban sederhana ("cukup jawab pertanyaanku, simpel"), Agent WAJIB menjawab secara langsung, ringkas, transparan, dan berbasis angka/fakta riil tanpa narasi panjang atau aksi yang tidak diminta.
- **BUKTI DAHULU, BARU LAPOR**: Setiap pernyataan status keberhasilan WAJIB menyertakan bukti output log/eksekusi terminal atau tangkapan layar riil yang membuktikan bahwa fitur/data tersebut benar-benar berfungsi 100%.
- **VERIFIKASI FILE DAHULU**: Sebelum mengubah atau mengarahkan path/file apa pun, Agent WAJIB memeriksa keberadaan file secara riil di sistem menggunakan perintah pencarian file/baca file.

## 8. Verifikasi Frontend UI via Browser
- **Browser Verification Protocol**: AI WAJIB memakai browser nyata (Antigravity: `browser_subagent`; Claude Code: skill `playwright` atau Chrome DevTools MCP) untuk memverifikasi secara langsung tampilan antarmuka (frontend UI), komponen visual, sorotan warna XAI (highlight kata), dan responsivitas web dashboard pada browser nyata sebelum melaporkan bahwa fitur UI telah selesai.

## 9. Workflow Test-Driven Development (TDD)
- **TDD Workflow Protocol**: AI WAJIB menerapkan pendekatan Test-Driven Development (TDD) dalam pengembangan komponen backend & frontend:
  1. Tulis pengujian (unit test / integration test) terlebih dahulu sebelum mengimplementasikan logika fitur.
  2. Eksekusi test di terminal untuk memastikan status awal terverifikasi *fail* (Red state). Untuk task visual, Red state boleh berupa FAIL dari `lint.mjs` / `inspect.mjs` (lihat §15) yang tercatat sebelum perubahan.
  3. Implementasikan kode fitur hingga pengujian lulus 100% (Green state).
  4. Lakukan refactoring kode dengan mempertahankan seluruh test tetap passing.

## 10. Penggunaan Slash Command /goal
- **Autonomous Execution via `/goal`**: `/goal` diaktifkan oleh user untuk tugas berdurasi panjang. Saat mode ini aktif, AI bekerja menyeluruh, melakukan audit mandiri secara iteratif, dan tidak berhenti hingga seluruh target tercapai (ditandai dengan `<!-- GOAL_COMPLETE -->`). AI boleh menyarankan `/goal`, tetapi tidak dapat menjalankannya sendiri.

## 11. Format Output & Prompt Tugas Berikutnya (Next Task Prompting Format)
- **Kondisi Khusus**: Format penutup opsi langkah berikutnya (`Cara Melanjutkan: Ketik n atau next...`) HANYA dicantumkan ketika user secara eksplisit memicu workflow enhancement melalui tombol/perintah `n`, `next`, `e`, atau `enhance`. Jangan tampilkan format penutup ini pada percakapan/pertanyaan biasa.

## 12. Larangan Mutlak Data Palsu, Duplikat, Mockup, dan Kamuflase (Strict Authentic Data Protocol)
- **DILARANG KERAS MENGGUNAKAN DATA PALSU / SIMULASI / DUPLIKAT**:
  - Dilarang membuat, memunculkan, atau menggunakan data dummy, data mockup, data sintetis, data palsu, maupun data hasil simulasi buatan.
  - Dilarang melakukan manipulasi penggabungan (merge) yang menyebabkan pelipatgandaan data ulasan (*Cartesian product duplication*).
  - Setiap ulasan dalam dataset wajib unik dan merefleksikan ulasan konsumen yang sesungguhnya.
- **LARANGAN MENYAMARKAN DATA HILANG (ANTI-CAMOUFLAGE PRINCIPLE)**:
  - Dilarang menutupi ketiadaan data dengan menduplikasi data/foto umum ke berbagai item berbeda seolah-olah data sudah lengkap.
  - Jika data atau aset belum ada, tampilkan status kosong secara jujur (*honest empty state*). Mengakui data belum lengkap jauh lebih bermartabat dan terpercaya daripada menyajikan data duplikat/sintetis.
- **INTEGRITAS TEKS ULASAN PENUH**:
  - Seluruh teks ulasan konsumen wajib dipastikan utuh (tidak terpotong `... Read more`) agar interpretasi NLP dan visualisasi Explainable AI (SHAP) valid.
- **HANYA DATA ASLI, REAL, DAN TIDAK DUPLIKAT**:
  - Seluruh pipeline NLP, dataset splitting (train/val/test), pelatihan model IndoBERT, evaluasi metrik, serta visualisasi dashboard **WAJIB 100% menggunakan data asli (real), otentik, dan bersih tanpa duplikasi**.
  - Sumber data empiris aktif proyek ini adalah **`./data/used/raw/cosmetics_reviews_umkm.csv`** (`19.485` ulasan lengkap hasil penarikan penuh Opsi 1B untuk `5` brand fokus (bukti halal, BPOM, dan skala usaha per brand di `./docs/registri-halal-umkm.md`): `Roro Mendut`, `Envygreen`, `Raiku Beauty`, `Bio Beauty Lab`, `Kleveru Organics`, mencakup `188` produk (`190` ejaan nama di data mentah) lintas `38` kategori per 2026-12-23; dataset lokal awal `340.993` baris diarsipkan terisolasi di `./data/archive/`) serta ulasan riil produk baru yang ditambahkan pengguna (`POST /api/v1/products`). Data tanpa nama produk & brand atau merek global/asing dilarang digunakan.
  - **Pengecualian arsip (disetujui user 2026-12-23):** ulasan brand lain di `./data/archive/` boleh dipakai **hanya sebagai data latih**. Dilarang masuk ke data validasi, data uji, katalog, API, maupun UI; UI web tetap 5 brand UMKM.

## 13. Larangan Keras Hardcoding Data & Komponen (Strict Dynamic Data Protocol)
- **DILARANG KERAS MENG-HARDCODE DATA DI FRONTEND / BACKEND**:
  - Dilarang menuliskan opsi kategori produk, daftar brand kosmetik, nama produk, jumlah statistik, atau ulasan secara statis/hardcoded di dalam tag HTML (`<option>`, `<button>`, `<div class="card">`, dll.) ataupun di dalam array/objek statis JavaScript frontend.
  - Seluruh kategori (`38` kategori), brand UMKM fokus (`5` brand: `Roro Mendut`, `Envygreen`, `Raiku Beauty`, `Bio Beauty Lab`, `Kleveru Organics`), produk kosmetik (`188` produk unik / `188` pasangan brand-produk), dan ulasan konsumen (`19.485` ulasan; proporsi kepercayaan, sentimen, dan aspek berasal dari prediksi ketiga model; evaluasi memakai `3.896` ulasan uji) per 2026-12-23 dan bertambah lewat `POST /api/v1/products`, **WAJIB dimuat secara 100% dinamis (dynamically loaded)** via endpoint REST API backend yang membaca langsung dari dataset aktif `./data/used/processed/catalog_reviews_umkm.csv`.
  - Jika dataset mengalami pembaruan, penambahan ulasan baru, atau sinkronisasi data, antarmuka web dashboard wajib secara otomatis merefleksikan data terkini tanpa memerlukan perubahan kode HTML/JS statis.

## 14. Integritas Visual & Foto Produk Asli (Strict Authentic Product Media Protocol)
- **DILARANG KERAS MENGGUNAKAN FOTO SALAH / JUNK / BLIND SCRAPING**:
  - Dilarang menggunakan skrip crawler yang mengambil fallback otomatis (`murls[0]`) dari mesin pencari web umum tanpa validasi domain resmi dan verifikasi visual.
  - Dilarang memasang foto non-kosmetik (seperti jok mobil, karabiner, poster, dokumen edaran dinas, buku, atau adegan drama) pada katalog kosmetik.
- **PRINSIP KEJUJURAN MEDIA (HONEST PLACEHOLDER PRINCIPLE)**:
  - Lebih baik membiarkan produk menampilkan status teks **"Foto belum tersedia"** (tanpa emoji) daripada menampilkan kemasan fisik yang salah atau menyesatkan.
  - Pengguna memahami bentuk fisik asli produk di pasaran; menampilkan foto yang salah akan menghancurkan kepercayaan pengguna terhadap aplikasi.
- **PROTOKOL VERIFIKASI PACKSHOT RESMI**:
  - Seluruh foto produk wajib bersumber dari katalog resmi (Female Daily / Official Store).
  - Wajib diverifikasi secara visual melalui browser nyata (§8) untuk memastikan gambar merupakan kemasan botol/tube/jar asli dari produk dan brand terkait.
- **DILARANG MEMBUAT KLAIM STATUS TANPA AUDIT VISUAL**:
  - Agent dilarang mengklaim kumpulan foto "sudah beres" atau "foto asli" hanya berdasarkan jumlah file atau ukuran byte di disk.
  - Klaim keberhasilan foto produk hanya sah jika didukung oleh bukti audit sampel visual nyata.

## 15. Aturan Desain UI (Anti-Slop & Taste-Skill)
- **Urutan prioritas aturan** bila bertentangan: `AGENTS.md` > `docs/DESIGN.md` > anti-slop (`miqdadbadjuber/anti-slop`, skill `antislop` dan turunannya) > taste-skill (`Leonxlnx/taste-skill`, skill `taste-skill`).
- **Jenis layar**: Sensereine adalah *app screen*, bukan landing page. Pakai `./.agents/skills/taste-skill/references/app-screens.md`; kelonggaran app screen (border 1px, label kecil, satu set ikon outline abu-abu) berlaku.
- **Arah desain** ditulis di `docs/DESIGN.md`. Setiap keputusan visual wajib punya alasan tertulis (anti-slop R-31); gaya baru di luar dokumen itu tidak boleh ditambahkan.
- **Temuan desain**: selisih kode terhadap aturan dicatat bernomor (F1, F2, …) di `docs/DESIGN.md` §9 dan dikerjakan hanya lewat task di `docs/NEXT_AND_ENHANCEMENT.md`. Temuan baru dicatat dulu, tidak langsung diperbaiki.
- **Lokasi skill**: `./.agents/skills/<nama>/SKILL.md` (lokasi discovery standar, tanpa `skills.json`; jangan buat folder `skills/` lain). Folder output `.taste-skill/` dan `graphify-out/` tidak di-commit.
- **Definisi selesai task UI** (semua wajib, dengan bukti; skrip di `./.agents/skills/taste-skill/scripts/`):
  1. `lint.mjs --app` tanpa FAIL baru pada file yang disentuh.
  2. `inspect.mjs --app` 0 FAIL di lebar 1440, 768, dan 390 untuk layar yang disentuh.
  3. Delivery Gate anti-slop (`./.agents/skills/antislop/SKILL.md`): PASS/FAIL per butir dengan bukti.
  4. Screenshot browser nyata di ketiga lebar (§8).

## 16. Verifikasi Kriteria Selesai (Pelajaran Audit 2026-10-28)
Aturan ini lahir dari audit lintas model: beberapa task ditandai `[x]` padahal kriteria tertulisnya belum terbukti.
- **Kriteria tertulis = definisi selesai**: task baru boleh `[x]` jika *setiap* kalimat di "Kriteria selesai" terbukti. Test hijau saja tidak cukup bila kriteria menyebut hal lain.
- **Cek seluruh cakupan**: jika kriteria menyebut "seluruh `index.html`" atau "semua kategori", periksa semuanya (grep seluruh file), bukan satu bagian saja.
- **Cakupan data wajib disebut**: klaim berbasis cache/sampel harus menulis angka cakupan, mis. `41 / 8.365 ulasan`. Dilarang membuat fallback yang menempelkan data milik entitas lain (mis. kata global dilabeli sebagai driver brand tertentu).
- **Klaim visual = screenshot semua layar terdampak**: jika perubahan menyentuh beberapa panel, setiap panel wajib di-screenshot, bukan hanya hero.
- **Dilarang klaim tanpa bukti**: tidak boleh menulis "100%", durasi riset, atau "sudah diuji" tanpa output terminal/screenshot yang menyertainya.
- **Hormati batas instruksi**: jika user bilang "jangan ubah project", jangan menulis file apa pun ke dalam repo; simpan di folder artifact.
- **Hormati urutan dependensi task**: task bertanda "setelah X" tidak boleh dikerjakan sebelum X selesai.

