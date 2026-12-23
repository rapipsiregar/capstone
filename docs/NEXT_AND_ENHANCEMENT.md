# Next Tasks & Enhancement Backlog

Dokumen rencana aktif (**TODO** / *checkpoint* lintas sesi) proyek Sensereine, Capstone Design Kosmetik Halal, mengikuti aturan workflow `../AGENTS.md` (termasuk Peran Eksekusi). Jika laptop ditutup atau sesi berpindah, cukup ketik `n` (1 task) atau `n{x}` (misal `n3`) pada sesi berikutnya untuk melanjutkan otomatis dari kotak `[ ]` pertama di bawah.

## Aturan Dokumen

- **Status:** `[ ]` TODO · `[x]` DONE · `[~]` digabung / dibatalkan (alasan ditulis).
- **Ukuran task:** satu tujuan, satu bukti. Tiap seksi berisi **tepat 3 task** (`../AGENTS.md` Agent Instructions §1).
- **Eksekusi:** berurutan dari atas, satu per satu, disertai log iterasi di `./log/` (Agent Instructions §2b) dan protokol TDD (Agent Instructions §9). Tidak ada push ke GitHub kecuali user memintanya; commit lokal hanya atas permintaan user.
- **Kriteria selesai:** dibuktikan dengan output terminal, test, atau screenshot (Agent Instructions §7 & §16). Task UI juga wajib memenuhi definisi selesai UI (Agent Instructions §15) dan `./DESIGN.md`.
- **Task yang mengubah UI (3.2, 4.1, 4.2, 4.3, 5.1, dan 6.1 sampai 6.3):** pakai skill `antislop` mode *during* (aturan diterapkan sejak menulis kode, ditutup Delivery Gate) dan skill `playwright` dengan **browser yang terlihat** (`headless=False`, diperlambat) agar user memantau langsung dari layar laptop. Tangkapan layar 1440, 768, dan 390 tetap disimpan sebagai bukti.
- **Acuan:** CD-3 final adalah acuan utama (CD-3 > CD-2 > CD-1 > LKS). Dokumen CD tidak boleh diubah.

## Hasil Siklus Ini (2026-12-23, commit lokal)

- **Data:** split bersama `13.633 / 1.948 / 3.896`; `19.485 / 19.485` ulasan katalog memiliki prediksi ketiga model.
- **Model pada `3.896` ulasan uji** terhadap *silver label*, bukan label manusia: kepercayaan Macro F1 `85,38%` (target tercapai), sentimen `67,22%`, aspek `81,64%` (keduanya belum tercapai).
- **Terbuka:** F5 (`./DESIGN.md` §9), label manusia, nomor BPOM Raiku Beauty, bukti skala usaha, dan uji usabilitas oleh tim.

## Baseline Awal Siklus (checkpoint GitHub `bfaf300`, 2026-12-23)

- **Data:** `19.485` ulasan, `5` brand UMKM, `188` produk, `38` kategori. Split trust `12.508 / 1.787 / 3.574`.
- **Model:** baru model trust. Accuracy `94,29%` dan Macro F1 `86,14%`, diukur terhadap label rubrik otomatis (*silver label*), bukan label manusia.
- **Aspek:** `7` aspek Tabel 3.1, masih dideteksi aturan klausa. **Sentimen:** belum ada.
- **Aplikasi:** dashboard 3 tingkat dan grafik 3 dimensi berjalan; `73/73` test lulus.
- Riwayat task siklus sebelumnya (3 dimensi & aspek komunikasi) tersimpan di commit `bfaf300` dan `./log/`.

## Keputusan Terkunci (2026-12-23)

