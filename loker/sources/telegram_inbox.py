"""Sumber: postingan yang kamu kirim/bagikan sendiri ke bot Telegram kamu.

Lihat postingan loker menarik di LinkedIn (atau di mana saja)? Tekan Bagikan → Telegram →
bot kamu, atau salin teks postingannya ke bot. Saat aplikasi berjalan berikutnya,
postingan itu ikut dinilai dan masuk dashboard.

Hanya pesan dari TELEGRAM_CHAT_ID kamu yang diproses. Telegram menyimpan pesan ke bot
selama 24 jam, karena itu workflow berjalan beberapa kali sehari.
"""
from __future__ import annotations

import logging
import re
from datetime import datetime, timezone

import requests

from loker.models import Job
from loker.sources.telegram_channels import parse_fields

log = logging.getLogger(__name__)
URL_RE = re.compile(r"https?://\S+")


def _site(url: str) -> str:
    if "linkedin.com" in url:
        return "linkedin-post" if ("/posts/" in url or "/feed/" in url) else "linkedin"
    m = re.match(r"https?://(?:www\.)?([^/]+)", url)
    return m.group(1) if m else "link"


def update_to_job(update: dict, chat_id: str) -> Job | None:
    msg = update.get("message") or update.get("channel_post") or {}
    if str(msg.get("chat", {}).get("id")) != str(chat_id):
        return None  # abaikan orang lain yang kebetulan chat ke bot
    text = (msg.get("text") or msg.get("caption") or "").strip()
    if not text or text.startswith("/"):
        return None
    urls = URL_RE.findall(text)
    for ent in msg.get("entities", []) + msg.get("caption_entities", []):
        if ent.get("type") == "text_link" and ent.get("url"):
            urls.append(ent["url"])
    body = URL_RE.sub("", text).strip()
    url = urls[0].rstrip(").,") if urls else ""
    if body:
        title, company, location = parse_fields(body)
    else:
        title, company, location = "Postingan lowongan (buka link untuk detail)", "", ""
    date = datetime.fromtimestamp(msg.get("date", 0), timezone.utc).date().isoformat()
    return Job(
        title=title,
        company=company,
        location=location,
        url=url,
        source=f"dibagikan/{_site(url)}" if url else "dibagikan/teks",
        description=body[:1500],
        posted=date,
    )


def fetch(token: str, chat_id: str, session=None, timeout: int = 30) -> list[Job]:
    session = session or requests.Session()
    try:
        r = session.get(f"https://api.telegram.org/bot{token}/getUpdates", timeout=timeout,
                        params={"allowed_updates": '["message"]'})
        r.raise_for_status()
        updates = r.json().get("result", [])
    except (requests.RequestException, ValueError) as e:
        log.warning("Kotak masuk bot Telegram gagal dibaca: %s", e)
        return []
    jobs = [j for u in updates if (j := update_to_job(u, chat_id))]
    log.info("Bot Telegram: %d postingan dibagikan", len(jobs))
    return jobs
