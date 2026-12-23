# 2026-12-22 22:18 - Penyesuaian Path Folder Arsip Menjadi `data/archive/`

## Permintaan
Menyesuaikan seluruh referensi path folder arsip pada `../NEXT_AND_ENHANCEMENT.md` dari `data/archive data/` menjadi `data/archive/` mengikuti perubahan nama folder fisik yang dilakukan user di disk.

## Langkah
1. Memverifikasi isi direktori `../../data/` di disk: terkonfirmasi folder sudah berubah menjadi `['archive', 'processed', 'raw', 'splits', 'used']`.
2. Mengganti seluruh referensi `data/archive data/` pada `../NEXT_AND_ENHANCEMENT.md` menjadi `data/archive/`.

## Hasil
- Seluruh path arsip di `../NEXT_AND_ENHANCEMENT.md` telah seragam menggunakan `data/archive/` (bebas spasi), tetap 15 task berstatus `[ ]`.

## Kondisi Codebase Saat Ini
- Folder `data/used/` dan `data/archive/` tersedia kosong di disk; file CSV lama masih berada di `data/{raw,processed,splits}` menunggu eksekusi `Task 1.1`.

## Pertimbangan Sesi Berikutnya
- Karena nama folder kini `data/archive/` tanpa spasi, aturan `../../.gitignore` pada `Task 4.2` cukup ditulis langsung sebagai `data/archive/` tanpa karakter *escape*.