1. **Tiga model *single-task*** `indobenchmark/indobert-base-p1` (sentimen, aspek, trust) sesuai Alternatif 3 CD-3 final yang sudah di-ACC dosen pembimbing. Tanpa *Multi-Task Learning*.
2. **7 aspek komunikasi** sesuai Tabel 3.1. `Pelayanan` tidak dipakai.
3. **Nama pengulas** sengaja disimpan di data lokal dan hanya ditampilkan 3 huruf pertama. CSV yang memuatnya tidak di-push karena repo GitHub publik.
4. **Pelabelan manusia ditunda.** Sampai tersedia, model memakai *silver label*, dan setiap metrik wajib menyebut sumber labelnya.
5. **Ulasan arsip brand lain hanya untuk melatih** (disetujui user). Arsip dipakai sebagai tambahan data latih model aspek karena di 5 brand aktif hanya ada `25` ulasan Kehalalan, `13` Sertifikasi Halal, dan `114` BPOM, sedangkan arsip memuat `548` ulasan halal dan `1.201` ulasan BPOM. Ulasan arsip **tidak boleh** masuk data validasi, data uji, katalog, API, atau UI. UI web tetap 5 brand UMKM.

---

## TODO

### 6. Foto Brand & Produk Lebih Besar (didahulukan; temuan F3 di `./DESIGN.md` §9)

*Dikerjakan pertama karena tidak bergantung pada data atau model, dan Task 4.2 serta 4.3 akan dibangun di atas tata letak barunya. Ukuran di bawah adalah target awal; boleh disesuaikan setelah dilihat user di browser, dengan alasan ditulis di `./DESIGN.md`.*

- [x] **Task 6.1: Logo brand di beranda (`#/`)**: ubah logo `56x56` di samping nama menjadi area logo selebar kartu dengan tinggi sekitar `132px` di bagian atas kartu, lalu nama, kategori, dan jumlah ulasan di bawahnya. Logo memanjang (Envygreen, Kleveru) mendapat ruang lebar, dan logo tidak ditampilkan lebih besar dari file aslinya (Raiku hanya `215px`).
  - *Kriteria selesai:* kelima logo utuh, tidak terpotong, dan tidak pecah; nama dan angka antar-kartu dalam satu baris sejajar; kelima brand terlihat tanpa scroll di 1440x900; definisi selesai UI terpenuhi.
  - *Bukti (2026-12-23):* area logo `132px` selebar kartu di 1440, 768, dan 390; logo tampil maksimal `279x81` (Roro Mendut) dan `268x107` (Kleveru), tidak pernah melebihi file asli; kartu terbawah berakhir di `778px` dari `900px`; nama dan angka sejajar per baris. Diukur browser nyata di `../tests/test_ui_media.py` dan `../tests/test_ui_flows.py`; `lint.mjs` dan `inspect.mjs` 0 FAIL. Tangkapan layar: `./log/bukti/6.1-home-*.jpg`. Log: `./log/2026-12-23-1035-6.1.md`.
- [x] **Task 6.2: Foto di daftar produk (`#/brand`)**: perbesar foto dari `56x56` menjadi sekitar `120x150` (rasio 4:5) di 1440 dan 768, serta `96x120` di 390, lalu susun ulang nama, batang kepercayaan, dan penjelasan agar seimbang di sampingnya. Rasio potret dipilih karena `133` dari `189` foto produk berbentuk potret dan `56` persegi.
  - *Kriteria selesai:* kemasan utuh tanpa terpotong (`object-fit: contain`); status "Foto belum tersedia" berukuran sama dengan foto; minimal 3 produk terlihat utuh pada layar pertama 1440x900; tidak ada pergeseran tata letak saat foto dimuat; definisi selesai UI terpenuhi untuk kelima brand.
  - *Bukti (2026-12-23):* bingkai foto `120x150` di 1440 dan 768 serta `96x120` di 390 untuk kelima brand, `object-fit: contain`, status "Foto belum tersedia" berukuran sama, 3 produk utuh berakhir di `846px` dari `900px`, dan posisi baris tidak berubah saat foto yang ditahan akhirnya dimuat. Diuji di browser nyata lewat `../tests/test_ui_media.py` (15 kombinasi brand dan lebar) dan `../tests/test_ui_flows.py`; `lint.mjs` dan `inspect.mjs` 0 FAIL untuk kelima brand. Bukti: `./log/bukti/6.2-*.jpg`, `./log/2026-12-23-1040-6.2.md`.
