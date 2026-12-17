"""Sumber: channel Telegram publik yang membagikan info lowongan.

Memakai halaman pratinjau publik https://t.me/s/<channel> — tanpa akun/login Telegram.
Hanya channel publik yang bisa dibaca dengan cara ini.
"""
from __future__ import annotations

import logging
import html as htmllib
import re
from datetime import datetime, timedelta, timezone

import requests

from loker.models import Job

log = logging.getLogger(__name__)

LOKER_HINT = re.compile(
    r"lowongan|loker|hiring|dibutuhkan|vacancy|we.?re looking|job opening|rekrut|open position",
    re.I,
)
COMPANY_HINT = re.compile(r"^(?:perusahaan|company|pt\.?|cv\.?)\s*[:\-]?\s*(.+)$", re.I)
POSITION_HINT = re.compile(r"^(?:posisi|position|jabatan|role)\s*[:\-]\s*(.+)$", re.I)
LOCATION_HINT = re.compile(r"^(?:lokasi|location|penempatan)\s*[:\-]\s*(.+)$", re.I)


def parse_fields(text: str) -> tuple[str, str, str]:
    """Ambil (posisi, perusahaan, lokasi) dari teks lowongan bebas."""
    lines = [l.strip(" *_•-#📌✅🔥").strip() for l in text.splitlines() if l.strip()]
    title = company = location = ""
    for line in lines[:15]:
        if not title and (m := POSITION_HINT.match(line)):
            title = m.group(1)
        elif not company and (m := COMPANY_HINT.match(line)):
            company = line if line.lower().startswith(("pt", "cv")) else m.group(1)
        elif not location and (m := LOCATION_HINT.match(line)):
            location = m.group(1)
    if not title:
        title = lines[0][:120] if lines else "Lowongan"
    return title.strip(), company.strip(), location.strip()


def message_to_job(text: str, channel: str, msg_id: int, date: str = "") -> Job | None:
    if not text or not LOKER_HINT.search(text):
        return None
    title, company, location = parse_fields(text)
    return Job(
        title=title,
        company=company,
        location=location,
        url=f"https://t.me/{channel}/{msg_id}",
        source=f"telegram/{channel}",
        description=text[:1500],
        posted=date,
    )


POST_RE = re.compile(r'data-post="([^"]+)"')
TEXT_RE = re.compile(r'<div class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>', re.S)
DATE_RE = re.compile(r'<time[^>]*datetime="([^"]+)"')


def _html_to_text(fragment: str) -> str:
    fragment = re.sub(r"<br\s*/?>", "\n", fragment or "")
    fragment = re.sub(r"<[^>]+>", "", fragment)
    return htmllib.unescape(fragment).strip()


def parse_preview(page: str, channel: str, since: datetime) -> list[Job]:
    jobs = []
    # Satu blok per pesan: potong halaman di awal setiap pembungkus pesan.
    chunks = re.split(r'(?=<div class="tgme_widget_message_wrap)', page)
    for chunk in chunks:
        post, date_m = POST_RE.search(chunk), DATE_RE.search(chunk)
        if not post or not date_m:
            continue
        try:
            when = datetime.fromisoformat(date_m.group(1))
            msg_id = int(post.group(1).rsplit("/", 1)[1])
        except (ValueError, IndexError):
            continue
        if when < since:
            continue
        text_m = TEXT_RE.search(chunk)
        text = _html_to_text(text_m.group(1)) if text_m else ""
        job = message_to_job(text, channel, msg_id, when.date().isoformat())
        if job:
            jobs.append(job)
    return jobs


def fetch(channels: list[str], hours: int = 26, session=None, timeout: int = 30) -> list[Job]:
    session = session or requests.Session()
    since = datetime.now(timezone.utc) - timedelta(hours=hours)
    out: list[Job] = []
    for ch in channels:
        ch = ch.lstrip("@").strip()
        try:
            r = session.get(f"https://t.me/s/{ch}", timeout=timeout,
                            headers={"User-Agent": "Mozilla/5.0 (loker-finder)"})
            r.raise_for_status()
            found = parse_preview(r.text, ch, since)
            log.info("Telegram @%s: %d lowongan", ch, len(found))
            out.extend(found)
        except requests.RequestException as e:
            log.warning("Telegram @%s gagal: %s", ch, e)
    return out
