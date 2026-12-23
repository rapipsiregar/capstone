# DESIGN.md: Sensereine "Balanced Stone & Sage" (Alur 3 Tingkat UMKM & Tiga Dimensi Kepercayaan)

Acuan visual dan arsitektur informasi Sensereine yang diperbarui pada 2026-12-23 untuk menyertakan visualisasi **Pemetaan Tujuh Aspek Komunikasi ke Tiga Dimensi Kepercayaan Publik** (Tabel 3.1 `../z. Dokumen Capstone Design/FTE-CD-3_Kelompok 1_Pengembangan Aplikasi NLP & XAI Kosmetik Halal.pdf`) pada Halaman Detail Produk dengan tetap mempertahankan 1 model *Single-Task* IndoBERT dan bahasa pelaku UMKM bebas istilah teknis mesin.
Urutan prioritas aturan: `../AGENTS.md` > dokumen ini > anti-slop > taste-skill. Setiap keputusan visual memiliki alasan tertulis (anti-slop R-31).

## 1. Jenis Layar & Alur 3 Tingkat (Fokus Pelaku UMKM)

- **Jenis layar:** *app screen* (`../.agents/skills/taste-skill/references/app-screens.md`), satu halaman `../frontend/index.html` dengan routing hash tanpa *build tool* dan tanpa pustaka grafik canvas eksternal.
- **Prinsip bahasa UMKM:** dilarang menampilkan istilah teknis NLP/ML di antarmuka pengguna (seperti `PartitionSHAP`, `SHAP`, `IndoBERT`, `Focal Loss`, `Confusion Matrix`, `Macro F1`, `Multi-Task`, `Sigmoid`, `token`, atau `atribusi`). Penjelasan di balik layar tetap dihitung dari 1 model *Single-Task* IndoBERT, `PartitionSHAP`, dan ekstraktor klausa kontekstual, namun disajikan sebagai *alasan kepercayaan pembeli*, *kepercayaan tinggi*, *ragu atau keluhan*, serta *aspek komunikasi*.
- **Tanpa kesimpulan gabungan seluruh katalog:** halaman utama tidak menggabungkan skor atau grafik lintas seluruh brand; penilaian tingkat kepercayaan dan grafik tiga dimensi hanya disajikan per produk berdasarkan ulasan konsumen produk tersebut.

| Tingkat | Rute | Isi & Tujuan Utama |
| --- | --- | --- |
| 1. Homepage (Brand UMKM Kosmetik Halal) | `/` | Direktori umum ke-5 brand fokus di dataset aktif `../data/used/` (`Roro Mendut`, `Envygreen`, `Raiku Beauty`, `Bio Beauty Lab`, `Kleveru Organics`; total `188` produk, `38` kategori, `19.485` ulasan) lengkap dengan logo & *wordmark* resmi ke-5 brand (`../frontend/images/brands/`), pencari `Nama Brand`, filter `Semua Kategori`, dan penghitung dinamis `Menampilkan X dari Y UMKM Kosmetik Halal`. |
| 2. Halaman Brand | `/{brand}/produk` | Daftar produk milik brand terpilih lengkap dengan *thumbnail* foto *packshot* kemasan resmi utuh (`object-fit: contain`, `../frontend/images/products/`, atau status jujur `"Foto belum tersedia"` bila belum ada aset), pencari `Nama Produk`, filter `Semua Kategori`, tanpa rating bintang, bar `High/Moderate/Low Trust`, tingkat kepercayaan dominan, jumlah bahasan Halal/BPOM, penjelasan alasan kepercayaan, serta cuplikan ulasan pembeli dengan nama pengulas disamarkan (`3 huruf awal + *`) dan jenis kulit tanpa rentang usia. |
| 3. Halaman Produk | `/{brand}/produk/{produk}-review` | **Atas (satu panel, tanpa rata-rata rating):** (1) foto *packshot* kemasan resmi utuh (`240x300` di 1440, `200x250` di 768, `160x200` di 390, tidak pernah melebihi ukuran file) di samping nama produk dan Konklusi Tingkat Kepercayaan Pembeli (`High`, `Moderate`, `Low Trust`) beserta kekuatan utama dan catatan perbaikan UMKM; (2) panel Konklusi Bahasan Halal & BPOM di bawahnya. **Tengah (1 panel penuh):** (3) `Grafik Tiga Dimensi Kepercayaan` beserta sub-ringkasan ke-7 aspek komunikasi penyusunnya sesuai Tabel 3.1 CD-3. **Bawah:** Filter ringkas (`Semua`, `High Trust`, `Moderate Trust`, `Low Trust`, serta kotak centang `Hanya ulasan Halal / BPOM`) dan daftar ulasan konsumen tanpa rating bintang, dengan nama pengulas disamarkan (`3 huruf awal + *`), jenis kulit tanpa angka usia, lencana kepercayaan, tag aspek komunikasi, sorotan kalimat Halal, sorotan frasa XAI bernegasi/berpolaritas konsisten, dan ringkasan kata kunci/frasa XAI yang nyambung dengan teks ulasan. |
| Halaman tidak ditemukan | alamat lain | Judul, satu kalimat penjelasan, dan tombol "Lihat Daftar Brand". *Alasan:* pengunjung dari tautan salah ketik tetap punya jalan ke katalog. |