- [x] **Task 6.3: Foto di halaman produk (`#/product`)**: perbesar foto dari `64x64` menjadi sekitar `240x300` di 1440, `200x250` di 768, dan `160x200` di 390. Foto ditempatkan sejajar dengan nama produk dan konklusi kepercayaan, bukan mendorong konklusi ke bawah.
  - *Kriteria selesai:* foto tidak ditampilkan lebih besar dari file aslinya (yang terkecil `146x185`, `envygreen-bounce-glow-overnight-mask.jpg`); nama produk dan persentase High, Moderate, Low tetap terlihat tanpa scroll di 1440x900 dan 768x1024; produk tanpa foto tidak menyisakan ruang kosong yang janggal; ukuran `64x64` di `./DESIGN.md` §1 diperbarui; definisi selesai UI terpenuhi.
  - *Bukti (2026-12-23):* foto `240x300` / `200x250` / `160x200` di samping nama dan konklusi dalam satu panel; foto terkecil tampil `146x185`, sama dengan file aslinya; persentase High, Moderate, Low berakhir di `319px` (1440x900) dan `318px` sampai `378px` (768x1024), jadi terlihat tanpa scroll; produk tanpa foto memakai lebar penuh dengan keterangan jujur; `./DESIGN.md` §1 diperbarui. Diuji di `../tests/test_ui_product.py`; `lint.mjs` dan `inspect.mjs` 0 FAIL. Bukti: `./log/bukti/6.3-*.jpg`, `./log/2026-12-23-1046-6.3.md`.

### 1. Perbaikan Label & Data Latih
- [x] **Task 1.1: Kurangi salah deteksi aturan aspek (`../backend/services/aspect_lexicon.py`, `../backend/services/communication_aspects.py`)**: perbaiki tiga pola salah: (a) masalah kulit yang membaik terbaca sebagai keluhan `Keamanan` (*"bruntusan dan jerawatku udah mulai ilang"*); (b) kondisi kulit awal atau negasi informal terbaca sebagai keluhan `Kualitas` (*"kulit saya yg kusam"*, *"gaada rasa lengket"*); (c) kata *"kemasan"* saja langsung dihitung `Kualitas` positif.
  - *Kriteria selesai:* contoh dari ketiga pola menjadi test regresi yang lulus; katalog dibangun ulang tetap `19.485` baris; 50 ulasan acak bertanda keluhan dibaca manual sebelum dan sesudah perbaikan, dan kedua tingkat kesalahannya ditulis di log dengan hasil sesudah yang lebih rendah.
  - *Bukti (2026-12-23):* `60` test regresi dan aturan aspek lulus, termasuk contoh dari ketiga pola (`../tests/test_aspect_false_positives.py`); katalog dibangun ulang tetap `19.485` baris. Pembacaan 50 ulasan acak bertanda keluhan oleh AI agent: salah tanda `28/50` (56%) sebelum dan `14/50` (28%) sesudah, memakai sampel baru yang belum pernah dibaca. Rincian per ulasan: `./log/bukti/1.1-audit-keluhan.csv`. Log: `./log/2026-12-23-1130-1.1.md`.
- [x] **Task 1.2: Label silver sentimen dari teks**: buat rubrik sentimen (positif, netral, negatif) dari isi teks tanpa memakai rating bintang (CD-1 §2.2 mengkritik pelabelan dari rating) dan simpan sebagai kolom `label_sentimen`.
  - *Kriteria selesai:* test mencakup negasi, ulasan campuran, dan ulasan netral; `19.485` baris terisi; sebaran kelas serta kesesuaiannya dengan rating dilaporkan sebagai pembanding saja.
  - *Bukti (2026-12-23):* test negasi, ulasan campuran, dan netral lulus (`../tests/test_sentiment_annotator.py`), termasuk bukti bahwa membalik rating tidak mengubah label. `19.485 / 19.485` baris terisi: Positif `17.750`, Netral `1.163`, Negatif `572`. Pembanding saja: kesesuaian dengan rating `90,41%`, kappa `0,35`. Log: `./log/2026-12-23-1150-1.2.md`.
