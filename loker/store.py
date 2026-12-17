"""Penyimpanan sederhana berbasis JSON (di-commit balik oleh GitHub Actions)."""
from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

from loker.models import Job


class Store:
    def __init__(self, data_dir: str | Path = "data", keep_days: int = 45):
        self.dir = Path(data_dir)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.seen_path = self.dir / "seen.json"
        self.jobs_path = self.dir / "jobs.json"
        self.keep_days = keep_days
        self.seen: dict[str, str] = self._load(self.seen_path, {})
        self.jobs: list[dict] = self._load(self.jobs_path, [])

    @staticmethod
    def _load(path: Path, default):
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
        return default

    def filter_new(self, jobs: list[Job]) -> list[Job]:
        """Buang duplikat (dalam batch ini dan yang sudah pernah dilihat)."""
        out, ids = [], set()
        for j in jobs:
            if j.id in self.seen or j.id in ids:
                continue
            ids.add(j.id)
            out.append(j)
        return out

    def add(self, jobs: list[Job], today: date | None = None) -> None:
        today_s = (today or date.today()).isoformat()
        for j in jobs:
            self.seen[j.id] = today_s
            self.jobs.append(dict(j.to_dict(), found=today_s))
        cutoff = ((today or date.today()) - timedelta(days=self.keep_days)).isoformat()
        self.seen = {k: v for k, v in self.seen.items() if v >= cutoff}
        self.jobs = [j for j in self.jobs if j.get("found", today_s) >= cutoff]
        self.jobs.sort(key=lambda j: (j.get("found", ""), j.get("score") or 0), reverse=True)

    def mark_seen(self, jobs: list[Job], today: date | None = None) -> None:
        today_s = (today or date.today()).isoformat()
        for j in jobs:
            self.seen[j.id] = today_s

    def save(self) -> None:
        self.seen_path.write_text(json.dumps(self.seen, indent=1), encoding="utf-8")
        self.jobs_path.write_text(json.dumps(self.jobs, ensure_ascii=False, indent=1), encoding="utf-8")
