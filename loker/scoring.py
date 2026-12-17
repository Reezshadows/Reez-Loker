"""Penilaian kecocokan lowongan dengan profil.

- keyword_score: gratis, berbasis kata kunci (selalu tersedia).
- claude_score : lebih pintar (membaca konteks), aktif hanya jika ANTHROPIC_API_KEY diisi.
"""
from __future__ import annotations

import json
import logging
import os
import re

from loker.models import Job, normalize

log = logging.getLogger(__name__)


def _has(text: str, term: str) -> bool:
    return f" {normalize(term)} " in f" {text} "


def is_excluded(job: Job, profile: dict) -> bool:
    text = normalize(f"{job.title} {job.description}")
    title = normalize(job.title)
    if any(_has(title, t) for t in profile.get("exclude_titles", [])):
        return True
    return any(_has(text, t) for t in profile.get("exclude_keywords", []))


# --- Syarat buta warna -------------------------------------------------------
CB_REQUIRED = re.compile(
    r"buta\s*warna|colou?r[\s-]*blind|colou?r\s*vision|ishihara|penglihatan\s*warna", re.I)
CB_ALLOWED = re.compile(
    r"(boleh|diperbolehkan|menerima|terbuka untuk|tidak masalah)[^.\n]{0,25}buta\s*warna"
    r"|buta\s*warna[^.\n]{0,15}(boleh|diperbolehkan|dipersilakan|tidak masalah)", re.I)
DEFAULT_RISKY = [
    "analis laboratorium", "laboratorium", "analis kimia", "kimia", "chemist", "farmasi",
    "apoteker", "perawat", "bidan", "dokter", "teknisi listrik", "electrician", "elektrik",
    "desainer grafis", "graphic designer", "pilot", "masinis", "driver", "sopir", "pengemudi",
    "quality control", "qc", "teknisi", "polisi", "tni", "cpns", "printing", "percetakan",
]


def cb_settings(profile: dict) -> dict:
    cfg = profile.get("buta_warna") or {}
    return {"aktif": bool(cfg.get("hindari_lowongan_bersyarat", False)),
            "berisiko": cfg.get("posisi_berisiko") or DEFAULT_RISKY}


def colorblind_check(job: Job, profile: dict) -> str:
    """'syarat' = tertulis wajib tidak buta warna; 'berisiko' = posisi yang sering
    mensyaratkannya; 'belum_dicek' = deskripsi terlalu pendek untuk dipastikan; '' = aman."""
    cfg = cb_settings(profile)
    if not cfg["aktif"]:
        return ""
    text = f"{job.title}\n{job.description}"
    if CB_REQUIRED.search(text) and not CB_ALLOWED.search(text):
        return "syarat"
    if any(_has(normalize(job.title), t) for t in cfg["berisiko"]):
        return "berisiko"
    if len(job.description) < 150:
        return "belum_dicek"
    return ""


CB_REASON = {
    "syarat": "Mensyaratkan tidak buta warna",
    "berisiko": "posisi ini sering mensyaratkan tidak buta warna, cek dulu",
}


def keyword_score(job: Job, profile: dict) -> tuple[int, str]:
    if is_excluded(job, profile):
        return 0, "mengandung kata yang dihindari"
    title = normalize(job.title)
    text = normalize(f"{job.title} {job.description}")
    loc = normalize(job.location + " " + job.description[:300])
    score, why = 0, []

    roles = [r for r in profile.get("target_roles", []) if _has(title, r)]
    if roles:
        score += 50
        why.append(f"posisi cocok ({roles[0]})")
    else:
        words = {w for r in profile.get("target_roles", []) for w in normalize(r).split() if len(w) > 2}
        hit = [w for w in words if _has(title, w)]
        if hit:
            score += 25
            why.append(f"judul mirip ({', '.join(sorted(hit)[:3])})")

    skills = [s for s in profile.get("skills", []) if _has(text, s)]
    if skills:
        score += min(30, 10 * len(skills))
        why.append("skill: " + ", ".join(skills[:4]))

    locs = profile.get("locations", [])
    if not locs or any(_has(loc, l) for l in locs):
        score += 20
        if locs:
            why.append("lokasi sesuai")
    return min(score, 100), "; ".join(why) or "sedikit kecocokan"