- [x] **Task 1.3: Split bersama untuk tiga target & data uji tanpa saringan rating (setelah 1.1 dan 1.2)**: bangun split 70/10/20 yang memuat label sentimen, 7 aspek, dan trust. Ulasan halal dan BPOM dari `../data/archive/` disimpan di berkas latih tambahan yang terpisah, khusus untuk aspek. Data uji tidak lagi disaring memakai rating. Saat ini `1.615` ulasan berada di luar split dan kecocokan model trust di sana hanya `19,5%`.
  - *Kriteria selesai:* tidak ada teks yang sama antar-split maupun antara arsip dan validasi/uji; test membuktikan validasi, uji, dan katalog hanya berisi 5 brand; test membuktikan rating tidak menyaring `test.csv`; jumlah dan alasan setiap baris yang dikeluarkan tercatat di log.
  - *Bukti (2026-12-23):* `19.485` ulasan = `13.633` train + `1.948` val + `3.896` test + `8` dikeluarkan karena isi teks (rinciannya di log). `../tests/test_joint_splits.py` membuktikan tidak ada teks yang sama antar-split maupun dengan arsip, validasi, uji, dan katalog hanya berisi 5 brand, dan rating tidak menyaring `test.csv`. `1.554` ulasan arsip disimpan di berkas latih terpisah khusus aspek. Log: `./log/2026-12-23-1210-1.3.md`.

### 2. Tiga Model IndoBERT Single-Task (CD-3 §1.3, §3.4)
- [x] **Task 2.1: Latih ulang model trust dengan parameter CD-3 (setelah 1.3)**: 128 token, learning rate `2e-5`, batch 16, dropout `0,3`, 3 sampai 5 epoch dengan early stopping, dan bobot kelas sesuai Persamaan 4. Saat ini program memakai 256 token, `3e-5`, dan bobot yang dihaluskan (pangkat `0,52`).
  - *Kriteria selesai:* `training_history.json` mencatat semua parameter tersebut; metrik pada `test.csv` baru dilaporkan apa adanya beserta target `>= 85%`; model lama tetap tersimpan sampai model baru selesai dibandingkan.
  - *Bukti (2026-12-23):* `../models/indobert_trust/training_history.json` mencatat 128 token, `2e-5`, batch 16, dropout `0,3`, 5 epoch (terbaik epoch 5), dan bobot kelas Persamaan 4. Pada `3.896` ulasan `test.csv`: Accuracy `92,20%` dan Macro F1 `85,38%` terhadap *silver label* (target `>= 85%` tercapai, F1 Low Trust `75,24%`). Validasi model baru dibanding lama: Macro F1 `83,00%` dan `72,66%`. Model lama tetap ada di `../models/indobert_trust_lama/`. Log: `./log/2026-12-23-1130-2.1.md`.
- [x] **Task 2.2: Latih model sentimen (setelah 1.3)**: model terpisah di `../models/indobert_sentiment/` dengan Softmax 3 kelas dan Focal Loss berbobot kelasnya sendiri.
  - *Kriteria selesai:* model dapat dimuat ulang; Accuracy, Precision, Recall, Macro F1, dan confusion matrix dihitung dari `test.csv`; hasil menyebut *silver label* dan apakah target `>= 85%` tercapai.
  - *Bukti (2026-12-23):* `../models/indobert_sentiment/` dapat dimuat ulang (`../tests/test_model_results.py`). Pada `3.896` ulasan `test.csv`: Accuracy `92,76%`, Macro Precision `71,91%`, Macro Recall `65,27%`, Macro F1 `67,22%`, dan confusion matrix tersimpan di `../models/evaluation_metrics.json` terhadap *silver label*. **Target `>= 85%` belum tercapai:** hanya Accuracy yang lewat; F1 Netral `48,00%` dan Negatif `56,67%` rendah karena contoh latihnya sedikit (818 dan 401 dari 13.633). Log: `./log/2026-12-23-1145-2.2.md`.
