"""Model data lowongan + util normalisasi untuk deteksi duplikat."""
from __future__ import annotations

import hashlib
import re
from dataclasses import asdict, dataclass
from urllib.parse import urlsplit, urlunsplit


def normalize(text: str) -> str:
    text = (text or "").lower()
    text = re.sub(r"\(.*?\)|\[.*?\]", " ", text)  # buang "(Remote)", "[Urgent]"
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return " ".join(text.split())


def canonical_url(url: str) -> str:
    """Buang query string/fragment (biasanya tracking) supaya link sama terdeteksi sama."""
    if not url:
        return ""
    p = urlsplit(url.strip())
    return urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path.rstrip("/"), "", ""))


def strip_html(text: str) -> str:
    text = re.sub(r"<[^>]+>", " ", text or "")
    text = text.replace("&nbsp;", " ").replace("&amp;", "&")
    return " ".join(text.split())


@dataclass
class Job:
    title: str
    company: str = ""
    location: str = ""
    url: str = ""
    source: str = ""
    description: str = ""
    salary: str = ""
    posted: str = ""
    score: int | None = None
    reason: str = ""
    # Syarat buta warna: "" (aman/tidak disebut), "syarat", "berisiko", "belum_dicek"
    colorblind: str = ""
    # Syarat pendidikan yang terdeteksi, mis. "D3/S1"; "" = tidak disebut
    education: str = ""

    @property
    def id(self) -> str:
        # Lowongan yang sama sering muncul di beberapa sumber: kunci = judul + perusahaan.
        key = normalize(self.title) + "|" + normalize(self.company)
        if not self.company:
            key += "|" + canonical_url(self.url)
        return hashlib.sha1(key.encode()).hexdigest()[:16]

    def to_dict(self) -> dict:
        d = asdict(self)
        d["id"] = self.id
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "Job":
        fields = cls.__dataclass_fields__
        return cls(**{k: v for k, v in d.items() if k in fields})
