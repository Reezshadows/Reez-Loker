import json
from datetime import date

from loker import dashboard, main, scoring
from loker.models import Job
from loker.notify import format_digest
from loker.store import Store

PROFILE = {
    "target_roles": ["QA Engineer"],
    "skills": ["selenium", "sql"],
    "locations": ["Jakarta"],
    "exclude_titles": ["sales"],
    "exclude_keywords": ["mlm"],
}


def test_keyword_score_ranks_relevant_higher():
    good = Job("QA Engineer", "PT A", "Jakarta", description="Pakai Selenium dan SQL")
    weak = Job("Backend Engineer", "PT B", "Surabaya")
    bad = Job("Sales Executive", "PT C", "Jakarta")
    gs, why = scoring.keyword_score(good, PROFILE)
    assert gs == 90 and "selenium" in why  # 50 posisi + 2×10 skill + 20 lokasi
    assert scoring.keyword_score(weak, PROFILE)[0] < 50
    assert scoring.keyword_score(bad, PROFILE)[0] == 0


def test_score_jobs_without_api_key_uses_keywords(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    jobs = [Job("QA Engineer", "PT A", "Jakarta"), Job("Staff MLM", "PT X", description="bisnis mlm")]
    scoring.score_jobs(jobs, PROFILE, "claude-opus-5-5")
    assert jobs[0].score > 0 and jobs[1].score == 0


def test_store_dedupes_across_sources_and_runs(tmp_path):
    s = Store(tmp_path)
    a = Job("QA Engineer", "PT A", url="https://linkedin.com/jobs/view/1", source="email/linkedin")
    b = Job("QA Engineer (Remote)", "PT A", url="https://jooble.org/x", source="jooble")
    new = s.filter_new([a, b])
    assert len(new) == 1
    s.add(new, today=date(2026, 12, 17))
    s.save()
    assert Store(tmp_path).filter_new([b]) == []


def test_store_drops_old(tmp_path):
    s = Store(tmp_path, keep_days=10)
    s.add([Job("Lama", "X")], today=date(2026, 11, 1))
    s.add([Job("Baru", "Y")], today=date(2026, 12, 17))
    assert [j["title"] for j in s.jobs] == ["Baru"]


def test_dashboard_escapes_script_injection(tmp_path):
    jobs = [dict(Job("</script><script>alert(1)</script>", "PT").to_dict(), found="2026-12-17")]
    out = dashboard.build(jobs, tmp_path / "index.html", "Budi <b>")
    page = out.read_text(encoding="utf-8")
    assert "</script><script>alert" not in page
    assert "Budi &lt;b&gt;" in page
    raw = page.split('type="application/json">')[1].split("</script>")[0]
    assert json.loads(raw)[0]["title"].startswith("</script>")


def test_digest_splits_long_messages():
    jobs = [Job(f"QA Engineer {i}", "PT A", "Jakarta", url="https://x/" + str(i),
                score=90, reason="cocok " * 20) for i in range(60)]
    msgs = format_digest(jobs, 100)
    assert len(msgs) > 1 and all(len(m) <= 4096 for m in msgs)


def test_jooble_searches_from_profile():
    s = main.jooble_searches({}, {"target_roles": ["QA", "Tester"], "locations": ["Jakarta", "remote"]})
    assert s == [{"keywords": "QA", "location": "Jakarta"}, {"keywords": "Tester", "location": "Jakarta"}]


def test_run_end_to_end_offline(tmp_path, monkeypatch):
    for k in ["GMAIL_ADDRESS", "JOOBLE_API_KEY", "ANTHROPIC_API_KEY", "TELEGRAM_BOT_TOKEN"]:
        monkeypatch.delenv(k, raising=False)
    cfg = tmp_path / "config"; cfg.mkdir()
    (cfg / "profile.yaml").write_text("nama: Tes\ntarget_roles: [QA Engineer]\nlocations: [Jakarta]\n")
    (cfg / "settings.yaml").write_text("telegram_channels: {enabled: true, channels: [x]}\n")
    monkeypatch.setattr(main.telegram_channels, "fetch",
                        lambda ch: [Job("QA Engineer", "PT A", "Jakarta", url="https://t.me/x/1")])
    new = main.run(config_dir=cfg, data_dir=tmp_path / "data", docs_dir=tmp_path / "docs")
    assert len(new) == 1 and new[0].score >= 70
    assert (tmp_path / "docs" / "index.html").exists()
    assert main.run(config_dir=cfg, data_dir=tmp_path / "data", docs_dir=tmp_path / "docs") == []


def test_claude_score_parses_results_and_falls_back(monkeypatch):
    import anthropic

    jobs = [Job("QA Engineer", "PT A", "Jakarta"), Job("Tester", "PT B", "Bandung")]
    calls = []

    class FakeMessages:
        def create(self, **kw):
            calls.append(kw)
            text = json.dumps({"results": [{"id": jobs[0].id, "score": 150, "reason": "sangat cocok"}]})
            block = type("B", (), {"type": "text", "text": text})()
            return type("R", (), {"stop_reason": "end_turn", "content": [block]})()

    class FakeClient:
        messages = FakeMessages()
        beta = type("Beta", (), {"messages": FakeMessages()})()

    monkeypatch.setattr(anthropic, "Anthropic", lambda: FakeClient())
    scoring.claude_score(jobs, PROFILE, "claude-opus-5-5")
    assert jobs[0].score == 100 and jobs[0].reason == "sangat cocok"  # dibatasi 0-100
    assert jobs[1].score is not None  # tidak dijawab Claude → skor kata kunci
    assert calls[0]["fallbacks"] == "default"

    calls.clear()
    scoring.claude_score(jobs, PROFILE, "claude-haiku-5-5")
    assert "fallbacks" not in calls[0]  # Haiku tidak mendukung server-side fallback


def test_profile_from_env_secret(tmp_path, monkeypatch):
    for k in ["GMAIL_ADDRESS", "JOOBLE_API_KEY", "ANTHROPIC_API_KEY", "TELEGRAM_BOT_TOKEN", "CV_BASE64"]:
        monkeypatch.delenv(k, raising=False)
    cfg = tmp_path / "config"; cfg.mkdir()
    (cfg / "settings.yaml").write_text("telegram_channels: {enabled: true, channels: [x]}\n")
    monkeypatch.setenv("PROFILE_YAML", "nama: Rahasia\ntarget_roles: [QA Engineer]\n")
    monkeypatch.setattr(main.telegram_channels, "fetch", lambda ch: [Job("QA Engineer", "PT A")])
    new = main.run(config_dir=cfg, data_dir=tmp_path / "d", docs_dir=tmp_path / "docs")
    assert new[0].score >= 50
    assert "Rahasia" in (tmp_path / "docs" / "index.html").read_text()


def test_rescore_when_profile_changes(tmp_path, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    s = Store(tmp_path)
    s.add([Job("Software QA Engineer", "PT T", "Jakarta", score=80, reason="lama")], today=date(2026, 12, 17))
    p1 = {"target_roles": ["QA Officer"], "exclude_titles": ["software"]}
    main.rescore_if_profile_changed(s, p1, tmp_path, "claude-haiku-5-5")
    assert s.jobs[0]["score"] == 0 and s.jobs[0]["found"] == "2026-12-17"
    s.jobs[0]["score"] = 99  # profil sama → tidak dinilai ulang
    main.rescore_if_profile_changed(s, p1, tmp_path, "claude-haiku-5-5")
    assert s.jobs[0]["score"] == 99
