# 2026-12-20 21:00 — Sinkronisasi ulang 5 dokumen: tambah yang kurang, hapus/koreksi yang salah (ad-hoc)

## Permintaan
Merapikan `../../AGENTS.md`, `../../README.md`, `../feature-list.md`, `../DESIGN.md`, `../NEXT_AND_ENHANCEMENT.md`: tambahkan hal yang ada di kode tetapi belum tertulis, dan hapus atau koreksi isi yang tidak dipakai, tidak relevan, atau salah sehingga bisa menyesatkan atau memicu bug. Lanjutan dari `./2026-12-20-1930-sinkronisasi-dokumen.md`. Tidak di-commit.

## Langkah
1. Mencocokkan klaim dokumen dengan data dan kode nyata: hitungan `catalog_reviews.csv` (402.352 ulasan, 504 brand, 2.410 nama produk, 2.467 pasangan brand–produk, 80 kategori), isi split (7.000/1.000/2.000 per kelas), `evaluation_metrics.json`, isi `shap_cache.json`, `routes.py`, `trust_annotator.py`, `xai_explainer.py`, `train_and_evaluate.py`, `index.html`, `style.css`, `app.js`, GPU (`nvidia-smi`: RTX 3050 6 GB Laptop).
2. Temuan yang dikoreksi:
   - KPI dan grafik katalog menghitung label rubrik `trust_annotator`, bukan prediksi IndoBERT, dan ini belum tertulis di mana pun. Akurasi 89,83% berarti kesesuaian dengan label rubrik.
   - Split aktif = subset seimbang 30.000 (10.000 per kelas), bukan 20% dari 402.352. Perintah README `build_curated_splits()` memakai default `max_per_class=18000`, sehingga tidak mereproduksi split aktif; diganti ke `max_per_class=10000`. Nilai 10000 disimpulkan dari isi split, bukan dari catatan run.
   - Cakupan cache SHAP belum disebut (AGENTS §16): `404 / 402.352` ulasan; driver katalog penuh dari `151 / 2.000` ulasan pertama.
   - AGENTS §2.2 menyebut "stopword removal" pada cleaning, padahal preprocessor tidak menghapus stopword; satu-satunya daftar `STOPWORDS` ada di filter driver SHAP.
   - README tidak memperingatkan bahwa dua CSV > 100 MB belum di-ignore dan akan ditolak GitHub saat push.
3. Tambahan: parameter `halal_only` di `/product-detail` & `/overview`, kode error 400/404, `/docs`, `INDOBERT_MODEL_NAME`, `favicon.svg`, pra-cache 250+150 menimpa cache lama, instalasi Chromium Playwright.
4. `DESIGN.md`: fokus memakai `var(--accent-strong)` sesuai kode; §6 sumber KPI; temuan baru F5 (KPI tidak menyebut sumber label).
5. `NEXT_AND_ENHANCEMENT.md`: baseline diperbarui; seksi 4 baru (Task 4.1 F5, 4.2 CSV besar, 4.3 skrip CLI langkah 2).

## Hasil
- `pytest`: `29 passed in 19.79s` (kode tidak diubah).
- Pengecekan rujukan path relatif di 5 dokumen: 2 tidak ada dan disengaja (`./.agents/skills/<nama>/SKILL.md` pola contoh; `../scripts/build_dataset.py` rencana Task 4.3).

## Catatan berikutnya
- AGENTS §2 langkah 3 menyuruh push ke `origin/master`, sedangkan pekerjaan berjalan di branch `exp/strict-authentic-labels`. Belum diubah; menunggu keputusan user.
- `train_and_evaluate.py` menimpa seluruh `shap_cache.json`, termasuk atribusi ulasan yang ditambahkan dari UI.