## 2. Palet Seimbang (Seluruhnya via Token `:root`)

Warna dirancang netral-hangat dan diredam (maksimal 3 warna semantik data + 1 aksen navigasi sesuai anti-slop R-29) agar porsi warna kromatik terfokus murni pada data kepercayaan, grafik dimensi, dan sorotan bukti teks ulasan.

| Token | Hex | Peran | Alasan & Kontras |
| --- | --- | --- | --- |
| `--bg` | `#F6F6F3` | Latar halaman | Batu hangat netral; tidak menyilaukan saat membaca ratusan ulasan panjang. |
| `--surface` | `#FFFFFF` | Panel konklusi, panel grafik 3 dimensi, kartu brand, daftar ulasan | Memisahkan area kerja analitik secara bersih tanpa bayangan (`box-shadow: none`). |
| `--subtle` | `#EFEFEA` | Hover baris, latar track batang, pemisah lembut | Satu langkah tonal tenang dari putih untuk memandu mata tanpa garis berat. |
| `--border` / `--rule` | `#E1E2DC` / `#EBECE6` | Garis tepi panel 1px, sumbu dasar grafik, & pemisah baris | Garis tipis tenang (~1,25:1) sesuai kelonggaran layar kerja analitik (*app screen*). |
| `--control-border` | `#8E928C` | Garis tepi input, select, checkbox, tombol sekunder | Kontras 3,16:1 terhadap putih (lulus WCAG 1.4.11 `>= 3:1`). |
| `--ink` / `--muted` | `#232624` / `#5A605C` | Teks utama & teks keterangan sekunder | Kontras 14,2:1 dan 6,2:1 di atas `--bg` (lulus WCAG AA `>= 4,5:1`). |
| `--primary` / `--primary-hover` | `#22304A` / `#172238` | Nama di header, tombol utama, tautan, penanda fokus, garis kartu saat disorot, kotak centang | Biru tua identitas Sensereine; kontras teks putih 13,2:1. Dipilih karena jauh dari hijau, oker, dan merah yang berarti tingkat kepercayaan, jadi warna brand tidak terbaca sebagai hasil analisis. |
| `--high` / `--high-bar` / `--high-tint` | `#2B6A4E` / `#3A7D5E` / `#EAF3EE` | `High Trust` & batang `Kepercayaan tinggi` | Hijau daun diredam; `--high-bar` kontras `>= 3:1` terhadap putih, teks `--high` di `--high-tint` `> 5,5:1`. |
| `--mod` / `--mod-bar` / `--mod-tint` | `#825B14` / `#AD7E24` / `#F8F2E4` | `Moderate Trust` (lencana & segmen bar produk) | Oker hangat; `--mod-bar` kontras `>= 3,3:1` terhadap putih. |
| `--low` / `--low-bar` / `--low-tint` | `#993B3B` / `#B24C4C` / `#F9ECEC` | `Low Trust`, batang `Ragu atau keluhan`, & tag `Meragukan Halal` | Merah bata diredam; `--low-bar` di atas `#FFFFFF` berkontras `5,21:1` (lulus WCAG AA), sedangkan teks `--low` di atas `#F9ECEC` lulus `5,99:1`. |
| `--tag-bg` / `--tag-ink` / `--tag-border` | `#F2F3EF` / `#353A37` / `#D5D8D0` | Tag aspek komunikasi pada kartu ulasan | Netral tenang agar kartu ulasan yang memuat beberapa aspek tidak berubah menjadi warna-warni pelangi yang menyaingi lencana kepercayaan utama. |