- [x] **Task 2.3: Latih model aspek multi-label (setelah 1.1 dan 1.3)**: model terpisah di `../models/indobert_aspect/` dengan Sigmoid 7 label, binary focal loss (Persamaan 6), dan ambang per aspek yang ditentukan dari data validasi. Data latih ditambah ulasan arsip dari Task 1.3.
  - *Kriteria selesai:* Precision, Recall, F1, dan jumlah contoh uji dilaporkan per aspek, ditambah Macro F1, `1 - Hamming Loss`, dan exact match ratio; aspek dengan contoh uji sangat sedikit ditandai jelas sebagai tidak stabil; jumlah data latih dari arsip dan dari 5 brand dilaporkan terpisah.
  - *Bukti (2026-12-23):* diuji sekali pada `3.896` ulasan. `1 - Hamming Loss` **98,59%**, exact match `90,66%`, Macro Precision `81,46%`, Macro Recall `81,92%`, **Macro F1 `81,64%`**, jadi **target `>= 85%` belum tercapai**. Precision, Recall, F1, dan jumlah contoh per aspek ada di `./log/2026-12-23-1200-2.3.md` dan `../models/evaluation_metrics.json`. Aspek tidak stabil (contoh uji di bawah 30): `BPOM` (20), `Kehalalan` (5, F1 0%), `Sertifikasi Halal` (5). Data latih: `13.633` dari 5 brand dan `1.554` dari arsip. Metrik memakai *silver label*, bukan label manusia. Test: `../tests/test_model_results.py`.

### 3. Explainable AI & Penyimpanan Hasil Inferensi
- [x] **Task 3.1: Uji fidelitas dengan pembanding acak (CD-2 Tabel 3)**: tambahkan comprehensiveness, sufficiency, dan pembanding penghapusan kata acak ke `evaluate_xai_fidelity`. Pengukuran awal model trust saat ini: `0,317` dibanding acak `0,036` pada `120` sampel.
  - *Kriteria selesai:* `../models/evaluation_metrics.json` memuat ketiga nilai; penurunan akibat kata terpenting lebih besar daripada kata acak; cakupan sorotan `>= 95%` dari sampel uji dengan jumlah sampel disebutkan.
  - *Bukti (2026-12-23):* model kepercayaan pada `400` ulasan uji acak: comprehensiveness **0,3124**, sufficiency `0,0580`, penghapusan kata acak `0,0465`; cakupan sorotan **100%** (`400/400`). Ketiga nilai tersimpan di `../models/evaluation_metrics.json`. Test: `../tests/test_xai_fidelity.py`. Log: `./log/2026-12-23-1205-3.1.md`.
- [x] **Task 3.2: PartitionSHAP untuk model sentimen dan aspek (setelah 2.2 dan 2.3)**: perluas penjelasan ke sentimen dan aspek yang terdeteksi (CD-3 §1.3.2 butir 5) dengan cache terpisah per target.
  - *Kriteria selesai:* test membuktikan atribusi dihitung dari model target yang benar dan cache antar-target tidak tertukar; uji fidelitas Task 3.1 dijalankan untuk ketiga model.
  - *Bukti (2026-12-23):* cache terpisah `../models/shap_cache_sentiment.json` dan `../models/shap_cache_aspect.json` (masing-masing `1.786 / 19.485` ulasan); cache berisi target lain ditolak dan atribusi terbukti berasal dari model targetnya (`../tests/test_xai_targets.py`). Fidelitas 400 ulasan uji: kepercayaan `0,3124`, sentimen `0,1549`, aspek `0,1512`, semuanya di atas kata acak (`0,0465`, `0,0224`, `0,0251`). UI "Kata penentu sentimen dan aspek": `lint.mjs` dan `inspect.mjs` 0 FAIL, `../tests/test_ui_review_words.py`. Bukti: `./log/bukti/3.2-*.jpg`, `./log/2026-12-23-1210-3.2.md`.
- [x] **Task 3.3: Inferensi seluruh katalog & skema Tabel 3.4 (setelah 2.1 sampai 2.3)**: simpan prediksi dan confidence score ketiga model untuk `19.485` ulasan di kolom terpisah dari label rubrik (`pred_sentiment`, `conf_sentiment`, `pred_aspect`, `conf_aspect`, `pred_trust_level`, `conf_trust`, `trust_dimension`).
  - *Kriteria selesai:* `19.485 / 19.485` baris memiliki prediksi; setiap aspek masuk tepat satu dimensi; `POST /api/v1/products` mengisi kolom yang sama.
  - *Bukti (2026-12-23):* `19.485 / 19.485` baris terisi pada ketujuh kolom oleh `../scripts/infer_catalog.py`; setiap aspek dipetakan ke tepat satu dimensi; `POST /api/v1/products` mengisi kolom yang sama. Test: `../tests/test_catalog_inference.py`. Log: `./log/2026-12-23-1215-3.3.md`.

