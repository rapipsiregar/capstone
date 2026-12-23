# 2026-12-22 21:18 - Pembaruan Rencana Isolasi Direktori `data/used/` dan `data/archive/`

## Permintaan
Memperbarui rencana implementasi di `../NEXT_AND_ENHANCEMENT.md` agar pemisahan dataset 5 brand UMKM fokus vs dataset sisanya tidak diletakkan bercampur di dalam folder yang sama, melainkan dipisahkan secara fisik ke direktori `../../data/used/` (data aktif 5 brand UMKM) dan `../../data/archive/` (arsip 240 brand lainnya beserta gabungan awal) untuk mencegah salah baca path, bentrok berkas, dan bug runtime.

## Langkah
1. Mengaudit seluruh referensi path data di `../../backend/`, `../../scripts/`, `../../tests/`, `../../.env.example`, `../../.gitignore`, serta memeriksa daftar nama kunci di berkas lokal `../../.env` (tanpa membaca nilai rahasia).
2. Menemukan bahwa berkas lokal `../../.env` mendefinisikan `RAW_DATA_PATH`, `PROCESSED_DATA_PATH`, dan `SPLITS_DIR` secara eksplisit. Temuan ini dicatat ke dalam **Task 1.2** agar ketiganya wajib ikut diarahkan ke `data/used/...` (tanpa menyentuh `FD_CLIENT_KEY`), serta dicatat di **Task 3.3** agar proses `uvicorn` di-restart saat membaca path baru.
3. Menetapkan nama folder arsip sebagai `data/archive/` (tanpa spasi, sejajar dengan `data/used/`) guna menghindari bug pemotongan argumen berspasi di terminal/CLI, serta menjadwalkan penghapusan folder lama `data/{raw,processed,splits}` pada **Task 1.1** setelah seluruh isinya dipindahkan ke `data/archive/`.
4. Memperbarui `../NEXT_AND_ENHANCEMENT.md` (tetap 5 seksi x 3 task = 15 task checkpoint).

## Hasil
- `../NEXT_AND_ENHANCEMENT.md` telah diperbarui dengan tata letak pohon direktori `data/used/` dan `data/archive/` serta perlindungan terhadap override path dari `.env` lokal.
- Belum ada perubahan pada kode atau pemindahan berkas CSV sebelum user memicu eksekusi (`n` / `next` / `n3`).

## Kondisi Codebase Saat Ini
- Berkas masih berada di lokasi pra-migrasi (`data/raw/`, `data/processed/`, `data/splits/`).
- Eksekusi siap dimulai dari **Task 1.1**.

## Pertimbangan Sesi Berikutnya
- Saat **Task 1.1** dan **Task 1.2** dijalankan sementara daemon `uvicorn` masih aktif di latar belakang, daemon perlu dimuat ulang atau di-restart agar variabel environment di memori proses `uvicorn` membaca path `data/used/` yang baru.
