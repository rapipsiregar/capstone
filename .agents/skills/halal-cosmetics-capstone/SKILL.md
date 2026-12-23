---
name: halal-cosmetics-capstone
description: >-
  Runbook teknis resmi proyek Sensereine: pengolahan dataset 5 brand kosmetik lokal di data/used/,
  preprocessing Bahasa Indonesia, deteksi kalimat Halal kontekstual, fine-tuning tiga model
  IndoBERT single-task (Focal Loss), eksekusi PartitionSHAP + uji fidelitas, serta FastAPI & Web UI 3 tingkat.
---

# Skill: Sensereine Halal Cosmetics NLP & XAI Capstone Workflow

Panduan prosedur teknis selaras dengan arsitektur tunggal studi fokus 5 brand kosmetik lokal.

---

## 1. Aturan Dataset & Identitas Produk (`../../../data/used/` vs `../../../data/archive/`)
- Sumber dataset mentah tunggal aktif: `../../../data/used/raw/cosmetics_reviews_umkm.csv` (`19.485` ulasan bersih hasil panen penuh Opsi 1B dari `5` brand fokus: `Roro Mendut`, `Envygreen`, `Raiku Beauty`, `Bio Beauty Lab`, `Kleveru Organics`; `188` produk unik (`190` ejaan nama di data mentah) lintas `38` kategori; dataset lama `340.993` baris diisolasi di `../../../data/archive/`).
- **Wajib lengkap `merek_umkm` dan `nama_produk`**: data tanpa identitas brand dan nama produk dilarang digunakan.
- Katalog aktif (`../../../data/used/processed/catalog_reviews_umkm.csv`, dilengkapi kolom `aspek_positif` dan `aspek_keluhan`) dan split bersama tiga target `70/10/20` (`13.633 / 1.948 / 3.896`) dibangun melalui `../../../scripts/build_dataset.py` (`../../../backend/services/dataset_splits.py`). Setelah itu jalankan `../../../scripts/infer_catalog.py`, karena membangun ulang katalog menghapus kolom prediksi. Seluruh path didefinisikan di `../../../backend/config.py`; cache PartitionSHAP (`1.786 / 19.485` ulasan) di `../../../models/shap_cache*.json`, satu berkas per model.

---

## 2. Deteksi Kalimat Halal/BPOM & Ekstraksi Klausa 7 Aspek Komunikasi (Tabel 3.1 CD-3)
- Gunakan `../../../backend/services/halal_detector.py` (`analyze_halal_and_safety_sentences`) untuk kalimat Halal, BPOM, dan isu keamanan bahan.
- Gunakan `../../../backend/services/communication_aspects.py` (bersama leksikon `../../../backend/services/aspect_lexicon.py`) untuk memecah klausa kontras dan memetakan **7 Aspek Komunikasi ke 3 Dimensi Kepercayaan Publik** sesuai Tabel 3.1 (`Kualitas dan keamanan produk`: `Kualitas`, `Keamanan`, `BPOM`; `Integritas klaim kehalalan`: `Kehalalan`, `Sertifikasi Halal`, `Klaim Produk`; `Transparansi dan responsivitas`: `Transparansi Informasi`), memisahkan arah `Kepercayaan tinggi` vs `Ragu atau keluhan` terdeduplikasi per ulasan, serta merakit `aspect_tags` kartu ulasan (`build_review_aspect_tags`) dan agregasi produk (`summarize_product_dimensions`).
- **Dilarang menyamaratakan makna**: kata pujian umum (*"bagus"*, *"cocok"*, *"ori"*, *"segel"*, *"aman"*) maupun kiasan (*"susuk halal"*, *"harga halal"*, *"uang halal"*, *"halal bihalal"*) tidak boleh dihitung sebagai klaim Halal atau BPOM; `"packing aman"` tidak dihitung sebagai `Keamanan` (layanan/pengiriman di luar 7 aspek), dan `"mengempeskan jerawat"` masuk `Kualitas` (bukan keluhan `Keamanan`).

---

## 3. Tiga Model IndoBERT *Single-Task* (CD-3 Alternatif 3)
- Tiga model `indobenchmark/indobert-base-p1` terpisah, tanpa *Multi-Task Learning*: sentimen (Softmax 3 kelas), 7 aspek (Sigmoid, ambang per aspek dari validasi), dan tingkat kepercayaan (Softmax 3 kelas). Definisi label dan folder: `../../../backend/services/model_targets.py`.
- Latih dan uji per model: `../../../scripts/train_and_evaluate.py train|evaluate --target sentiment|aspect|trust`. Parameter CD-3: 128 token, AdamW `2e-5`, batch 16, dropout `0,3`, gamma `2,0`, 3 sampai 5 epoch.
- Hasil pada `3.896` ulasan uji terhadap *silver label* (bukan label manusia): trust Accuracy `92,20%` dan Macro F1 `85,38%`; sentimen `92,76%` dan `67,22%`; aspek `1 - Hamming` `98,59%` dan `81,64%`. Target Macro F1 `>= 85%` baru tercapai pada trust.
- Ambang dan epoch dipilih hanya dari data validasi. Data uji dipakai sekali.

---

## 4. Metode Tunggal Explainable AI: PartitionSHAP
- Hanya **1 metode XAI**: `PartitionSHAP` (`shap.Explainer(..., algorithm="partition")`). Model kepercayaan di `../../../backend/services/xai_explainer.py`; sentimen dan aspek di `../../../backend/services/xai_targets.py` dengan cache terpisah.
- Uji fidelitas (`../../../scripts/evaluate_explanations.py --target ...`) memakai `400` ulasan uji acak dan pembanding penghapusan kata acak. Model kepercayaan: penurunan `0,3124` untuk 5 kata terpenting dibanding `0,0465` untuk kata acak, cakupan sorotan `100,00%`.

---

## 5. Saran Komunikasi UMKM & Alur Web UI 3 Tingkat
- Saran komunikasi & branding UMKM disusun secara agregat per produk/brand oleh `../../../backend/services/umkm_advisor.py` (merujuk aspek komunikasi Tabel 3.1 yang paling banyak diapresiasi maupun dikeluhkan) dalam bahasa pelaku usaha bebas jargon ML.
- Alur Web UI 3 tingkat (`../../../frontend/`): `/` (Direktori 5 Brand UMKM) -> `/{brand}/produk` (Daftar Produk & Penjelasan + Cuplikan Ulasan Brand dengan tag aspek) -> `/{brand}/produk/{produk}-review` (2 Panel Konklusi Kepercayaan & Halal/BPOM + Panel `Grafik Tiga Dimensi Kepercayaan` & Sub-Ringkasan 7 Aspek di `../../../frontend/dimension_chart.js` + Daftar Ulasan Bersorotan dengan tag aspek). Penambahan produk baru tersedia di API `POST /api/v1/products` (`../../../backend/services/product_detail_service.py`).