## 3. Sorotan Teks Ulasan & Tag 7 Aspek Komunikasi

| Elemen / Kelas | Gaya Visual | Makna bagi Pelaku UMKM & Alasan Desain |
| --- | --- | --- |
| `mark.halal-sentence-highlight` | Teks `#132A1F` di `#EBF5EE`, garis bawah `2px solid var(--high)` | Kalimat utuh yang mengapresiasi kehalalan produk; garis bawah membedakan level kalimat dari sorotan kata penentu. |
| `mark.halal-sentence-highlight.is-doubt` | Teks `#4A1515` di `#FCEEEE`, garis bawah `2px solid var(--low)` | Kalimat utuh yang mempertanyakan kehalalan; garis bawah merah memberi pembeda bentuk selain warna. |
| `span.xai-high` | Teks `#132A1F` di `#D6ECE0`, radius `4px` | Kata/frasa penentu kepercayaan positif hasil atribusi XAI. |
| `span.xai-low` | Teks `#4A1515` di `#F6DAD8`, radius `4px` | Kata/frasa penentu keluhan atau keraguan hasil atribusi XAI. |
| `.tag` aspek komunikasi (`Kualitas`, `Keamanan`, `BPOM`, `Kehalalan`, `Sertifikasi Halal`, `Klaim Produk`, `Transparansi Informasi`) | Latar `--tag-bg`, teks `--tag-ink`, tepi `1px solid var(--tag-border)`, radius `4px` | Menunjukkan topik aspek Tabel 3.1 yang dibahas pembeli pada ulasan tersebut tanpa menambah beban warna baru. Khusus keraguan kehalalan menampilkan `Meragukan Halal` dengan `.tag-lo` agar risiko kritis langsung terlihat. |

## 4. Panel `Grafik Tiga Dimensi Kepercayaan` & Sub-Ringkasan 7 Aspek

Panel ini mengimplementasikan tata letak **Zona 3** pada `./wireframe/kerangka_page_3_halaman_produk.png` dan pemetaan resmi Tabel 3.1 CD-3:

1. **Posisi & Tata Letak Panel:**
   - Ditempatkan sebagai satu panel penuh (`100%` lebar kontainer di bawah `.conclusion-grid` dan di atas `.review-toolbar`), memakai latar `--surface`, tepi `1px solid var(--border)`, dan radius `8px`.
   - *Alasan:* tiga grup dimensi beserta rincian 7 aspek membutuhkan ruang horizontal penuh agar label aspek tidak terpotong dan kedua panel konklusi di atas tetap ringkas.
2. **Header, Lebar Batang Ramping, Tanpa Latar Abu-Abu, & Legenda Dua Batang:**
   - Kiri: judul `Grafik Tiga Dimensi Kepercayaan` disertai sub-keterangan bahwa aspek dikenali sistem dan arahnya dibaca dari kalimat pembeli. Ulasan yang membahas dimensi tanpa arah ditulis sebagai "n tanpa arah jelas", supaya jumlah kedua batang yang tidak genap 100% bisa dipahami.
   - Area plot batang berdiri langsung di atas permukaan putih (`--surface`, tanpa kotak latar abu-abu `--subtle`) di atas satu garis sumbu dasar tipis `1px solid var(--border)` dengan lebar batang ramping (`38px`) dan label angka `n ulasan` serta `%` tepat di atas puncak tiap batang.
   - Kanan: legenda dua indikator berdampingan:
     - **Batang Kiri (`Kepercayaan tinggi`):** batang/kotak hijau solid `--high-bar` (`#3A7D5E`, kontras `4,91:1` di atas putih).
     - **Batang Kanan (`Ragu atau keluhan`):** batang/kotak merah solid `--low-bar` (`#B24C4C`, kontras `5,21:1` di atas putih, tanpa garis putus-putus).
   - *Alasan:* menghilangkan kotak latar abu-abu mencegah tumpukan tiga lapis warna netral (`--bg` halaman -> `--surface` kartu putih -> kotak abu-abu grafik), batang ramping `38px` menjaga proporsi grafik batang klasik yang ringan dibaca, dan pasangan hijau solid `--high-bar` vs merah solid `--low-bar` selaras dengan segmen bar tingkat kepercayaan di Tingkat 2 sambil tetap terbaca tanpa bergantung pada warna semata karena setiap batang memiliki label teks eksplisit di bawah sumbu dan angka langsung di atas batang (WCAG 1.4.1 & 1.4.11).
