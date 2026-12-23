"""
Review Period Filter on `waktu_timestamp`, read as Western Indonesia Time (<= 256 LOC).
"""

from datetime import date
from typing import List, Optional

from fastapi import HTTPException
import pandas as pd

TIMEZONE = "Asia/Jakarta"


def _local_time(df: pd.DataFrame) -> pd.Series:
    """Converts the Unix timestamps of the reviews to local time; unreadable values become NaT."""
    seconds = pd.to_numeric(df["waktu_timestamp"], errors="coerce")
    return pd.to_datetime(seconds, unit="s", utc=True).dt.tz_convert(TIMEZONE)


def available_years(df: pd.DataFrame) -> List[int]:
    """Lists only the years that have reviews in the given rows, newest first."""
    if df.empty or "waktu_timestamp" not in df.columns:
        return []
    return sorted({int(y) for y in _local_time(df).dt.year.dropna()}, reverse=True)


def filter_period(df: pd.DataFrame, start: Optional[date], end: Optional[date]) -> pd.DataFrame:
    """Keeps reviews written from the start date up to and including the end date."""
    if start is None and end is None:
        return df
    if start and end and start > end:
        raise HTTPException(status_code=400, detail="Tanggal awal periode tidak boleh setelah tanggal akhir.")
    days = _local_time(df).dt.date
    keep = days.notna()
    if start:
        keep &= days >= start
    if end:
        keep &= days <= end
    return df[keep]
