# 2026-12-20 19:30 — Sinkronisasi 5 dokumen proyek (ad-hoc)

## Permintaan
Merapikan dan menyinkronkan `../../AGENTS.md`, `../../README.md`, `../feature-list.md`, `../DESIGN.md`, dan `../NEXT_AND_ENHANCEMENT.md` dengan kode setelah restrukturisasi (`./2026-12-20-1840-restrukturisasi-folder.md`). Tidak di-commit.

## Langkah
1. Mencocokkan isi tiap dokumen dengan kode: `index.html`, `style.css`, `app.js`, `routes.py`, `config.py`, `evaluation_metrics.json`, dan skrip.
2. Menemukan klaim palsu dari iterasi sebelumnya: "path bisa di-override via `.env`", padahal backend tidak membaca `.env`. TDD: test `test_config_loads_dotenv_without_overriding_shell_env` → Red (`1 failed`) → `load_env_file()` dipindah dari `harvest_reviews.py` ke `../../backend/config.py` dan dipakai keduanya → Green.
3. Menghapus 6 variabel `.env.example`/`.env` yang tidak dibaca kode (`APP_ENV`, `APP_DEBUG`, `APP_NAME`, `API_HOST`, `API_PORT`, `CORS_ORIGINS`).
4. `DESIGN.md` ditulis ulang sesuai UI nyata: layar Direktori Brand/Produk Brand/Guidebook dan endpoint `/catalog/*` sudah tidak ada; token warna, sorotan XAI, layout, dan breakpoint diambil dari `style.css`; rasio kontras dihitung ulang. Selisih terhadap aturan dicatat sebagai F1–F4 (indigo badge BPOM, 16 ukuran huruf, border input 2,66:1, hex di luar token).
5. `NEXT_AND_ENHANCEMENT.md`: baseline diperbarui (29 test, struktur 3 tahap, cakupan SHAP `120` sampel sesuai AGENTS §16), ditambah seksi 3 (Task 3.1–3.3) untuk F1–F4.
6. `feature-list.md` ditulis ulang: ditambah `trust_annotator`, `train_and_evaluate`, `GET /health`, rute layar, dan pengujian.
7. `README.md`: ditambah instalasi, pipeline data → model, dan tabel dokumen.
8. `AGENTS.md`: verifikasi browser dibuat netral alat (§8, §14, §15), rujukan sejarah Task 9.2/10.1 dan "Mode AFTER F*/K*" diganti aturan temuan F* di `DESIGN.md` §9, lokasi `lint.mjs`/`inspect.mjs` disebut.

## Hasil
- `pytest`: 29 passed.
- Pengecekan otomatis 89 rujukan path di 5 dokumen: 1 tidak ada, yaitu contoh format nama log di AGENTS §2b (disengaja).

## Catatan berikutnya
- Langkah 2 pipeline (`build_curated_splits`) belum punya skrip CLI; README memakai `python -c`.
- `backend/main.py` memakai CORS `allow_origins=["*"]`; dulu ada `CORS_ORIGINS` di `.env` tapi tidak pernah dibaca.
- File data > 100 MB masih belum diputuskan (LFS / ignore) sebelum commit.