SCHEMA = {
    "type": "object",
    "properties": {
        "results": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "score": {"type": "integer"},
                    "reason": {"type": "string"},
                },
                "required": ["id", "score", "reason"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["results"],
    "additionalProperties": False,
}

# Model yang mendukung server-side fallback (Haiku tidak).
FALLBACK_MODELS = ("claude-opus-5", "claude-sonnet-5-5", "claude-fable-5")

CB_INSTRUCTION = (
    " PENTING: kandidat buta warna. Jika lowongan mensyaratkan tidak buta warna / penglihatan "
    "warna normal, beri skor 0. Jika posisinya biasanya mensyaratkan penglihatan warna normal "
    "(mis. analis lab, teknisi listrik, desainer grafis, pengemudi, QC produksi) walau tidak "
    "tertulis, turunkan skor dan sebutkan di alasan."
)
CV_INSTRUCTION = (
    " Profil berisi CV kandidat: jadikan CV acuan utama untuk skill, pengalaman, dan tingkat "
    "senioritas."
)

SYSTEM = (
    "Kamu membantu pencari kerja di Indonesia menilai lowongan. Untuk setiap lowongan, beri "
    "skor 0-100 seberapa cocok dengan profil kandidat (posisi, skill, pengalaman, lokasi, gaji, "
    "hal yang dihindari) dan alasan singkat dalam Bahasa Indonesia (maks 20 kata). "
    "Skor 80+ = sangat cocok, 60-79 = layak dicoba, <40 = tidak relevan. "
    "Jangan menebak gaji jika tidak tertulis. Kembalikan hasil untuk setiap id."
)


def claude_score(jobs: list[Job], profile: dict, model: str, batch: int = 20) -> None:
    """Isi job.score/job.reason memakai Claude. Gagal → fallback ke keyword_score."""
    import anthropic

    client = anthropic.Anthropic()
    profile = dict(profile)
    cv = profile.pop("cv", "")
    profile_text = "PROFIL KANDIDAT:\n" + json.dumps(profile, ensure_ascii=False, indent=1)
    if cv:
        profile_text += "\n\nCV KANDIDAT:\n" + cv
    instructions = SYSTEM + (CB_INSTRUCTION if cb_settings(profile)["aktif"] else "") \
        + (CV_INSTRUCTION if cv else "")
    # Profil + CV sama untuk semua batch → di-cache supaya batch berikutnya lebih murah.
    system = [{"type": "text", "text": instructions},
              {"type": "text", "text": profile_text, "cache_control": {"type": "ephemeral"}}]
    for i in range(0, len(jobs), batch):
        chunk = jobs[i:i + batch]
        listing = [
            {"id": j.id, "judul": j.title, "perusahaan": j.company, "lokasi": j.location,
             "gaji": j.salary, "deskripsi": j.description[:800], "sumber": j.source}
            for j in chunk
        ]
        try:
            kwargs = dict(
                model=model,
                max_tokens=16000,
                system=system,
                output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}},
                messages=[{"role": "user", "content":
                           "LOWONGAN:\n" + json.dumps(listing, ensure_ascii=False)}],
            )
            if model.startswith(FALLBACK_MODELS):
                # Jika model menolak (refusal), API otomatis mencoba model cadangan.
                resp = client.beta.messages.create(
                    betas=["server-side-fallback-2026-07-01"], fallbacks="default", **kwargs)
            else:
                resp = client.messages.create(**kwargs)
            if resp.stop_reason in ("refusal", "max_tokens"):
                raise ValueError(f"stop_reason={resp.stop_reason}")
            text = next(b.text for b in resp.content if b.type == "text")
            results = {r["id"]: r for r in json.loads(text)["results"]}
        except (anthropic.RateLimitError, anthropic.APIStatusError,
                anthropic.APIConnectionError, ValueError, StopIteration, KeyError) as e:
            log.warning("Claude gagal menilai batch (%s); pakai skor kata kunci", e)
            results = {}
        for j in chunk:
            r = results.get(j.id)
            if r:
                j.score, j.reason = max(0, min(100, int(r["score"]))), r["reason"]
            else:
                j.score, j.reason = keyword_score(j, profile)


def score_jobs(jobs: list[Job], profile: dict, model: str) -> None:
    # Lowongan yang jelas dihindari tidak perlu dikirim ke Claude (hemat biaya).
    keep = []
    for j in jobs:
        j.colorblind = colorblind_check(j, profile)
        if j.colorblind == "syarat":
            j.score, j.reason = 0, CB_REASON["syarat"]
        elif is_excluded(j, profile):
            j.score, j.reason = 0, "mengandung kata yang dihindari"
        else:
            keep.append(j)
    if keep and os.environ.get("ANTHROPIC_API_KEY"):
        log.info("Menilai %d lowongan dengan Claude (%s)", len(keep), model)
        claude_score(keep, profile, model)
    else:
        for j in keep:
            j.score, j.reason = keyword_score(j, profile)
            if j.colorblind == "berisiko":  # Claude sudah menimbang ini sendiri
                j.score = max(0, j.score - 20)
    for j in keep:
        if j.colorblind == "berisiko" and CB_REASON["berisiko"] not in j.reason:
            j.reason = f"{j.reason} · {CB_REASON['berisiko']}"
