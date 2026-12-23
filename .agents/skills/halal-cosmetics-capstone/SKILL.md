---
name: halal-cosmetics-capstone
description: >-
  Runbook teknis resmi proyek CHARM: pengolahan dataset 5 brand UMKM kosmetik Halal & BPOM di data/used/,
  preprocessing Bahasa Indonesia, deteksi kalimat Halal kontekstual, fine-tuning model tunggal
  IndoBERT (Class-Weighted Focal Loss), eksekusi PartitionSHAP + uji fidelitas, serta FastAPI & Web UI 3 tingkat.
---

# Skill: CHARM Halal Cosmetics NLP & XAI Capstone Workflow

Panduan prosedur teknis selaras dengan arsitektur tunggal studi fokus 5 brand UMKM bersertifikat Halal & BPOM.

---

## 1. Aturan Dataset & Identitas Produk (`../../../data/used/` vs `../../../data/archive/`)
- Sumber dataset mentah tunggal aktif: `../../../data/used/raw/cosmetics_reviews_umkm.csv` (`19.485` ulasan bersih hasil panen penuh Opsi 1B dari `5` brand UMKM fokus bersertifikat Halal & BPOM: `Roro Mendut`, `Envygreen`, `Raiku Beauty`, `Bio Beauty Lab`, `Kleveru Organics`; `190` produk unik lintas `38` kategori; dataset lama `340.993` baris diisolasi di `../../../data/archive/`).
- **Wajib lengkap `merek_umkm` dan `nama_produk`**: data tanpa identitas brand dan nama produk dilarang digunakan.
- Katalog aktif (`../../../data/used/processed/catalog_reviews_umkm.csv`, dilengkapi kolom `aspek_positif` dan `aspek_keluhan`) dan split terstratifikasi alami `70% train / 10% val / 20% test` dari 100% data trainable UMKM (`17.869` ulasan = `12.508 / 1.787 / 3.574`, tanpa undersampling 1:1:1) dibangun melalui `../../../scripts/build_dataset.py` (`../../../backend/services/trust_annotator.py`). Seluruh path didefinisikan di `../../../backend/config.py`; cache PartitionSHAP (`1.786 / 19.485` ulasan) di `../../../models/shap_cache.json`.

---

## 2. Deteksi Kalimat Halal/BPOM & Ekstraksi Klausa 7 Aspek Komunikasi (Tabel 3.1 CD-3)
- Gunakan `../../../backend/services/halal_detector.py` (`analyze_halal_and_safety_sentences`) untuk kalimat Halal, BPOM, dan isu keamanan bahan.
- Gunakan `../../../backend/services/communication_aspects.py` (bersama leksikon `../../../backend/services/aspect_lexicon.py`) untuk memecah klausa kontras dan memetakan **7 Aspek Komunikasi ke 3 Dimensi Kepercayaan Publik** sesuai Tabel 3.1 (`Kualitas dan keamanan produk`: `Kualitas`, `Keamanan`, `BPOM`; `Integritas klaim kehalalan`: `Kehalalan`, `Sertifikasi Halal`, `Klaim Produk`; `Transparansi dan responsivitas`: `Transparansi Informasi`), memisahkan arah `Kepercayaan tinggi` vs `Ragu atau keluhan` terdeduplikasi per ulasan, serta merakit `aspect_tags` kartu ulasan (`build_review_aspect_tags`) dan agregasi produk (`summarize_product_dimensions`).
- **Dilarang menyamaratakan makna**: kata pujian umum (*"bagus"*, *"cocok"*, *"ori"*, *"segel"*, *"aman"*) maupun kiasan (*"susuk halal"*, *"harga halal"*, *"uang halal"*, *"halal bihalal"*) tidak boleh dihitung sebagai klaim Halal atau BPOM; `"packing aman"` tidak dihitung sebagai `Keamanan` (layanan/pengiriman di luar 7 aspek), dan `"mengempeskan jerawat"` masuk `Kualitas` (bukan keluhan `Keamanan`).

---

## 3. Model Tunggal IndoBERT (3 Kelas Trust, Tanpa Klasifikasi Aspek Terpisah)
- Hanya **1 model**: `indobenchmark/indobert-base-p1` di `../../../backend/services/indobert_model.py` (`../../../backend/services/indobert_utils.py`).
- Keluaran klasifikasi tepat **3 kelas**: `Low Trust` (`0`), `Moderate Trust` (`1`), `High Trust` (`2`), tanpa label `Neutral` dan tanpa model aspek multi-task terpisah.
- Fungsi kerugian: **Class-Weighted Focal Loss ($\gamma = 2,0$, `class_weights = [2.1296, 0.5656, 0.3048]`)**.
- Target evaluasi jujur pada 20% `test.csv` penuh (`3.574` sampel, terhadap label rubrik teks): **Accuracy >= 85%** dan **Macro F1-Score >= 85%** (hasil aktual: `Accuracy = 94,29%`, `Macro F1 = 86,14%`, F1 `Low Trust = 73,95%` [Precision `80,00%`], `Moderate Trust = 87,70%`, `High Trust = 96,76%`).

---

## 4. Metode Tunggal Explainable AI: PartitionSHAP
- Hanya **1 metode XAI**: `PartitionSHAP` (`shap.Explainer(..., algorithm="partition")`) di `../../../backend/services/xai_explainer.py`.
- Menjelaskan kata/frasa pemicu prediksi serta diuji kuantitatif pada `120` sampel uji terstratifikasi dengan cakupan (`coverage = 100,0% >= 95%`) dan *deletion faithfulness confidence drop* ($\Delta P = 0,3170 > 0$).

---

## 5. Saran Komunikasi UMKM & Alur Web UI 3 Tingkat
- Saran komunikasi & branding UMKM disusun secara agregat per produk/brand oleh `../../../backend/services/umkm_advisor.py` (merujuk aspek komunikasi Tabel 3.1 yang paling banyak diapresiasi maupun dikeluhkan) dalam bahasa pelaku usaha bebas jargon ML.
- Alur Web UI 3 tingkat (`../../../frontend/`): `#/` (Direktori 5 Brand UMKM) -> `#/brand?name=...` (Daftar Produk & Penjelasan + Cuplikan Ulasan Brand dengan tag aspek) -> `#/product?...` (2 Panel Konklusi Kepercayaan & Halal/BPOM + Panel `Grafik Tiga Dimensi Kepercayaan` & Sub-Ringkasan 7 Aspek di `../../../frontend/dimension_chart.js` + Daftar Ulasan Bersorotan dengan tag aspek). Penambahan produk baru tersedia di API `POST /api/v1/products` (`../../../backend/services/product_detail_service.py`).
