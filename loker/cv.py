"""Baca CV kamu (config/cv.pdf, cv.docx, cv.txt, atau cv.md) sebagai acuan kecocokan.

Isi CV dikirim ke Claude bersama profil. Email & nomor telepon dihapus dulu
karena tidak dibutuhkan untuk menilai lowongan.
"""
from __future__ import annotations

import logging
import re
import zipfile
from pathlib import Path

log = logging.getLogger(__name__)
CANDIDATES = ["cv.pdf", "cv.docx", "cv.txt", "cv.md"]
MAX_CHARS = 12000

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE_RE = re.compile(r"(?:\+62|62|0)[\s\-.]?8[\d\s\-.]{7,14}\d")


def _pdf_text(path: Path) -> str:
    from pypdf import PdfReader

    return "\n".join(page.extract_text() or "" for page in PdfReader(path).pages)


def _docx_text(path: Path) -> str:
    with zipfile.ZipFile(path) as z:
        xml = z.read("word/document.xml").decode("utf-8", errors="replace")
    xml = re.sub(r"</w:p>", "\n", xml)
    xml = re.sub(r"<w:tab/>", " ", xml)
    return re.sub(r"<[^>]+>", "", xml)


def clean(text: str) -> str:
    text = EMAIL_RE.sub("[email]", text)
    text = PHONE_RE.sub("[telepon]", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n", text)
    return text.strip()[:MAX_CHARS]


def load_cv(config_dir: str | Path) -> str:
    for name in CANDIDATES:
        path = Path(config_dir) / name
        if not path.exists():
            continue
        try:
            if name.endswith(".pdf"):
                raw = _pdf_text(path)
            elif name.endswith(".docx"):
                raw = _docx_text(path)
            else:
                raw = path.read_text(encoding="utf-8", errors="replace")
        except Exception as e:
            log.warning("CV %s tidak bisa dibaca: %s", name, e)
            return ""
        text = clean(raw)
        if len(text) < 100:
            log.warning("CV %s hampir kosong (mungkin hasil scan/gambar). Pakai cv.txt saja.", name)
        log.info("CV dibaca dari %s (%d karakter)", name, len(text))
        return text
    return ""
