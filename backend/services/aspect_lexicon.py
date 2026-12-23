"""
Tabel 3.1 CD-3 Dimension Mapping & Contextual Indonesian Aspect Regex Lexicon.
Separates declarative regex patterns from clause analysis so modules stay well below 256 LOC.
"""

import re
from typing import Any, Dict, Tuple

DIMENSION_SPECS: Tuple[Dict[str, Any], ...] = (
    {
        "key": "kualitas_keamanan",
        "name": "Kualitas dan keamanan produk",
        "aspects": ("Kualitas", "Keamanan", "BPOM"),
    },
    {
        "key": "integritas_halal",
        "name": "Integritas klaim kehalalan",
        "aspects": ("Kehalalan", "Sertifikasi Halal", "Klaim Produk"),
    },
    {
        "key": "transparansi_responsivitas",
        "name": "Transparansi dan responsivitas",
        "aspects": ("Transparansi Informasi",),
    },
)
ALL_COMMUNICATION_ASPECTS: Tuple[str, ...] = tuple(a for d in DIMENSION_SPECS for a in d["aspects"])
ALL_DIMENSIONS: Tuple[str, ...] = tuple(str(d["name"]) for d in DIMENSION_SPECS)
ASPECT_TO_DIMENSION: Dict[str, str] = {a: str(d["name"]) for d in DIMENSION_SPECS for a in d["aspects"]}

CONTRAST_CONJ_RE = re.compile(
    r"(?:,\s*)?\b(?:akan\s+tetapi|tetapi|tapi|namun|padahal|hanya\s+saja|minusnya|kekurangannya|"
    r"walaupun(?:\s+begitu|\s+demikian)?|walau(?:\s+begitu)?|meskipun(?:\s+begitu|\s+demikian)?|meski(?:\s+begitu)?|"
    r"sayangnya|cuma|cuman)(?:\s+(?:sayangnya|padahal|cuma|cuman))*\b",
    re.IGNORECASE,
)
PRE_CONTRAST_NEG_RE = re.compile(r"\b(?:tidak|tdk|tak|gak|ga|gk|ngga|nggak|enggak|bukan)\s*$", re.IGNORECASE)

# Frasa pengiriman/pengemasan bukan aspek Tabel 3.1; dipakai agar "packing aman" tidak terbaca sebagai Keamanan.
PACKING_DELIVERY_RE = re.compile(
    r"\b(?:packing(?:nya|an)?|pengemasan(?:nya)?|dipacking|kemas\s+paket|bubble\s*wrap|kardus\s+paket|"
    r"paket(?:nya)?|pengiriman(?:nya)?|ekspedisi|kurir(?:nya)?)\b[^,.;:!\n]{0,36}"
    r"\b(?:aman|rapi|tebal|cepat|selamat|utuh|bocor|pecah|penyok|rusak|lama|lambat)\b"
    r"|\b(?:sampai|tiba|datang)\b[^,.;:!\n]{0,24}\b(?:dengan\s+)?aman\b",
    re.IGNORECASE,
)
ACNE_EFFICACY_RE = re.compile(
    r"\b(?:mengempeskan|kempesin|ngempesin|meredakan|mengurangi|menghilangkan|ngilangin|memudarkan|mudarin|"
    r"menyembuhkan|sembuhin|mengobati|obatin|mengatasi|membasmi|menenangkan|calm)\b[^,.;:!\n]{0,28}"
    r"\b(?:jerawat|bruntusan|beruntusan|bekas\s+jerawat|kemerahan|iritasi|komedo|flek)\b"
    r"|\b(?:jerawat|bruntusan|beruntusan|bekas\s+jerawat|kemerahan)\b[^,.;:!\n]{0,24}"
    r"\b(?:kempes|mereda|reda|hilang|ilang|memudar|pudar|sembuh|membaik|berkurang|calm|kalem)\b"
    r"|\b(?:untuk|buat|bagi|tipe|jenis)\s+kulit\s+(?:berjerawat|acne\s*prone)\b",
    re.IGNORECASE,
)

