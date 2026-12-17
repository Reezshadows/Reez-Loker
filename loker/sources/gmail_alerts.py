"""Sumber: email Job Alert dari LinkedIn, JobStreet, Glints, Kalibrr di Gmail.

Login pakai IMAP + App Password Gmail (bukan password biasa).
Email alert berisi banyak link; kita ambil link yang mengarah ke halaman lowongan
beserta teks di sekitarnya (judul, perusahaan, lokasi).
"""
from __future__ import annotations

import email
import imaplib
import logging
import re
from email.header import decode_header, make_header
from html.parser import HTMLParser

from loker.models import Job, canonical_url

log = logging.getLogger(__name__)

# Pola URL halaman lowongan per situs.
JOB_URL_PATTERNS = {
    "linkedin": re.compile(r"linkedin\.com/(comm/)?jobs/view/\d+", re.I),
    "jobstreet": re.compile(r"(jobstreet\.co\.id|jobstreet\.com|seek\.com)[^\s\"']*/job/\d+", re.I),
    "glints": re.compile(r"glints\.com/[a-z]{2}/opportunities/jobs/", re.I),
    "kalibrr": re.compile(r"kalibrr\.(com|id)/c/[^/]+/jobs/\d+", re.I),
}
# Teks tombol yang bukan judul lowongan.
GENERIC_TEXT = re.compile(
    r"^(view|see|lihat|apply|lamar|selengkapnya|detail|more|show|easy apply)\b", re.I
)


def detect_site(url: str) -> str | None:
    for site, pat in JOB_URL_PATTERNS.items():
        if pat.search(url):
            return site
    return None


class _AlertParser(HTMLParser):
    """Kumpulkan anchor ke halaman lowongan + 3 potong teks setelahnya."""

    def __init__(self):
        super().__init__()
        self.items: list[dict] = []  # {url, site, text, after: [..]}
        self._current: dict | None = None
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("style", "script", "head"):
            self._skip += 1
        if tag == "a":
            href = dict(attrs).get("href") or ""
            site = detect_site(href)
            if site:
                self._current = {"url": href, "site": site, "text": "", "after": []}
                self.items.append(self._current)
            else:
                self._current = None

    def handle_endtag(self, tag):
        if tag in ("style", "script", "head") and self._skip:
            self._skip -= 1
        if tag == "a" and self._current is not None:
            self._current["closed"] = True

    def handle_data(self, data):
        if self._skip:
            return
        text = " ".join(data.split())
        if not text:
            return
        if self._current is not None and not self._current.get("closed"):
            self._current["text"] = (self._current["text"] + " " + text).strip()
            return
        # Teks setelah anchor terakhir (perusahaan, lokasi, dst.)
        if self.items and len(self.items[-1]["after"]) < 3:
            self.items[-1]["after"].append(text)


def parse_alert_html(html: str) -> list[Job]:
    p = _AlertParser()
    p.feed(html)
    by_url: dict[str, dict] = {}
    for it in p.items:
        key = canonical_url(it["url"])
        text = it["text"]
        usable = text and not GENERIC_TEXT.match(text) and 3 <= len(text) <= 150
        prev = by_url.get(key)
        if prev is None:
            by_url[key] = dict(it, text=text if usable else "")
        elif usable and not prev["text"]:
            prev["text"], prev["after"] = text, it["after"]
    jobs = []
    for it in by_url.values():
        if not it["text"]:
            continue
        after = [a for a in it["after"] if not GENERIC_TEXT.match(a)]
        jobs.append(Job(
            title=it["text"],
            company=after[0] if len(after) > 0 else "",
            location=after[1] if len(after) > 1 else "",
            url=it["url"],
            source=f"email/{it['site']}",
        ))
    return jobs


def _html_part(msg: email.message.Message) -> str:
    for part in msg.walk() if msg.is_multipart() else [msg]:
        if part.get_content_type() == "text/html":
            payload = part.get_payload(decode=True) or b""
            return payload.decode(part.get_content_charset() or "utf-8", errors="replace")
    return ""


def fetch(address: str, app_password: str, query: str) -> list[Job]:
    jobs: list[Job] = []
    imap = imaplib.IMAP4_SSL("imap.gmail.com")
    try:
        imap.login(address, app_password)
        imap.select('"[Gmail]/All Mail"', readonly=True)
        # X-GM-RAW = pakai sintaks pencarian Gmail biasa.
        status, data = imap.search(None, "X-GM-RAW", f'"{query}"')
        ids = data[0].split() if status == "OK" and data and data[0] else []
        log.info("Gmail: %d email alert cocok", len(ids))
        for num in ids[-100:]:
            status, msg_data = imap.fetch(num, "(RFC822)")
            if status != "OK" or not msg_data or not msg_data[0]:
                continue
            msg = email.message_from_bytes(msg_data[0][1])
            subject = str(make_header(decode_header(msg.get("Subject", ""))))
            found = parse_alert_html(_html_part(msg))
            log.info("  '%s': %d lowongan", subject[:60], len(found))
            jobs.extend(found)
    finally:
        try:
            imap.logout()
        except Exception:
            pass
    return jobs