3. **Skala Tinggi Batang & Kejujuran Data (`../AGENTS.md` §12):**
   - Tinggi visual pasangan batang di dalam tiap grup dimensi menggunakan **persentase proporsi (`0%` s.d. `100%`) terhadap total ulasan produk yang membahas dimensi tersebut**, sementara **jumlah ulasan asli (`n ulasan` dan `%`)** dicetak langsung di atas tiap batang (`tabular-nums`).
   - Jika suatu dimensi memiliki `0` ulasan pada produk tertentu, kedua batang ditampilkan setinggi `0` dengan status jujur `"Belum dibahas (0 ulasan)"` tanpa batang dummy.
   - *Alasan:* di ulasan kosmetik Female Daily, bahasan *Kualitas dan keamanan produk* dapat mencakup `> 80%` ulasan sedangkan *Integritas klaim kehalalan* berkisar `1% - 3%`; normalisasi proporsi per dimensi menjaga keterbacaan visual ketiga grup seperti wireframe tanpa menyembunyikan jumlah ulasan riil (`n`).
4. **Sub-Ringkasan 7 Aspek Penyusun di Bawah Sumbu Dimensi:**
   - Tepat di bawah masing-masing grup batang dimensi, disajikan daftar angka ke-7 aspek sesuai urutan Tabel 3.1 CD-3:
     - **Kualitas dan keamanan produk:** `Kualitas`, `Keamanan`, `BPOM`
     - **Integritas klaim kehalalan:** `Kehalalan`, `Sertifikasi Halal`, `Klaim Produk`
     - **Transparansi dan responsivitas:** `Transparansi Informasi`
   - Setiap baris aspek menampilkan nama aspek satu baris (`--fs-2`, `white-space: nowrap`) dan angka `n positif · n ragu/keluhan` di kanan (`--fs-1`, `tabular-nums`, `white-space: nowrap`), disejajarkan rata atas (`grid-template-rows: subgrid` dan `align-self: start`) sehingga baris pertama ketiga dimensi (`Kualitas`, `Kehalalan`, dan `Transparansi Informasi`) selalu berada pada satu garis horizontal yang sama.
   - *Alasan:* memungkinkan pelaku UMKM langsung mengetahui aspek spesifik mana yang memicu batang `Ragu atau keluhan` tanpa harus membuka tooltip tersembunyi yang tidak ramah layar sentuh.
5. **Render HTML/CSS Semantik Murni (Tanpa Canvas Eksternal):**
   - Grafik dibangun memakai elemen HTML/CSS semantik dan atribut aksesibilitas, bukan `<canvas>` `Chart.js`.
   - *Alasan:* menjamin keselarasan piksel 3 kolom antara grup batang dan tabel sub-ringkasan 7 aspek di bawahnya, ketajaman huruf `Inter` di semua kepadatan layar, ketiadaan beban jaringan CDN tambahan, serta kemudahan *reflow* vertikal di layar ponsel.

6. **Panel Sentimen & Aspek yang Paling Dibahas (`../frontend/product_sentiment.js`):** berdampingan dengan panel Halal/BPOM di 1440 dan menumpuk di 768 ke bawah, dengan tinggi yang sama agar tepi baris rata. Warna mengikuti tingkat kepercayaan (hijau, oker, merah) dan selalu disertai nama kelas. *Alasan:* keduanya sama-sama ringkasan isi ulasan, jadi bisa dibandingkan dalam satu pandangan. Keyakinan sistem ditulis sebagai teks kecil di kartu ulasan, bukan lencana, supaya tidak terbaca sebagai tingkat kepercayaan publik.

7. **Pilihan Periode Ulasan (`../frontend/period_filter.js`):** ditempatkan di atas panel produk, bukan di samping saringan ulasan. *Alasan:* periode mengubah ringkasan, grafik, dan daftar sekaligus, sedangkan saringan di bawah hanya mengubah daftar. Pilihan hanya memuat tahun yang punya ulasan pada produk itu, sehingga pengguna tidak sampai ke halaman kosong. Status kosong dengan tombol kembali tetap ada sebagai pengaman.

## 5. Tipografi & Skala Ukuran Ketat