HALAL_CERT_RE = re.compile(
    r"\b(?:sertifikat|sertifikasi|bersertifikat|bersertifikasi|logo|berlogo|label|berlabel|nomor|registrasi)\s+"
    r"(?:resmi\s+)?(?:(?:ber\s*)?bpom\s+(?:dan|&|serta)\s+)?(?:halal|mui|bpjph|lppom)\b"
    r"|\bhalal\s+(?:mui|bpjph|lppom|certified)\b",
    re.IGNORECASE,
)
KLAIM_PRODUK_RE = re.compile(
    r"\b(?:over\s*claim|klaim(?:nya)?|claim(?:nya)?)\b"
    r"|\b(?:sesuai|tidak\s+sesuai|gak\s+sesuai|ga\s+sesuai|nggak\s+sesuai)\s+(?:ekspektasi|ekspetasi|janji(?:nya)?)\b",
    re.IGNORECASE,
)
NEGATED_OVERCLAIM_RE = re.compile(
    r"\b(?:tidak|tdk|tak|gak|ga|gk|ngga|nggak|enggak|bukan|no|anti|tanpa)\s+(?:ada\s+|terkesan\s+|terlalu\s+)?over\s*claim\b",
    re.IGNORECASE,
)
KLAIM_CONCERN_RE = re.compile(
    r"\b(?:tidak|tdk|tak|gak|ga|gk|ngga|nggak|enggak|kurang|belum|blm)\s+"
    r"(?:(?:begitu|terlalu|ada|pernah|bikin)\s+)?(?:sesuai|ngefek|ngaruh|terbukti|kelihatan|terlihat)\b"
    r"[^,.;:!\n]{0,24}\b(?:klaim|claim|ekspektasi|ekspetasi|janji)"
    r"|\b(?:klaim|claim)(?:nya)?\b[^,.;:!\n]{0,28}\b(?:bohong|palsu|zonk|berlebihan|lebay|biasa\s+saja|biasa\s+aja|"
    r"belum\s+kelihatan|belum\s+terlihat|tidak\s+terbukti|gak\s+terbukti|ga\s+ngefek|nggak\s+ngaruh|kurang)\b",
    re.IGNORECASE,
)
TRANSPARANSI_INFO_RE = re.compile(
    r"\b(?:ingredients?|ingredient\s+list|daftar\s+(?:komposisi|kandungan)|list\s+(?:komposisi|kandungan)|komposisi(?:nya)?|"
    r"tanggal\s+(?:expired|kadaluarsa|kedaluwarsa)|masa\s+expired|exp\s*date|expired(?:nya)?|kadaluarsa|kedaluwarsa|"
    r"batch\s+number|\bpao\b|(?:keterangan|petunjuk|aturan|instruksi)\s+(?:cara\s+)?(?:pakai|pemakaian)|cara\s+pakai(?:nya)?|"
    r"(?:informasi|keterangan|deskripsi|tulisan)\s+(?:di\s+|pada\s+)?(?:kemasan|produk|label|kotak|box)|transparan(?:si)?)\b",
    re.IGNORECASE,
)
INFO_CONCERN_RE = re.compile(
    r"\b(?:tidak|tdk|tak|gak|ga|gk|ngga|nggak|belum|blm|kurang|tanpa)\s+"
    r"(?:ada\s+|tertera\s+|tertulis\s+|tercantum\s+)?(?:jelas|lengkap|tertera|tertulis|tercantum|terbaca|transparan|"
    r"ingredients?|komposisi|tanggal\s+expired|expired|kadaluarsa|keterangan)\b"
    r"|\b(?:expired|kadaluarsa|kedaluwarsa)(?:nya)?\s+(?:dekat|mepet|tinggal\s+sebentar|lewat)\b"
    r"|\b(?:tulisan|keterangan|informasi)(?:nya)?\s+(?:luntur|hilang|pudar|membingungkan|terlalu\s+kecil)\b",
    re.IGNORECASE,
)

