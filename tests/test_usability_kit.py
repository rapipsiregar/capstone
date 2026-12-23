"""
TDD tests for the ISO 9241-11 usability kit (Task 5.3).
The scores below are arithmetic fixtures for the scorer; the shipped sheets must stay blank.
"""

import pandas as pd
import pytest

from backend.config import USABILITY_DIR
from scripts.score_usability import score_satisfaction, score_tasks, summarize_usability


def _write(folder, respondents):
    tasks = [{"kode_responden": f"X{r}", "tugas": t, "selesai": "tidak" if (r == 0 and t == "T2") else "ya",
              "waktu_detik": "" if (r == 0 and t == "T2") else str(10 * (r + 1)), "catatan": ""} for r in range(respondents) for t in ("T1", "T2")]
    pd.DataFrame(tasks).to_csv(folder / "lembar-waktu.csv", index=False)
    pd.DataFrame([{"kode_responden": f"X{r}", "P1": "4", "P2": "5"} for r in range(respondents)]).to_csv(folder / "kuesioner.csv", index=False)


def test_scorer_counts_completion_median_and_satisfaction(tmp_path):
    _write(tmp_path, 5)
    out = summarize_usability(str(tmp_path))
    assert out["penyelesaian_persen"] == 90.0
    assert out["median_waktu_detik"] == 30.0
    assert out["kepuasan_rata_rata"] == 4.5
    assert out["target_penyelesaian_tercapai"] and out["target_kepuasan_tercapai"]


def test_scorer_gives_no_verdict_below_five_respondents(tmp_path):
    _write(tmp_path, 4)
    out = summarize_usability(str(tmp_path))
    assert "belum cukup" in out["status"] and "target_kepuasan_tercapai" not in out


def test_scorer_rejects_invalid_answers():
    with pytest.raises(ValueError):
        score_satisfaction(pd.DataFrame([{"kode_responden": "X", "P1": "6"}]))
    with pytest.raises(ValueError):
        score_satisfaction(pd.DataFrame([{"kode_responden": "X", "P1": "4", "P2": ""}]))
    with pytest.raises(ValueError):
        score_tasks(pd.DataFrame([{"kode_responden": "X", "tugas": "T1", "selesai": "ya", "waktu_detik": ""}]))


def test_shipped_sheets_are_blank_and_cover_five_respondents():
    out = summarize_usability(USABILITY_DIR)
    assert out["percobaan"] == 0 and out["kepuasan_rata_rata"] is None and out["median_waktu_detik"] is None
    sheet = pd.read_csv(f"{USABILITY_DIR}/lembar-waktu.csv", dtype=str, keep_default_na=False)
    assert sheet["kode_responden"].nunique() >= 5
    assert (sheet[["selesai", "waktu_detik", "catatan"]] == "").all().all()
