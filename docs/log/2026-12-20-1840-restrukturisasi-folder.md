# 2026-12-20 18:40 — Restrukturisasi folder & sinkronisasi dokumen (ad-hoc)

## Permintaan
Merapikan isi project agar hanya berisi kelompok yang dibutuhkan capstone (data mentah, data diolah, data siap latih, skill, model + XAI/SHAP, backend, frontend, aturan agent), dan menyinkronkan dokumen dengan file yang benar-benar ada. Tidak di-commit atas permintaan user. Tidak terkait nomor task di `../NEXT_AND_ENHANCEMENT.md`.

Keputusan user: data 3 tahap + cache SHAP pindah ke `models/`; root hanya `README.md` + `AGENTS.md`; ke-12 skill dipertahankan.

## Langkah
1. Hapus cache yang bisa dibuat ulang: 5 folder `__pycache__`, `.pytest_cache/`, 2 file `.gfy-replace-bak-*.tmp` di `graphify-out/cache/`.
2. Audit ketidaksinkronan: path `data/dataset` ditulis ulang di 6 file; fungsi mati `process_and_save_cleaned_dataset` di `preprocessor.py` menunjuk `data/raw/shopee_reviews_raw.csv` & `data/cleaned/` yang sudah tidak ada; `.env` berisi `DATASET_DIR` yang tidak dibaca kode; `SKILLS.md` menyebut SQLite yang tidak dipakai; `feature-list.md` memakai `./backend/...` padahal file ada di `docs/`; folder `docs/log/` hilang.
3. TDD Red: test layout baru di `../tests/test_production_integrity.py` dan parameter `catalog_csv_path` di `../tests/test_halal_and_trust.py` → `3 failed, 25 passed`.
4. Green: `../backend/config.py` sebagai satu-satunya sumber path; pindahkan `catalog_reviews.csv` → `data/processed/`, `train/val/test.csv` → `data/splits/`, `shap_cache.json` → `models/`; modul `routes`, `indobert_model`, `trust_annotator`, `xai_explainer`, `harvest_reviews`, `train_and_evaluate` membaca dari config; fungsi mati dihapus → `28 passed`.
5. Sinkronisasi `.gitignore`, `.env.example`, `.env` (baris path saja).
6. Dokumen: `DESIGN.md` & `NEXT_AND_ENHANCEMENT.md` pindah ke `docs/`; isi `SKILLS.md` diringkas menjadi bagian "Peran Eksekusi" di `../AGENTS.md` lalu file dihapus; tree di `AGENTS.md`, `README.md`, dan skill `halal-cosmetics-capstone` diperbarui; path relatif di `docs/` diperbaiki ke `../`.
7. `graphify update .` dijalankan ulang.

## Hasil
- `pytest`: 28 passed.
- Server uji (port 8765) membaca data asli dari lokasi baru: `/api/v1/overview` → `total_reviews 402352`, `total_brands 504`, `total_products 2410`, SHAP driver terisi; `/api/v1/evaluation` → `accuracy 0.8983`.

## Kondisi sekarang
```text
data/raw → data/processed → data/splits → models/{indobert_trust, shap_cache.json, evaluation_metrics.json}
root: AGENTS.md, README.md, requirements.txt, pytest.ini, .env.example
docs/: DESIGN.md, NEXT_AND_ENHANCEMENT.md, feature-list.md, log/
```

## Catatan berikutnya
- `data/raw/cosmetics_reviews_raw.csv` (191 MB) dan `data/processed/catalog_reviews.csv` (346 MB) tidak di-ignore git, padahal keduanya melebihi batas 100 MB per file GitHub. Putuskan: Git LFS, `.gitignore`, atau penyimpanan eksternal sebelum commit.
- Seluruh restrukturisasi branch `exp/strict-authentic-labels` belum di-commit.