### 4. REST API & Dashboard (CD-3 §3.4.6, §3.5)
- [x] **Task 4.1: Angka dashboard dari prediksi model (setelah 3.3)**: proporsi trust produk dan brand dihitung dari `pred_trust_level` (Persamaan 12), dan grafik dimensi memakai `pred_aspect`. Arah kepercayaan tinggi atau keluhan per aspek tetap dari aturan klausa, karena model aspek hanya mendeteksi keberadaan aspek.
  - *Kriteria selesai:* test membuktikan angka API sama dengan hitungan kolom prediksi; nilai cadangan `High Trust` dan `0,85` di `product_detail_service.py` diganti status kosong yang jujur.
  - *Bukti (2026-12-23):* angka API terbukti sama dengan hitungan langsung kolom prediksi untuk 3 produk, satu brand, dan saringannya (`../tests/test_prediction_summaries.py`); nilai cadangan `High Trust` dan `0,85` dihapus dan tampil sebagai "Belum dianalisis" (`../tests/test_ui_predictions.py`). Temuan F4 selesai. `lint.mjs` dan `inspect.mjs` 0 FAIL. Bukti: `./log/bukti/4.1-*.jpg`, `./log/2026-12-23-1220-4.1.md`.
- [x] **Task 4.2: Ringkasan sentimen & skor keyakinan (setelah 4.1)**: tampilkan proporsi positif, netral, dan negatif serta aspek paling dominan di halaman produk, dan skor keyakinan pada kartu ulasan dengan keterangan bahwa itu keyakinan sistem, bukan tingkat kepercayaan publik (CD-2 §2).
  - *Kriteria selesai:* seluruh angka berasal dari API; definisi selesai UI (`../AGENTS.md` §15) terpenuhi di 1440, 768, dan 390.
  - *Bukti (2026-12-23):* proporsi sentimen, aspek paling dibahas, dan keyakinan per ulasan di API terbukti sama dengan kolom prediksi (`../tests/test_sentiment_summary.py`), dan angka di layar sama dengan API di 1440, 768, dan 390 (`../tests/test_ui_sentiment.py`). Keterangan "bukan tingkat kepercayaan publik" tampil di atas daftar ulasan. `lint.mjs` dan `inspect.mjs` 0 FAIL. Bukti: `./log/bukti/4.2-*.jpg`, `./log/2026-12-23-1225-4.2.md`.
- [x] **Task 4.3: Filter periode ulasan**: tambahkan filter periode di halaman produk memakai `waktu_timestamp` (data tersedia Mei 2016 sampai Desember 2026).
  - *Kriteria selesai:* ringkasan, grafik, dan daftar ulasan berubah konsisten mengikuti periode; periode tanpa ulasan menampilkan status kosong yang jujur; definisi selesai UI terpenuhi.
  - *Bukti (2026-12-23):* ringkasan, grafik, dan daftar diuji untuk seluruh tahun katalog pada satu produk dan jumlahnya sama dengan total (`../tests/test_period_filter.py`); perubahan di layar dan periode kosong diuji di 1440, 768, dan 390 (`../tests/test_ui_period.py`). `lint.mjs` dan `inspect.mjs` 0 FAIL. Bukti: `./log/bukti/4.3-*.jpg`, `./log/2026-12-23-1230-4.3.md`.

### 5. Bukti Kelayakan & Pengujian Pengguna
- [x] **Task 5.1: Registri bukti Halal & UMKM kelima brand**: catat nomor sertifikat BPJPH, tanggal cek, sumber, dan dasar skala UMKM (UU 20/2008, PP 7/2021) untuk tiap brand.
  - *Kriteria selesai:* setiap brand memiliki bukti dengan tautan sumber, atau ditulis "belum ditemukan". Dilarang mengisi dengan perkiraan. Klaim "bersertifikat Halal & BPOM" di README dan UI disesuaikan dengan hasilnya.
  - *Bukti (2026-12-23):* kelima brand memiliki nomor sertifikat dan tautan direktori resmi BPJPH; nomor BPOM dari situs resmi ada untuk empat brand dan **belum ditemukan** untuk Raiku Beauty; bukti skala UMKM **belum ditemukan** untuk kelima brand. Klaim "bersertifikat Halal & BPOM" dihapus dari seluruh dokumen, dan UI tidak memuatnya. Registri: `./registri-halal-umkm.md`. Test: `../tests/test_evidence_registry.py`. Log: `./log/2026-12-23-1235-5.1.md`.
