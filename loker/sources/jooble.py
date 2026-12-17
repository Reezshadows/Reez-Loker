"""Sumber: Jooble API (gratis, daftar key di https://jooble.org/api/about)."""
from __future__ import annotations

import logging

import requests

from loker.models import Job, strip_html

log = logging.getLogger(__name__)
API_URL = "https://{host}/api/{key}"


def parse_response(data: dict) -> list[Job]:
    jobs = []
    for j in data.get("jobs", []):
        title = strip_html(j.get("title", ""))
        if not title:
            continue
        jobs.append(Job(
            title=title,
            company=(j.get("company") or "").strip(),
            location=(j.get("location") or "").strip(),
            url=j.get("link", ""),
            source="jooble" + (f"/{j['source']}" if j.get("source") else ""),
            description=strip_html(j.get("snippet", ""))[:1500],
            salary=(j.get("salary") or "").strip(),
            posted=(j.get("updated") or "")[:10],
        ))
    return jobs


def fetch(api_key: str, searches: list[dict], session=None, timeout: int = 30,
          host: str = "jooble.org") -> list[Job]:
    session = session or requests.Session()
    out: list[Job] = []
    for s in searches:
        body = {"keywords": s["keywords"], "location": s.get("location", ""), "page": 1}
        try:
            r = session.post(API_URL.format(host=host, key=api_key), json=body, timeout=timeout)
            r.raise_for_status()
            found = parse_response(r.json())
            log.info("Jooble '%s' @ '%s': %d lowongan", body["keywords"], body["location"], len(found))
            out.extend(found)
        except (requests.RequestException, ValueError) as e:
            log.warning("Jooble gagal untuk %s: %s", body, e)
    return out
