# 2026-12-22 21:11 - Penyempitan Ruang Lingkup Rencana ke 5 Brand UMKM Fokus (`Roro Mendut`, `Envygreen`, `Skin Game`, `Bio Beauty Lab`, `Kleveru Organics`)

## Permintaan
Memperbarui rencana implementasi di `../NEXT_AND_ENHANCEMENT.md` sesuai keputusan akhir user setelah meninjau `./../Daftar_Urutan_Ulasan_Brand_dan_Produk_UMKM.pdf`: dataset aktif aplikasi difokuskan hanya pada **5 brand UMKM terpilih** (`Roro Mendut`, `Envygreen`, `Skin Game`, `Bio Beauty Lab`, `Kleveru Organics`), sedangkan `240` brand sisanya tidak dihapus dan disimpan ke dalam berkas arsip (`*_archive.csv`).

## Langkah
1. Memverifikasi angka empiris ke-5 brand terpilih langsung dari `../../data/processed/catalog_reviews.csv`:
   - Total aktif: **`5` brand**, **`53` produk** (`20` kategori), **`4.545` ulasan katalog** (`2.559` High Trust, `1.685` Moderate Trust, `301` Low Trust; `5` ulasan berkalimat Halal kontekstual, `30` ulasan BPOM, `3` isu keamanan).
   - Total arsip: **`240` brand**, **`336.448` ulasan** (`4.545 + 336.448 = 340.993` ulasan utuh 100%).
   - Data trainable ML: **`4.328` ulasan** -> split stratifikasi 70/10/20 tepat **`3.029` train / `433` val / `866` test** (`497` High, `335` Moderate, `34` Low di `test.csv`).
2. Memeriksa ketersediaan foto di `../../frontend/images/products/` untuk ke-5 brand (`0` file cocok dari `2` file yang ada, sehingga ke-`53` produk menampilkan placeholder jujur `"Foto kemasan belum tersedia"` sesuai `../../AGENTS.md` §14).
3. Memperbarui `../NEXT_AND_ENHANCEMENT.md` (5 seksi x 3 task = 15 task checkpoint) dengan nama berkas arsip `cosmetics_reviews_archive.csv` & `catalog_reviews_archive.csv` agar jujur secara semantik (karena arsip memuat gabungan brand korporasi dan brand UMKM kecil lainnya di luar 5 brand fokus).

## Hasil
- `../NEXT_AND_ENHANCEMENT.md` telah diperbarui ke cakupan 5 brand UMKM fokus (`4.545` ulasan, `53` produk), dengan 15 task berstatus `[ ]` yang siap dieksekusi bertahap via `n` atau `n{x}`.
- Belum ada file kode atau CSV yang diubah sebelum user memberi perintah mulai (`n` / `next` / `n3`).

## Kondisi Codebase Saat Ini
- Dataset aktif dan server Web UI masih berada pada baseline sebelum pemisahan (`340.993` ulasan, `245` brand).
- Eksekusi siap dimulai dari **Task 1.1** pada `../NEXT_AND_ENHANCEMENT.md`.

## Pertimbangan Sesi Berikutnya
- Karena ukuran `catalog_reviews_umkm.csv` hanya sekitar `4.545` baris (`< 5 MB`), berkas dataset aktif UMKM cukup ringan untuk repositori lokal, sedangkan berkas `*_archive.csv` dan berkas gabungan awal (`> 100 MB`) wajib diamankan di `../../.gitignore` pada `Task 4.2`.
- Pada `Task 2.2`, jumlah sampel `Low Trust` di `test.csv` adalah `34` baris, sehingga pengambilan sampel uji fidelitas `PartitionSHAP` (`grp.head(40)` per kelas di `../../scripts/train_and_evaluate.py`) secara otomatis dan aman menghasilkan `40 + 40 + 34 = 114` sampel uji terstratifikasi.
