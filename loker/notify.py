"""Kirim ringkasan lowongan ke Telegram lewat bot."""
from __future__ import annotations

import html
import logging

import requests

from loker.models import Job

log = logging.getLogger(__name__)
MAX_LEN = 4000  # batas pesan Telegram 4096


def format_digest(jobs: list[Job], total_new: int) -> list[str]:
    if not jobs:
        return [f"🔎 Hari ini ada {total_new} lowongan baru, tapi belum ada yang cukup cocok."]
    header = f"🔎 <b>{len(jobs)} lowongan cocok</b> (dari {total_new} lowongan baru)\n"
    blocks = []
    for j in jobs:
        e = html.escape
        meta = " · ".join(x for x in [e(j.company), e(j.location), e(j.salary)] if x)
        blocks.append(
            f"<b>{j.score}</b> | <a href=\"{e(j.url, quote=True)}\">{e(j.title)}</a>\n"
            + (f"{meta}\n" if meta else "")
            + f"<i>{e(j.reason)}</i> — {e(j.source)}"
            + ("\nℹ️ cek syarat buta warna di halaman lowongan" if j.colorblind == "belum_dicek" else "")
        )
    messages, cur = [], header
    for b in blocks:
        if len(cur) + len(b) + 2 > MAX_LEN:
            messages.append(cur)
            cur = ""
        cur += "\n" + b + "\n"
    messages.append(cur)
    return messages


def send_telegram(token: str, chat_id: str, messages: list[str]) -> None:
    for text in messages:
        r = requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": text, "parse_mode": "HTML",
                  "disable_web_page_preview": True},
            timeout=30,
        )
        if not r.ok:
            log.warning("Gagal kirim Telegram: %s %s", r.status_code, r.text[:200])
