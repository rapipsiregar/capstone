"""
ISO 9241-11 Usability Scorer for the Sensereine field test with UMKM respondents (<= 256 LOC).
Reads the filled time sheet and questionnaire; blank rows are ignored and never replaced with values.
"""

import argparse
import json
import os
import sys
from typing import Any, Dict, List

import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.config import USABILITY_DIR  # noqa: E402

TIME_SHEET, QUESTIONNAIRE = "lembar-waktu.csv", "kuesioner.csv"
MIN_RESPONDENTS, MIN_COMPLETION, MIN_SATISFACTION = 5, 80.0, 4.0
DONE_VALUES = {"ya": True, "tidak": False}


def _read_sheet(path: str) -> pd.DataFrame:
    """Reads one sheet as trimmed text so blank cells stay blank."""
    return pd.read_csv(path, dtype=str, keep_default_na=False).apply(lambda col: col.str.strip())


def score_tasks(sheet: pd.DataFrame) -> Dict[str, Any]:
    """Computes completion rate over all attempts and the median time of completed tasks."""
    filled = sheet[sheet["selesai"] != ""]
    unknown = sorted(set(filled["selesai"].str.lower()) - set(DONE_VALUES))
    if unknown:
        raise ValueError(f"Kolom 'selesai' hanya boleh berisi ya atau tidak, ditemukan: {unknown}")
    done = filled["selesai"].str.lower().map(DONE_VALUES).astype(bool)
    if (filled.loc[done, "waktu_detik"] == "").any():
        raise ValueError("Tugas yang selesai wajib memiliki waktu_detik.")
    seconds = pd.to_numeric(filled.loc[done, "waktu_detik"])
    if (seconds <= 0).any():
        raise ValueError("waktu_detik harus lebih besar dari 0.")
    per_task = {
        str(task): {"percobaan": int(len(rows)), "selesai": int(done[rows.index].sum())}
        for task, rows in filled.groupby("tugas")
    }
    return {
        "responden_tugas": sorted(filled["kode_responden"].unique()), "percobaan": int(len(filled)),
        "penyelesaian_persen": round(float(done.mean()) * 100, 1) if len(filled) else None,
        "median_waktu_detik": float(seconds.median()) if len(seconds) else None, "per_tugas": per_task,
    }


def score_satisfaction(sheet: pd.DataFrame) -> Dict[str, Any]:
    """Averages the Likert answers of respondents who completed the whole questionnaire."""
    items: List[str] = [c for c in sheet.columns if c.startswith("P")]
    filled = sheet[(sheet[items] != "").any(axis=1)]
    if (filled[items] == "").any().any():
        raise ValueError("Kuesioner yang sudah diisi tidak boleh memiliki jawaban kosong.")
    answers = filled[items].astype(int)
    if not answers.empty and not answers.isin(range(1, 6)).all().all():
        raise ValueError("Jawaban kuesioner harus 1 sampai 5.")
    return {
        "responden_kuesioner": sorted(filled["kode_responden"].unique()),
        "kepuasan_rata_rata": round(float(answers.to_numpy().mean()), 2) if len(answers) else None,
    }


def summarize_usability(folder: str = USABILITY_DIR) -> Dict[str, Any]:
    """Combines both sheets; targets are judged only when at least five respondents filled both."""
    tasks = score_tasks(_read_sheet(os.path.join(folder, TIME_SHEET)))
    survey = score_satisfaction(_read_sheet(os.path.join(folder, QUESTIONNAIRE)))
    both = set(tasks["responden_tugas"]) & set(survey["responden_kuesioner"])
    result: Dict[str, Any] = {**tasks, **survey, "jumlah_responden_lengkap": len(both)}
    if len(both) < MIN_RESPONDENTS:
        return {**result, "status": f"Data belum cukup: {len(both)} dari minimal {MIN_RESPONDENTS} responden."}
    return {
        **result, "status": "Data cukup untuk dinilai.",
        "target_penyelesaian_tercapai": tasks["penyelesaian_persen"] >= MIN_COMPLETION,
        "target_kepuasan_tercapai": survey["kepuasan_rata_rata"] >= MIN_SATISFACTION,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Hitung hasil uji usabilitas ISO 9241-11.")
    parser.add_argument("--folder", default=USABILITY_DIR, help="folder berisi lembar-waktu.csv dan kuesioner.csv")
    print(json.dumps(summarize_usability(parser.parse_args().folder), indent=2, ensure_ascii=False))
