"""Deteksi syarat pendidikan minimal dari teks lowongan.

Tingkat: SMA/SMK=1, D1/D2=1.5, D3=2, D4/S1=3, S2=4, S3=5.
Syarat minimal = tingkat TERENDAH yang disebut (mis. "SMA/SMK/D3" → SMA).
"""
from __future__ import annotations

import re

LEVELS = [
    (1.0, "SMA/SMK", r"\b(?:sma|smk|smu|stm|slta|sederajat|high\s*school|vocational\s*high)\b"),
    (1.5, "D1/D2", r"\b(?:d-?1|d-?2|d-i|d-ii|diploma\s*(?:1|2|i|ii)(?!i))\b"),
    (2.0, "D3", r"\b(?:d-?3|d-?iii|diploma(?:\s*(?:3|iii|tiga))?|associate\s*degree)\b"),
    (3.0, "S1", r"\b(?:s-?1|d-?4|d-?iv|sarjana|bachelor'?s?|undergraduate|university\s*degree"
                r"|strata\s*1|lulusan\s*universitas|fresh\s*graduates?\s*(?:s1|sarjana))\b"),
    (4.0, "S2", r"\b(?:s-?2|magister|master'?s?\s*degree|mba)\b"),
    (5.0, "S3", r"\b(?:s-?3|doktor|ph\.?\s*d)\b"),
]
COMPILED = [(lvl, name, re.compile(p, re.I)) for lvl, name, p in LEVELS]
# "D3" sering muncul di nama lain (mis. "Toyota D3", "D3 Engine"); "diploma" juga di "diplomasi".
NOT_EDU = re.compile(r"diplomasi|diplomat", re.I)


def levels_mentioned(text: str) -> list[tuple[float, str]]:
    text = NOT_EDU.sub(" ", text or "")
    return sorted({(lvl, name) for lvl, name, rx in COMPILED if rx.search(text)})


def minimum_education(text: str) -> tuple[float | None, str]:
    """(tingkat, label) syarat minimal, atau (None, "") jika tidak disebut."""
    found = levels_mentioned(text)
    if not found:
        return None, ""
    lvl = found[0][0]
    labels = "/".join(name for l, name in found if l <= 3.0) or found[0][1]
    return lvl, labels


def passes(text: str, accept_min: float = 2.0, accept_max: float = 3.0,
           show_unknown: bool = True) -> tuple[bool, str]:
    """Lolos jika syarat minimal di antara accept_min..accept_max (default D3..S1)."""
    lvl, label = minimum_education(text)
    if lvl is None:
        return show_unknown, ""
    return accept_min <= lvl <= accept_max, label
