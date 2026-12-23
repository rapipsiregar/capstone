# 2026-12-22 22:10 - Penggantian `Skin Game` dengan `Raiku Beauty` & Penyelarasan Folder `data/archive data/`

## Permintaan
Mengganti `Skin Game` dengan `Raiku Beauty` dalam 5 brand fokus UMKM (agar kelimanya 100% dari Kelompok 1 yang sudah terkonfirmasi nomor BPOM dan sertifikasi Halal resminya), sehingga data `Skin Game` ikut dipindahkan ke arsip dan data `Raiku Beauty` masuk ke dataset aktif `../../data/used/`.

## Langkah
1. Memeriksa kondisi fisik folder `../../data/` di disk: ditemukan bahwa user telah membuat folder kosong `../../data/used/` dan `../../data/archive data/`, sementara berkas CSV masih berada di `../../data/{raw,processed,splits}` menunggu eksekusi `Task 1.1`.
2. Menghitung ulang statistik eksak ke-5 brand fokus baru (`Roro Mendut`, `Envygreen`, `Raiku Beauty`, `Bio Beauty Lab`, `Kleveru Organics`):
   - **Total aktif (`data/used/`)**: **`5` brand**, **`56` produk** (`21` kategori), **`4.511` ulasan katalog** (`2.747` High Trust, `1.516` Moderate Trust, `248` Low Trust; **`12` ulasan Halal**, **`37` ulasan BPOM**, `3` isu keamanan).
   - **Total arsip (`data/archive data/`)**: **`240` brand** (termasuk `Skin Game`), **`336.482` ulasan** (`4.511 + 336.482 = 340.993` baris utuh).
   - **Split ML 70/10/20 (`data/used/splits/`)**: **`4.337` baris trainable** -> **`3.035` train / `434` val / `868` test** (`539` High, `302` Moderate, `27` Low di `test.csv`; `107` sampel uji terstratifikasi untuk uji fidelitas `PartitionSHAP`).
3. Memperbarui `../NEXT_AND_ENHANCEMENT.md` agar memakai `Raiku Beauty` (menggantikan `Skin Game`) serta memakai nama folder fisik `data/archive data/` sesuai folder yang sudah dibuat user di disk.

## Hasil
- `../NEXT_AND_ENHANCEMENT.md` telah diperbarui penuh ke daftar final 5 brand (`Roro Mendut`, `Envygreen`, `Raiku Beauty`, `Bio Beauty Lab`, `Kleveru Organics`) dan nama folder `data/used/` serta `data/archive data/`.
- Seluruh 15 task tetap berstatus `[ ]`, siap dimulai dari `Task 1.1`.

## Kondisi Codebase Saat Ini
- Folder `data/used/` dan `data/archive data/` masih kosong di disk; file CSV lama masih utuh di `data/{raw,processed,splits}` karena `Task 1.1` belum dieksekusi.

## Pertimbangan Sesi Berikutnya
- Pada `Task 4.2` (`.gitignore`), gunakan pola `data/archive\ data/` (escape spasi sesuai aturan sintaks `.gitignore` Git) agar folder berspasi `data/archive data/` benar-benar terabaikan oleh `git check-ignore`.
