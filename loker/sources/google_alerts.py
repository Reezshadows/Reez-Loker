"""Sumber: Google Alerts dalam bentuk RSS — dipakai untuk postingan LinkedIn yang publik.

Postingan "We're hiring" dari HRD yang publik ikut diindeks Google. Buat alert di
https://www.google.com/alerts dengan kueri seperti:
    site:linkedin.com/posts hiring "QA Engineer"
lalu pilih "Kirim ke: Umpan RSS" dan salin URL feed-nya ke config/settings.yaml.
"""
from __future__ import annotations

import logging
import re
import xml.etree.ElementTree as ET
from urllib.parse import parse_qs, urlsplit

import requests

from loker.models import Job, strip_html

log = logging.getLogger(__name__)
NS = {"a": "http://www.w3.org/2005/Atom"}


def _text(html_text: str) -> str:
    # Google menebalkan kata kunci dengan <b>; buang tanpa menambah spasi.
    return strip_html(re.sub(r"</?b>", "", html_text or ""))


def unwrap_google_url(url: str) -> str:
    """https://www.google.com/url?...&url=<asli>&... → <asli>"""
    parts = urlsplit(url)
    if parts.netloc.endswith("google.com") and parts.path == "/url":
        target = parse_qs(parts.query).get("url")
        if target:
            return target[0]
    return url


def _source_name(url: str) -> str:
    host = urlsplit(url).netloc.lower().removeprefix("www.")
    if host.endswith("linkedin.com"):
        return "linkedin-post" if "/posts/" in url or "/feed/" in url else "linkedin"
    return host or "web"


def parse_feed(xml_text: str) -> list[Job]:
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as e:
        log.warning("Feed Google Alerts tidak valid: %s", e)
        return []
    jobs = []
    for entry in root.findall("a:entry", NS):
        title = _text(entry.findtext("a:title", "", NS))
        link_el = entry.find("a:link", NS)
        url = unwrap_google_url(link_el.get("href", "")) if link_el is not None else ""
        if not title or not url:
            continue
        # Judul postingan LinkedIn biasanya "Nama Orang on LinkedIn: #hiring ..."
        poster = ""
        if " on LinkedIn: " in title:
            poster, title = title.split(" on LinkedIn: ", 1)
        snippet = _text(entry.findtext("a:content", "", NS))
        jobs.append(Job(
            title=title[:150],
            url=url,
            source=f"google-alert/{_source_name(url)}",
            description=((f"Dibagikan oleh {poster}. " if poster else "") + snippet)[:1500],
            posted=(entry.findtext("a:published", "", NS) or "")[:10],
        ))
    return jobs


def fetch(feeds: list[str], session=None, timeout: int = 30) -> list[Job]:
    session = session or requests.Session()
    out: list[Job] = []
    for url in feeds:
        try:
            r = session.get(url, timeout=timeout)
            r.raise_for_status()
            found = parse_feed(r.text)
            log.info("Google Alert %s…: %d hasil", url[:60], len(found))
            out.extend(found)
        except requests.RequestException as e:
            log.warning("Google Alert gagal: %s", e)
    return out
