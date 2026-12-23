---
name: agy-fast
description: >-
  Workflow accelerator for Google Antigravity using the agy-fast MCP server tools
  (batch_search, quick_outline, read_slices, apply_edits, run_checks) to reduce latency,
  LLM turns, and token usage during multi-file inspection, editing, and test execution.
---

# Skill: agy-fast MCP Accelerator Workflow

Gunakan skill ini saat menjelajahi banyak berkas kode, membaca simbol fungsi/kelas, mengedit beberapa berkas sekaligus, atau menjalankan pemeriksaan pengujian secara paralel melalui plugin `agy-fast` (`C:\Users\rafif\.gemini\config\plugins\agy-fast`).

## 5 Alat MCP Utama `agy-fast`

1. **`batch_search`** — Menjalankan beberapa pencarian pola teks/regex lintas direktori dalam satu panggilan tunggal (menggantikan banyak panggilan pencarian berulang).
2. **`quick_outline`** — Mengekstrak daftar simbol (kelas, fungsi, metode, nomor baris) dari beberapa berkas kode sekaligus sebelum membaca isi berkas penuh.
3. **`read_slices`** — Membaca beberapa rentang baris spesifik dari berbagai berkas dalam satu *turn*.
4. **`apply_edits`** — Menerapkan perubahan atomik multi-hunk lintas beberapa berkas sekaligus secara aman.
5. **`run_checks`** — Menjalankan suite pemeriksaan (misalnya `pytest`, *linter*, atau verifikasi skrip) secara bersamaan dengan ringkasan keluaran yang padat (`<= 8.8 KB`).

## Pemeliharaan Plugin
- Cek status kesehatan plugin: `npx.cmd -y agy-fast doctor` (atau `node ~/.gemini/config/plugins/agy-fast/scripts/install.mjs status`)
- Perbarui manual: `npx.cmd -y agy-fast update`
