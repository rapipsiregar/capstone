# 2026-12-23 03:25 - Perencanaan Fitur Pemetaan 8 Aspek Komunikasi ke 3 Dimensi Kepercayaan (Tabel 3.1 CD-3)

## Permintaan
Menyusun pembaruan spesifikasi arah desain pada `../DESIGN.md` dan rencana kerja terstruktur pada `../NEXT_AND_ENHANCEMENT.md` hasil sesi *brainstorming* untuk menghadirkan **8 Aspek Komunikasi** dan **Grafik Tiga Dimensi Kepercayaan Publik** sesuai Tabel 3.1 `../../z. Dokumen Capstone Design/FTE-CD-3 [REV-01].pdf` serta tata letak wireframe halaman produk (`../wireframe/kerangka_page_3_halaman_produk.png`).

## Langkah
1. Membaca Tabel 3.1 dan arsitektur di `../../z. Dokumen Capstone Design/FTE-CD-3 [REV-01].pdf` serta catatan riwayat keputusan di `../../z. Dokumen Capstone Design/Laporan_Audit_CD_dan_Program_CHARM.pdf`.
2. Memprofilkan sebaran riil ke-8 aspek komunikasi pada dataset aktif `../../data/used/processed/catalog_reviews_umkm.csv` (`19.485` ulasan 5 brand UMKM, termasuk `591` ulasan `Raiku Beauty - Pressed Powder`) untuk mengidentifikasi ketimpangan frekuensi antar-aspek (*Kualitas* `~84,1%` vs *Sertifikasi Halal* `~0,06%`).
3. Menyelaraskan tiga keputusan pengguna dan arahan dosen pembimbing:
   - Mempertahankan **1 model *Single-Task* IndoBERT** (`indobenchmark/indobert-base-p1` untuk 3 tingkat kepercayaan + `PartitionSHAP`, tanpa *re-train* Multi-Task Learning) dan mengekstrak 8 aspek Tabel 3.1 menggunakan pemecah klausa kontekstual berbasis kalimat.
   - Memisahkan batang `Kepercayaan tinggi` vs `Ragu atau keluhan` berdasarkan **arah klausa pada aspek terkait** (dengan deduplikasi per ulasan).
   - Menampilkan panel penuh `Grafik Tiga Dimensi Kepercayaan` di bawah dua panel konklusi atas pada `#/product`, dilengkapi **sub-ringkasan angka ke-8 aspek** di bawah tiap grup batang dimensi dan **tag aspek komunikasi** pada setiap kartu ulasan.
4. Memeriksa anggaran ukuran berkas (`<= 256 LOC`) di `../../backend/` dan `../../frontend/` (`routes.py` saat ini `256 LOC`, `trust_annotator.py` `255 LOC`, `detail_xai.js` `225 LOC`, `style.css` `213 LOC`) agar rencana task menyertakan pemisahan modul baru (`communication_aspects.py`, `product_detail_service.py`, `dimension_chart.js`).
5. Memperbarui `../DESIGN.md` (termasuk alasan tertulis setiap keputusan visual dan temuan selisih desain `F1` serta `F2`) dan menyusun 5 seksi x 3 task = 15 task `[ ]` di `../NEXT_AND_ENHANCEMENT.md`.

## Hasil
- `../DESIGN.md` berhasil diperbarui dengan spesifikasi lengkap Panel `Grafik Tiga Dimensi Kepercayaan`, aturan skala proporsi `%` per dimensi disertai label `n ulasan`, pembeda batang solid (`--high-bar`) vs garis putus-putus (`dashed var(--low)`), sub-ringkasan 8 aspek, tag aspek kartu ulasan, serta pencatatan temuan `F1` dan `F2`.
- `../NEXT_AND_ENHANCEMENT.md` berhasil diperbarui memuat 5 seksi x 3 task (`Task 1.1` s.d. `Task 5.3`, seluruhnya berstatus `[ ]`, satu tujuan dan satu bukti per task, bebas path absolut, dan bebas em-dash). Atas arahan user, pembahasan sinkronisasi/revisi dokumen laporan `CD-1` s.d. `CD-3` dihapus dari backlog karena dikerjakan secara terpisah oleh anggota kelompok, sehingga `Task 5.3` difokuskan murni pada dokumentasi teknis internal repositori (`README.md`, `AGENTS.md`, `DESIGN.md`, `feature-list.md`).

## Kondisi Codebase Saat Ini
- Belum ada berkas kode aplikasi (`../../backend/`, `../../frontend/`, `../../scripts/`, `../../tests/`) yang diubah pada tahap perencanaan ini; `52/52 pytest` dan model tunggal IndoBERT (`Accuracy 94,29%`, `Macro F1 86,14%`) tetap berada pada baseline stabil Opsi 1B.

## Pertimbangan Sesi Berikutnya
- Saat mengeksekusi `Task 1.1` dan `Task 1.2`, perhatikan ungkapan ajakan positif seperti `"jangan sampe nyesel belum coba"` dan klausa kepraktisan kemasan seperti `"ga tumpah"` pada `Raiku Beauty - Pressed Powder` agar tidak salah masuk ke kutub `Ragu atau keluhan`.
- Pastikan `../../backend/services/trust_annotator.py` (`255 LOC`) dan `../../backend/api/routes.py` (`256 LOC`) tidak melampaui batas `256 LOC` dengan mendelegasikan fungsi baru ke `communication_aspects.py` dan `product_detail_service.py`.
