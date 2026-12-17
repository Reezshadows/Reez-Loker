"""Jalankan satu putaran: kumpulkan → buang duplikat → nilai → simpan → dashboard → notifikasi.

    python -m loker.main            # jalan normal
    python -m loker.main --dry-run  # tanpa simpan & tanpa kirim Telegram
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
from pathlib import Path

import yaml

from loker import dashboard
from loker.cv import load_cv, load_cv_base64
from loker import education
from loker.models import Job
from loker.notify import format_digest, send_telegram
from loker.scoring import colorblind_check, score_jobs
from loker.sources import gmail_alerts, google_alerts, jooble, telegram_channels, telegram_inbox
from loker.store import Store

log = logging.getLogger("loker")
ROOT = Path(__file__).resolve().parent.parent


def load_yaml(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def jooble_searches(settings: dict, profile: dict) -> list[dict]:
    explore = settings.get("eksplorasi") or {}
    extra = [{"keywords": k, "location": l}
             for l in explore.get("lokasi", []) for k in explore.get("kata_kunci", [])]
    if settings.get("searches") or extra:
        return list(settings.get("searches") or []) + extra
    locs = [l for l in profile.get("locations", []) if l.lower() != "remote"] or [""]
    return [{"keywords": r, "location": l} for r in profile.get("target_roles", []) for l in locs]


def collect(settings: dict, profile: dict) -> list[Job]:
    env = os.environ
    jobs: list[Job] = []

    g = settings.get("gmail", {})
    if g.get("enabled") and env.get("GMAIL_ADDRESS") and env.get("GMAIL_APP_PASSWORD"):
        try:
            jobs += gmail_alerts.fetch(env["GMAIL_ADDRESS"], env["GMAIL_APP_PASSWORD"],
                                       " ".join(g.get("query", "").split()))
        except Exception as e:  # login gagal, IMAP mati, dsb. — sumber lain tetap jalan
            log.warning("Gmail gagal: %s", e)
    elif g.get("enabled"):
        log.info("Gmail dilewati (GMAIL_ADDRESS / GMAIL_APP_PASSWORD belum diisi)")

    j = settings.get("jooble", {})
    if j.get("enabled") and env.get("JOOBLE_API_KEY"):
        jobs += jooble.fetch(env["JOOBLE_API_KEY"], jooble_searches(j, profile),
                            host=j.get("host", "jooble.org"))
    elif j.get("enabled"):
        log.info("Jooble dilewati (JOOBLE_API_KEY belum diisi)")

    t = settings.get("telegram_channels", {})
    if t.get("enabled") and t.get("channels"):
        jobs += telegram_channels.fetch(t["channels"])

    ga = settings.get("google_alerts", {})
    if ga.get("enabled") and ga.get("feeds"):
        jobs += google_alerts.fetch(ga["feeds"])

    inbox = settings.get("telegram_inbox", {})
    if inbox.get("enabled") and env.get("TELEGRAM_BOT_TOKEN") and env.get("TELEGRAM_CHAT_ID"):
        jobs += telegram_inbox.fetch(env["TELEGRAM_BOT_TOKEN"], env["TELEGRAM_CHAT_ID"])

    log.info("Total terkumpul: %d lowongan", len(jobs))
    return jobs


EDU_LEVEL = {"SMA": 1.0, "SMK": 1.0, "D1": 1.5, "D2": 1.5, "D3": 2.0, "D4": 3.0, "S1": 3.0,
             "S2": 4.0, "S3": 5.0}


def keep_job(job: Job, settings: dict, profile: dict) -> bool:
    """Filter keras (lowongan disembunyikan, bukan sekadar skor rendah)."""
    text = f"{job.title}\n{job.description}"
    edu = settings.get("filter_pendidikan") or {}
    ok, job.education = education.passes(
        text,
        EDU_LEVEL.get(str(edu.get("minimal", "D3")).upper(), 2.0),
        EDU_LEVEL.get(str(edu.get("maksimal", "S1")).upper(), 3.0),
        edu.get("tampilkan_jika_tidak_disebut", True),
    )
    if edu.get("aktif", True) and not ok:
        return False
    if settings.get("sembunyikan_syarat_buta_warna", True) and colorblind_check(job, profile) == "syarat":
        return False
    return True


def apply_filters(jobs: list[Job], settings: dict, profile: dict) -> list[Job]:
    kept = [j for j in jobs if keep_job(j, settings, profile)]
    if len(kept) != len(jobs):
        log.info("Filter pendidikan/buta warna: %d dari %d disembunyikan", len(jobs) - len(kept), len(jobs))
    return kept


def purge_store(store: Store, settings: dict, profile: dict) -> None:
    """Terapkan filter juga ke lowongan lama (mis. setelah pengaturan filter diubah)."""
    found = {d["id"]: d.get("found") for d in store.jobs}
    kept = apply_filters([Job.from_dict(d) for d in store.jobs], settings, profile)
    store.jobs = [dict(j.to_dict(), found=found.get(j.id)) for j in kept]


def profile_hash(profile: dict) -> str:
    return hashlib.sha1(json.dumps(profile, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def rescore_if_profile_changed(store: Store, profile: dict, data_dir: Path, model: str) -> None:
    """Profil/CV berubah → nilai ulang semua lowongan yang tersimpan, supaya skornya
    selalu mengikuti profil terbaru."""
    meta_path = Path(data_dir) / "meta.json"
    meta = json.loads(meta_path.read_text()) if meta_path.exists() else {}
    h = profile_hash(profile)
    if meta.get("profile_hash") == h:
        return
    if store.jobs:
        log.info("Profil berubah: menilai ulang %d lowongan tersimpan", len(store.jobs))
        jobs = [Job.from_dict(d) for d in store.jobs]
        score_jobs(jobs, profile, model)
        found = {d["id"]: d.get("found") for d in store.jobs}
        store.jobs = [dict(j.to_dict(), found=found.get(j.id)) for j in jobs]
        store.jobs.sort(key=lambda j: (j.get("found") or "", j.get("score") or 0), reverse=True)
    meta["profile_hash"] = h
    meta_path.write_text(json.dumps(meta, indent=1))


def run(dry_run: bool = False, config_dir: Path = ROOT / "config",
        data_dir: Path = ROOT / "data", docs_dir: Path = ROOT / "docs") -> list[Job]:
    # Repo public? Simpan profil & CV di GitHub Secrets (PROFILE_YAML, CV_BASE64), bukan file.
    if os.environ.get("PROFILE_YAML"):
        profile = yaml.safe_load(os.environ["PROFILE_YAML"]) or {}
    else:
        profile = load_yaml(config_dir / "profile.yaml")
    cv_text = (load_cv_base64(os.environ["CV_BASE64"]) if os.environ.get("CV_BASE64")
               else load_cv(config_dir))
    if cv_text:
        profile["cv"] = cv_text
    settings = load_yaml(config_dir / "settings.yaml")
    store = Store(data_dir, keep_days=settings.get("keep_days", 45))

    model = settings.get("claude_model", "claude-opus-5-5")
    if not dry_run:
        rescore_if_profile_changed(store, profile, data_dir, model)

    if not dry_run:
        purge_store(store, settings, profile)

    new = store.filter_new(collect(settings, profile))
    log.info("Lowongan baru (belum pernah dilihat): %d", len(new))
    # Yang tersaring tetap dicatat sebagai "sudah dilihat" supaya tidak diproses ulang.
    hidden = [j for j in new if not keep_job(j, settings, profile)]
    new = [j for j in new if j not in hidden]
    if hidden:
        log.info("Filter pendidikan/buta warna: %d lowongan baru disembunyikan", len(hidden))
    score_jobs(new, profile, model)
    new.sort(key=lambda j: j.score or 0, reverse=True)

    threshold = settings.get("min_score_notify", 70)
    good = [j for j in new if (j.score or 0) >= threshold]
    for j in good[:10]:
        log.info("  %3d  %s — %s", j.score, j.title, j.company)

    if dry_run:
        log.info("Dry run: tidak menyimpan dan tidak mengirim Telegram")
        return new

    store.add(new)
    store.mark_seen(hidden)
    store.save()
    dashboard.build(store.jobs, docs_dir / "index.html", profile.get("nama", ""),
                    keep_days=settings.get("keep_days", 45),
                    repo=os.environ.get("GITHUB_REPOSITORY", ""))

    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    # Workflow jalan beberapa kali sehari: kirim hanya jika ada lowongan cocok yang baru.
    if token and chat and good:
        send_telegram(token, chat, format_digest(good[:25], len(new)))
    return new


def main() -> None:
    ap = argparse.ArgumentParser(description="Pencari lowongan kerja pribadi")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    run(dry_run=args.dry_run)


if __name__ == "__main__":
    main()