- **Nama di header:** `Gilda Display` 24px, hanya untuk tulisan "Sensereine". *Alasan:* huruf ini bagian dari logo yang disetujui; memakainya di tempat lain akan mengurangi keterbacaan data.
- **Tipografi tunggal layar kerja:** `Inter` (Google Fonts) dengan fallback `system-ui, sans-serif`; seluruh angka statistik, persentase, dan rincian aspek wajib memakai `font-variant-numeric: tabular-nums`. *Alasan:* keterbacaan tinggi pada tabel angka padat dan keseragaman lebar digit saat membandingkan positif vs keluhan.
- **Skala ketat 5 ukuran:** `--fs-1: 0.75rem` (12px, sub-label/tag), `--fs-2: 0.875rem` (14px, seluruh kontrol input/select/checkbox/tombol agar seimbang secara visual, serta rincian aspek), `--fs-3: 1rem` (16px, isi ulasan & judul kartu), `--fs-4: 1.25rem` (20px, judul panel/angka metrik sekunder), `--fs-5: 1.5rem` (24px, judul halaman & persentase utama). Placeholder input memakai `--muted` dengan `opacity: 1` (rasio kontras `6,44:1` di atas putih, lulus WCAG AA).

## 6. Radius, Garis Tepi, & Ikon

- **Radius maksimal 3 tingkat:** `8px` panel/dialog, `6px` input/select/tombol, `4px` tag aspek/ujung atas batang grafik/sorotan teks (dilarang menggunakan kapsul `999px` berlebihan, anti-slop R-11).
- **Logo (`../frontend/logo.svg` di header, `../frontend/favicon.svg` di tab browser):** mata terpejam di bawah lima kelopak pada kotak `#22304A`, dengan krem `#EFE4CC` dan emas `#D9B779` hanya di dalam logo. *Alasan:* Sensereine berasal dari *sens* (indra) dan *sereine* (tenang); lima kelopak mewakili lima indra. Versi tab browser tidak memakai bulu mata agar tetap terbaca di 16 piksel. Tanpa ikon dekoratif generik (anti-slop R-04).
- **Logo brand di beranda:** area `132px` selebar kartu di atas nama, logo di tengah dengan `object-fit: contain` dan tidak pernah melebihi ukuran file. *Alasan:* pelaku usaha mengenali brand dari logonya lebih cepat daripada dari teks, dan tinggi area yang tetap menjaga nama serta angka antar-kartu sejajar. Brand tanpa berkas logo menampilkan teks jujur "Logo belum tersedia".
- **Panah dropdown:** panah garis abu-abu `--muted` berjarak `12px` dari tepi kanan. *Alasan:* sama dengan jarak teks dari tepi kiri, sehingga isi kotak seimbang.
- **Foto daftar produk:** bingkai potret 4:5 `120x150` (1440 dan 768) dan `96x120` (390), `object-fit: contain`. *Alasan:* `133` dari `189` foto berbentuk potret, dan pelaku usaha mengenali produknya dari kemasan. Bingkai "Foto belum tersedia" berukuran sama agar baris tetap sejajar.

## 7. Dial Karakter & Gerak (Anti-Slop Part 3)

- **Dial layar analitik:** `ENERGY 1 / RHYTHM 2 / MOTION 1`.
- *Alasan:* Sensereine adalah instrumen pembacaan bukti ulasan bagi pelaku usaha; variasi komposisi (`RHYTHM 2`) hadir secara fungsional lewat pergantian panel foto dan konklusi, panel penuh grafik 3 dimensi + sub-ringkasan 7 aspek, serta daftar kartu ulasan vertikal, tanpa animasi dekoratif yang mengganggu konsentrasi.

## 8. Responsivitas & Kelengkapan Status UI

- **Tiga lebar wajib bebas *horizontal overflow*:**
  - `1440px` (Desktop, kontainer maks `1180px`): panel atas 2 kolom (foto dan konklusi); `Grafik Tiga Dimensi Kepercayaan` menampilkan 3 kolom dimensi sejajar.
  - `768px` (Tablet): panel grafik tetap rapi tanpa tabrakan label batang maupun rincian aspek.
  - `390px` (Mobile): ketiga kolom dimensi pada grafik otomatis tersusun menumpuk vertikal 1 kolom (tiap grup batang diikuti langsung oleh sub-ringkasan aspeknya) dengan target sentuh kontrol `>= 44px` (anti-slop R-03).
- **Tiga status data wajib (anti-slop R-27):** setiap area data (termasuk panel grafik dimensi) memiliki status *loading*, *empty* jujur (`0 ulasan`), dan *error* dengan tombol coba lagi yang berfungsi nyata.

