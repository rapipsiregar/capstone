"""TDD for the text-only silver sentiment rubric (Task 1.2), using wording from real catalog reviews."""

import inspect

import pandas as pd
import pytest

from backend.config import CATALOG_CSV_PATH
from backend.services import sentiment_annotator
from backend.services.dataset_builder import annotate_catalog_dataframe
from backend.services.sentiment_annotator import SENTIMENT_LABELS, assign_text_sentiment_label


@pytest.mark.parametrize("text", (
    "Aku suka banget sama produk ini, bikin kulit lembab dan cerah.",
    "Nggak lengket, nggak bikin jerawatan, dan cepat meresap.",
    "bruntusan dan jerawatku udah mulai ilang",
    "Awalnya takut nggak cocok, ternyata cocok banget dan pasti repurchase!",
    "Bagus banget, gakk bakalan nyesel deh beli produk ini",
    "Agak lengket sedikit, tapi overall suka banget, kulit jadi halus dan glowing, love!",
))
def test_positive_reviews_including_negated_flaws(text: str) -> None:
    """Negated flaws, healed skin, and one small flaw among clear praise remain positive."""
    assert assign_text_sentiment_label(text) == "Positif"


@pytest.mark.parametrize("text", (
    "Tidak cocok di aku, malah bikin bruntusan. Nyesel beli.",
    "ternyata ga melembabkan sama sekali, malah harganya lumayan mahal",
    "udah pake sebulan ga ada efek apa2, zonk",
    "Kurang bagus, tidak mencerahkan, dan wanginya bikin pusing.",
    "malah timbul bruntusan dan jerawat batu. sedih banget",
))
def test_negative_reviews_including_negated_praise(text: str) -> None:
    """Negated praise and adverse reactions are negative."""
    assert assign_text_sentiment_label(text) == "Negatif"


@pytest.mark.parametrize("text", (
    "Beli ini di toko online minggu lalu, isinya 30ml dengan botol kaca.",
    "Teksturnya ringan dan gampang meresap, tapi di aku malah muncul jerawat.",
    "Wanginya enak, tapi kurang melembabkan di kulitku.",
    "biasa aja sih",
    "",
))
def test_neutral_covers_plain_description_and_balanced_mixed_reviews(text: str) -> None:
    """No opinion, lukewarm opinion, or balanced praise and complaint is neutral."""
    assert assign_text_sentiment_label(text) == "Netral"


def test_sentiment_never_reads_star_rating() -> None:
    """The label depends on text alone: changing every rating must not change any label."""
    assert "rating" not in "".join(inspect.signature(assign_text_sentiment_label).parameters)
    assert "rating_bintang" not in inspect.getsource(sentiment_annotator)
    rows = pd.read_csv(CATALOG_CSV_PATH, keep_default_na=False).sample(200, random_state=3)
    flipped = rows.assign(rating_bintang=6 - rows["rating_bintang"].astype(int))
    original, _ = annotate_catalog_dataframe(rows)
    changed, _ = annotate_catalog_dataframe(flipped)
    assert original["label_sentimen"].tolist() == changed["label_sentimen"].tolist()


def test_catalog_has_a_sentiment_label_on_every_row() -> None:
    """All catalog rows carry one of the three sentiment labels and every class occurs."""
    labels = pd.read_csv(CATALOG_CSV_PATH, keep_default_na=False)["label_sentimen"]
    assert len(labels) >= 19485 and set(labels) == set(SENTIMENT_LABELS)
