---
name: playwright
description: >-
  Browser automation, responsive visual verification (1440px, 768px, 390px), console error auditing,
  and end-to-end UI testing for the Sensereine Web Dashboard using Microsoft Playwright (Python .venv & @playwright/mcp).
---

# Skill: Microsoft Playwright UI & E2E Verification

Gunakan skill ini untuk memverifikasi antarmuka Web Dashboard Sensereine (`http://127.0.0.1:8000`) secara otomatis menggunakan Chromium asli tanpa bergantung pada pengaturan manual *Chrome Remote Debugging*.

## 1. Kanal Eksekusi yang Tersedia
- **MCP Server (`playwright-mcp`)**: Terdaftar di plugin Antigravity `C:\Users\rafif\.gemini\config\plugins\playwright` (`npx.cmd -y @playwright/mcp@latest`).
- **Python Playwright (`.venv`)**: Terpasang langsung di `C:\z_Siregar\4. CD\Kosmetik Halal\.venv` beserta binari browser **Chromium**.

## 2. Prosedur Verifikasi Responsif & Anti-Error UI (3 Lebar Layar)
Saat memverifikasi halaman Web Dashboard (`/` Katalog & Saran UMKM, `/{brand}/produk/{produk}-review` Detail Produk + Highlight Kalimat Halal + `PartitionSHAP`, `#/evaluation` Metrik Evaluasi, serta `<dialog>` Tambah Produk):
1. Pastikan server FastAPI aktif di `http://127.0.0.1:8000`.
2. Uji pada tiga ukuran *viewport* wajib:
   - Desktop: `1440 x 900`
   - Tablet: `768 x 1024`
   - Mobile: `390 x 844`
3. Tangkap `page.on("pageerror")` dan `page.on("console")` untuk memastikan **`0` error JavaScript / jaringan**, serta pastikan `document.documentElement.scrollWidth <= window.innerWidth` (bebas *horizontal overflow*).
4. Jangan mengirim data dummy/palsu secara permanen ke dataset produksi selama pengujian UI.

