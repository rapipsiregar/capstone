"""Regression tests for the three aspect-rule error patterns of Task 1.1, quoted from real catalog reviews."""

import pytest

from backend.services.communication_aspects import extract_review_communication_aspects

IMPROVED_SKIN = (
    "Ini produk jadi andalan aku pas lagi muncul jerawat",
    "ngebersihin pori jadi jerawat jarang muncul lagii",
    "menenangkan kulit, jadi bikin lembab dan mengurangi jerawatan",
    "biasanya sebelum haid selalu muncul jerawat",
    "kadang suka bruntusan kalau habis panas2an diluar sana",
    "gag bkin breakout sama sekali",
    "mengurangi tekstur dan gak bikin beruntusan atau iritasi",
    "disaranin pake produk inii buat ngatasin jerawat bruntusan komedo",
    "bruntusan dan jerawatku udah mulai ilang",
    "beberapa kali pakai lulur ini beruntusan berkurang dan wajah lebih bersih",
    "dipakai ringan di kulit , ngredain iritasi di muka dan mengeringkan jerawat ku juga",
    "masker yang bagus banget untuk ilangin jerawat dan beruntusan di mukaku",
    "dia juga berhasil ilangin bruntusan yang lumayan banyak diwajah",
    "atasin masalah bruntusan dan jerawat aku",
    "penyelamat waktu breakout satu muka cuma pake ini",
    "Sekarang ini jd andalan bgt kalo ada beruntusan, dipakein ini lgsg mendingan",
    "skincare andalan kalo kulit lagi rewel bruntusan pake ini ngebantu banget",
)
NOT_A_QUALITY_FLAW = (
    "gak bikin kulit wajah ketarik karena terlalu kering",
    "so so so in love with BBL",
    "produk lain malah kurang melembabkan",
    "kulitku gampang rewel kalau ga cocok sama skincare",
    "mungkin kalo yang gasuka pake serum gel karena lengket",
    "Cepet meresap dan ngak lengket",
    "awalnya aku pikir bakal lengket",
    "kulit saya yg kusam sekarang jadi cerah",
    "gaada rasa lengket sama sekali di kulit",
    "bikin wajah aku yg cenderung kusam ini jadi lebih glowing dan lembab",
    "ngebuat kulit yang awalnya kusam sekarang udah kelihatan lebih putih cerah",
    "Difokuskan untuk mengatasi kulit kusam",
    "wajah jadi lembab dan glowing... dipake g lengket",
    "Teksturnya ga terlalu lengket dan cepat menyerap",
    "tekstur serum ini pas tidak terlalu cair ataupun terlalu kental",
    "aromanya khas raiku banget ga terlalu menyengat",
    "awalnya takut nggak cocok, ternyata cocok",
    "Untuk kulitku yg sensitif ini blm ada tanda2 ga cocok Alhamdulillah",
    "jerawat dan bekas jerawatku cepat hilang",
)
REAL_SAFETY_COMPLAINTS = (
    "bikin kulit lembab tapi muncul jerawat gede dan bruntusan",
    "tapiiii pake ini malah jd jerawat gede gede itu",
    "Baru dipakai dua hari langsung komedoan dan perih di pipi.",
    "Besokannya langsung beruntusan kecil2 dan banyak, ternyata ngga ilang juga beruntusannya",
    "gak cocok malah bikin bruntusan",
    "pas pake ini muka jadi bruntusan parah",
    "kalau digosok tuh bikin perih ke muka",
    "begitu stop pakai produk ini bruntusan hilang",
)
REAL_QUALITY_COMPLAINTS = (
    "bikin kulit aku jadi rada kusam",
    "minusnya agak lengket ajaaa kalau dipake kebanyakann",
    "malah ga cocok di kulitku",
    "Sayangnya bedak ini kurang tahan lama dan cepat luntur.",
    "ada white cast pas apply night cream nya",
)


@pytest.mark.parametrize("text", IMPROVED_SKIN)
def test_improving_or_initial_skin_problem_is_not_a_safety_complaint(text: str) -> None:
    """Pattern (a): a skin problem that heals, or existed before use, must not blame the product."""
    assert "Keamanan" not in extract_review_communication_aspects(text)["aspects_concern"]


@pytest.mark.parametrize("text", NOT_A_QUALITY_FLAW)
def test_initial_condition_or_informal_negation_is_not_a_quality_complaint(text: str) -> None:
    """Pattern (b): initial dull skin and informal negation must not become a quality complaint."""
    assert "Kualitas" not in extract_review_communication_aspects(text)["aspects_concern"]


@pytest.mark.parametrize("text", (
    "kemasannya botol kaca isi 30ml", "di kemasan ada tulisan 10 gram", "packaging tutup putih kotak",
))
def test_packaging_word_alone_is_not_quality_praise(text: str) -> None:
    """Pattern (c): merely mentioning the packaging says nothing about product quality."""
    assert "Kualitas" not in extract_review_communication_aspects(text)["aspects_detected"]


@pytest.mark.parametrize("text", REAL_SAFETY_COMPLAINTS)
def test_real_safety_complaints_are_still_detected(text: str) -> None:
    """Guards against over-correction on genuine adverse reactions."""
    assert "Keamanan" in extract_review_communication_aspects(text)["aspects_concern"]


@pytest.mark.parametrize("text", REAL_QUALITY_COMPLAINTS)
def test_real_quality_complaints_are_still_detected(text: str) -> None:
    """Guards against over-correction on genuine quality flaws."""
    assert "Kualitas" in extract_review_communication_aspects(text)["aspects_concern"]