- [x] **Task 5.2: Uji perangkat RAM 8 GB tanpa GPU (setelah 4.1)**: jalankan dashboard dengan CUDA dimatikan, lalu ukur RAM puncak dan waktu respons halaman yang hasilnya sudah tersimpan.
  - *Kriteria selesai:* hasil pengukuran tersimpan di `../models/efficiency_benchmark.json`; RAM puncak proses dan waktu respons dilaporkan apa adanya, dengan keterangan bila diuji di laptop 15 GB, bukan perangkat 8 GB sungguhan.
  - *Bukti (2026-12-23):* diukur dengan CUDA dimatikan di laptop 16 GB terpasang (sekitar 15 GB terpakai sistem), **bukan perangkat 8 GB sungguhan**: RAM puncak server `664,9 MB` untuk halaman tersimpan dan `2.326,1 MB` setelah ketiga model dipakai; median respons beranda `0,027`, brand `0,132`, produk `0,039` detik. Halaman yang belum tersimpan butuh `18,9` detik. Hasil: `../models/efficiency_benchmark.json` (`tanpa_gpu`). Test: `../tests/test_low_ram_benchmark.py`. Log: `./log/2026-12-23-1240-5.2.md`.
- [x] **Task 5.3: Perangkat uji usabilitas ISO 9241-11 (setelah 4.3)**: siapkan skenario tugas, lembar catat waktu, dan kuesioner Likert 1 sampai 5 untuk minimal 5 pelaku UMKM kosmetik halal, beserta skrip penghitung hasil.
  - *Kriteria selesai:* perangkat siap cetak dan skrip menghitung penyelesaian tugas (target `>= 80%`), median waktu, serta rata-rata kepuasan (target `>= 4,0`). Lembar respons tetap kosong sampai diisi responden asli.
  - *Bukti (2026-12-23):* perangkat 4 halaman A4 di `./usabilitas/perangkat-uji.html` dengan lembar isian yang masih kosong; `../scripts/score_usability.py` menghitung penyelesaian, median waktu, dan kepuasan, serta menolak memberi keputusan di bawah 5 responden. Pengujian ke pelaku UMKM belum dilakukan dan dikerjakan tim. Test: `../tests/test_usability_kit.py`. Log: `./log/2026-12-23-1245-5.3.md`.

---

## Notes (bukan task aktif)

- **Pelabelan manusia (dikerjakan nanti):** CD-3 meminta dua anotator, Cohen's kappa, dan sekitar `3.000` ulasan untuk ketiga target. Yang tersedia baru lembar buta `120` ulasan khusus trust di `../data/used/gold_set/` dengan `0` isian. Setelah label manusia tersedia, Task 2.1 sampai 2.3 perlu dilatih dan dievaluasi ulang. Sebelum itu, `>= 85%` belum boleh disebut sebagai ketepatan menurut manusia.
- **Bahan jawaban seminar (dokumen CD terkunci):**
  - Tabel 3.3, Persamaan 3, 6, dan 11, serta Gambar 3.1 dan 3.2 CD-3 masih menulis 8 aspek. Yang berlaku adalah 7 sesuai Tabel 3.1.
  - Dimensi "Transparansi dan responsivitas" kini hanya berisi `Transparansi Informasi`; jelaskan bahwa responsivitas belum diukur sebagai aspek tersendiri.
  - Warna sorotan ditulis hijau/merah di sebagian besar CD-3, tetapi monokrom di §3.4.4. Program memakai hijau/merah.
  - Jadwal ditulis 15 minggu di teks dan 14 minggu di Tabel 4.1. "Simulasi uji kalimat langsung" di Tabel 3.2 tidak dibuat.
