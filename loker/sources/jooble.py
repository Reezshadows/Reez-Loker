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


FALLBACK_HOSTS = ["id.jooble.org", "jooble.org"]


def _search(session, host: str, api_key: str, body: dict, timeout: int) -> tuple[list[Job], str]:
    """Kembalikan (lowongan, keterangan) untuk satu pencarian di satu host."""
    try:
        r = session.post(API_URL.format(host=host, key=api_key), json=body, timeout=timeout)
    except requests.RequestException as e:
        return [], f"koneksi gagal: {e}"
    if r.status_code != 200:
        return [], f"HTTP {r.status_code}: {r.text[:150]!r}"
    try:
        data = r.json()
    except ValueError:
        return [], f"bukan JSON: {r.text[:150]!r}"
    return parse_response(data), f"totalCount={data.get('totalCount')}"


def fetch(api_key: str, searches: list[dict], session=None, timeout: int = 30,
          host: str = "jooble.org") -> list[Job]:
    """Cari di host yang diatur. Jika host itu kosong untuk semua pencarian pertama,
    coba host lain (key Jooble bisa terikat ke situs negara tertentu, mis. id.jooble.org)."""
    session = session or requests.Session()
    hosts = [host] + [h for h in FALLBACK_HOSTS if h != host]
    out: list[Job] = []
    active = host
    for i, s in enumerate(searches):
        body = {"keywords": s["keywords"], "location": s.get("location", ""), "page": 1}
        found, note = _search(session, active, api_key, body, timeout)
        if i == 0 and not found:
            for alt in hosts:
                if alt == active:
                    continue
                alt_found, alt_note = _search(session, alt, api_key, body, timeout)
                log.info("Jooble: %s kosong (%s); mencoba %s → %d (%s)",
                         active, note, alt, len(alt_found), alt_note)
                if alt_found:
                    active, found, note = alt, alt_found, alt_note
                    log.info("Jooble: memakai %s (ubah 'host' di settings.yaml agar permanen)", alt)
                    break
        log.info("Jooble[%s] '%s' @ '%s': %d lowongan (%s)",
                 active, body["keywords"], body["location"], len(found), note)
        out.extend(found)
    if searches and not out:
        _diagnose(session, active, api_key, timeout)
    return out


PROBES = [("quality assurance", ""), ("quality assurance", "Indonesia"),
          ("quality assurance", "Jakarta, Indonesia"), ("engineer", ""), ("lowongan", "")]


def _diagnose(session, host: str, api_key: str, timeout: int) -> None:
    """Semua pencarian kosong: coba beberapa kueri umum dan catat hasilnya di log,
    supaya ketahuan apakah masalahnya di lokasi, kata kunci, atau negara key."""
    for kw, loc in PROBES:
        found, note = _search(session, host, api_key, {"keywords": kw, "location": loc, "page": 1}, timeout)
        sample = f" contoh: {found[0].title!r} @ {found[0].location!r}" if found else ""
        log.info("Jooble diagnosa '%s' @ '%s': %d (%s)%s", kw, loc, len(found), note, sample)
