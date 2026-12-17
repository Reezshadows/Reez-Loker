"""Baca CV kamu (config/cv.pdf, cv.docx, cv.txt, atau cv.md) sebagai acuan kecocokan.

Isi CV dikirim ke Claude bersama profil. Email & nomor telepon dihapus dulu
karena tidak dibutuhkan untuk menilai lowongan.
"""
from __future__ import annotations

import base64
import html
import binascii
import io
import logging
import re
import zipfile
from pathlib import Path

log = logging.getLogger(__name__)
CANDIDATES = ["cv.pdf", "cv.docx", "cv.txt", "cv.md"]
MAX_CHARS = 20000

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
LINKEDIN_RE = re.compile(r"(?:https?://)?(?:www\.)?linkedin\.com/in/\S+", re.I)
PHONE_RE = re.compile(r"(?:\+62|62|0)[\s\-.]?8[\d\s\-.]{7,14}\d")


def _pdf_text(path) -> str:
    from pypdf import PdfReader

    return "\n".join(page.extract_text() or "" for page in PdfReader(path).pages)


def _docx_text(path) -> str:
    with zipfile.ZipFile(path) as z:
        xml = z.read("word/document.xml").decode("utf-8", errors="replace")
    # Angka posisi gambar/kotak teks (wp:posOffset dsb.) bukan isi CV.
    xml = re.sub(r"<wp:posOffset>.*?</wp:posOffset>", "", xml, flags=re.S)
    xml = re.sub(r"<w:instrText[^>]*>.*?</w:instrText>", "", xml, flags=re.S)
    xml = re.sub(r"</w:p>", "\n", xml)
    xml = re.sub(r"<w:tab/>", " ", xml)
    return html.unescape(re.sub(r"<[^>]+>", "", xml))


def clean(text: str) -> str:
    text = EMAIL_RE.sub("[email]", text)
    text = PHONE_RE.sub("[telepon]", text)
    text = LINKEDIN_RE.sub("[linkedin]", text)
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


def load_cv_base64(data: str) -> str:
    """CV dari GitHub Secret CV_BASE64 (isi file cv.pdf/docx/txt yang di-encode base64).
    Dipakai jika repo public, supaya file CV tidak ikut terlihat di repo."""
    try:
        raw = base64.b64decode("".join(data.split()), validate=True)
    except (binascii.Error, ValueError):
        log.warning("CV_BASE64 bukan base64 yang valid")
        return ""
    try:
        if raw.startswith(b"%PDF"):
            text = _pdf_text(io.BytesIO(raw))
        elif raw.startswith(b"PK"):
            text = _docx_text(io.BytesIO(raw))
        else:
            text = raw.decode("utf-8", errors="replace")
    except Exception as e:
        log.warning("CV dari CV_BASE64 tidak bisa dibaca: %s", e)
        return ""
    log.info("CV dibaca dari secret CV_BASE64")
    return clean(text)