## 9. Riwayat Temuan Selisih Desain (`F*`)

Selisih desain yang tercatat sebelumnya telah diselesaikan dan diverifikasi pada browser nyata (`1440px`, `768px`, `390px`) serta `lint.mjs --app` / `inspect.mjs --app`:

- **F1 [SELESAI 2026-12-23] (Halaman Produk `#/product` - Grafik Tiga Dimensi & Sub-Ringkasan 7 Aspek):** Panel penuh `#productDimensionsPanel` (`../frontend/dimension_chart.js` dan `../frontend/style.css`) kini dirender secara dinamis tepat di antara `#productConclusions` dan `.review-toolbar`, menampilkan pasangan batang ramping (`38px`) langsung di atas latar putih bersih tanpa kotak abu-abu (`Kepercayaan tinggi` hijau solid `--high-bar` vs `Ragu atau keluhan` merah solid `--low-bar`), tinggi proporsi `%` dalam dimensi disertai angka asli `n ulasan` tepat di atas batang, status jujur `"Belum dibahas (0 ulasan)"` saat dimensi kosong, serta tabel sub-ringkasan ke-7 aspek penyusun sesuai urutan Tabel 3.1 CD-3 (`Task 1.1` s.d. `Task 4.2` di `./NEXT_AND_ENHANCEMENT.md`).
- **F2 [SELESAI 2026-12-23] (Kartu Ulasan - Tag 7 Aspek Komunikasi Tabel 3.1):** Kartu ulasan pada `../frontend/detail_xai.js` dan cuplikan ulasan brand pada `../frontend/app.js` kini merender `aspect_tags` terdeduplikasi hasil penyelarasan 7 aspek Tabel 3.1 (`Kualitas`, `Keamanan`, `BPOM`, `Kehalalan`, `Sertifikasi Halal`, `Klaim Produk`, `Transparansi Informasi`) dengan detektor kalimat Halal/BPOM, memakai `.tag` netral dan `.tag-lo` khusus `Meragukan Halal` (`Task 2.2`, `Task 3.2`, `Task 3.3`, dan `Task 4.3` di `./NEXT_AND_ENHANCEMENT.md`).
- **F3 [SELESAI 2026-12-23] (Semua halaman - Foto brand dan produk terlalu kecil):** hasil ukur di browser pada 1440, 768, dan 390: logo brand (`.brand-logo`) dan foto daftar produk (`.prod-row-thumb`) tampil `56x56px`, foto halaman produk (`.product-thumb`) `64x64px`. Kemasan sulit dikenali, padahal hanya `1` dari `189` foto yang sisi terpanjangnya di bawah `280px`. Diselesaikan lewat Task 6.1 sampai 6.3 di `./NEXT_AND_ENHANCEMENT.md`, dijaga oleh `../tests/test_ui_media.py` dan `../tests/test_ui_product.py`.
  - *Alasan panel atas digabung:* foto, nama, dan persentase kepercayaan menjawab pertanyaan utama layar ini ("seberapa dipercaya produk ini?") dalam satu pandangan, tanpa mendorong angka ke bawah lipatan layar.
- **F4 [SELESAI 2026-12-23] (Halaman Brand - Kalimat alasan kepercayaan):** ketikan acak pembeli tanpa arti muncul sebagai kata alasan pada `Sea Buckthorn Cleansing Gel`, kata "Mayoritas" dipakai untuk porsi `40,9%`, dan desimal ditulis dengan titik (`82.2%`) di sebagian tempat tetapi koma di tempat lain. Selesai di Task 4.1: kata alasan harus lazim di katalog dan bukan nama produknya, "Mayoritas" hanya di atas `50%`, dan seluruh persentase memakai koma.
- **F5 [TERBUKA 2026-12-23] (Halaman Produk - Kehalalan di grafik vs panel Halal):** model aspek hanya menandai `Kehalalan` pada `4` dan `Sertifikasi Halal` pada `13` dari `19.485` ulasan, sedangkan panel Halal menemukan `38` ulasan yang membahas kehalalan lewat deteksi kalimat. Pada produk yang memuat ulasan tersebut, angka grafik bisa lebih kecil daripada angka panel. Penyebabnya contoh `Kehalalan` di data validasi hanya `1`, jadi ambangnya tidak stabil. Perbaikan yang wajar: menambah contoh berlabel, bukan menyetel ambang dari data uji.