KEAMANAN_ADVERSE_RE = re.compile(
    r"\b(?:breakout|bruntusan|beruntusan|iritasi|alergi|gatal|gatel|perih|cekit|nyelekit|terbakar|bengkak|ruam|"
    r"komedoan|muncul\s+komedo|menyumbat\s+pori|clog(?:ged)?\s+pores?|jerawatan|muncul\s+jerawat|jerawat\s+(?:makin|nambah)|"
    r"(?:malah|tumbuh|timbul|jadi|jd)\s+(?:(?:jadi|jd|muncul|timbul|tumbuh|banyak)\s+)?jerawat|"
    r"(?:kulit|wajah|muka|pipi|mata)\s+(?:panas|mengelupas|ngelupas|merah|kemerahan)|"
    r"bikin\s+(?:panas|mengelupas|ngelupas|merah|kemerahan)|merkuri|mercury|hidrokuinon|hydroquinone|steroid|"
    r"etiket\s+biru|bahan\s+(?:berbahaya|keras)|krim\s+abal|abal-abal|produk\s+palsu|barang\s+(?:palsu|kw)|efek\s+samping)\b",
    re.IGNORECASE,
)
KEAMANAN_SAFE_RE = re.compile(
    r"\b(?:fungal\s+acne\s+safe|non[\s-]*comedogenic|hypoallergenic|dermatologically\s+tested|"
    r"bebas\s+(?:merkuri|paraben|alkohol|alcohol|silikon|sulfate|fragrance)|"
    r"no\s*\(?\s*(?:alcohol|alkohol|paraben|sulfate|silicone)|"
    r"aman\s+(?:di|buat|untuk|bagi|dipakai|digunakan|banget|kok|u/)|"
    r"(?:kulit|wajah|bumil|busui|kandungan(?:nya)?|formula(?:nya)?|produk(?:nya)?)\b[^,.;:!\n]{0,18}\baman)\b",
    re.IGNORECASE,
)

KUALITAS_RE = re.compile(
    r"\b(?:tekstur(?:nya)?|formula(?:nya)?|kualitas(?:nya)?|mutu(?:nya)?|halus|lembut|ringan|meresap|menyerap|nyerap|nyerep|"
    r"lengket|greasy|berat\s+di\s+kulit|lembap|lembab|melembapkan|melembabkan|ngelembabin|ngelembapin|kering\s+ketarik|"
    r"mencerahkan|cerah(?:an)?|glowing|kenyal|plumpy|segar|seger|adem|calming|soothing|menenangkan|membersihkan|bersih|"
    r"mengangkat\s+(?:kotoran|debu|sel\s+kulit\s+mati|makeup)|tahan\s+lama|kurang\s+tahan|awet|luntur|transferproof|"
    r"coverage(?:nya)?|pigmented|oksidasi|cakey|patchy|white\s*cast|tone\s*up|warna(?:nya)?|shade(?:nya)?|wangi(?:nya)?|"
    r"aroma(?:nya)?|bau(?:nya)?|aplikator(?:nya)?|pump(?:nya)?|spray(?:nya)?|"
    r"ampuh|efektif|manjur|ngaruh|bagus|cocok|nyaman|worth\s+it|gentle)\b",
    re.IGNORECASE,
)
KUALITAS_INHERENT_NEG_RE = re.compile(
    r"\b(?:lengket|greasy|berat\s+di\s+kulit|kering\s+ketarik|ketarik|kusam|luntur|oksidasi|cakey|patchy|dempul|"
    r"white\s*cast|menggumpal|bau\s+(?:menyengat|aneh|kimia|ganggu)|pump(?:nya)?\s+macet|biasa\s+saja|biasa\s+aja|"
    r"b\s+aja|(?<!so\s)so\s+so(?!\s+(?:so|in|much|good|love|happy|nice))|zonk|mengecewakan|kecewa|boros)\b",
    re.IGNORECASE,
)
KUALITAS_NEGATED_POS_RE = re.compile(
    r"\b(?:kurang|tidak|tdk|tak|gak|ga|gk|ngga|nggak|enggak|belum|blm)\s+(?:begitu\s+|terlalu\s+)?"
    r"(?:tahan(?:\s+lama)?|awet|lembap|lembab|melembapkan|melembabkan|mencerahkan|cerah|meresap|menyerap|nyerap|"
    r"halus|lembut|ringan|pigmented|coverage|ampuh|efektif|manjur|ngaruh|ngefek|bagus|cocok|nyaman|worth\s+it|oke|maksimal|nampol|suka|puas)\b"
    r"|\b(?:agak|terlalu)\s+(?:keras|kasar|kering|berminyak|lengket|berat|menyengat|bau|"
    r"lama\s+(?:meresap|menyerap|nyerap|nyerep|kering))\b|\bterlalu\s+(?:kental|cair)\b"
    r"|\b(?:meresap|menyerap|nyerap|nyerep)(?:nya)?\s+(?:(?:juga|agak|lumayan|cukup)\s+)*lama\b"
    r"|\bcepat\s+(?:hilang|luntur|pudar|habis|minyak(?:an)?)\b",
    re.IGNORECASE,
)
