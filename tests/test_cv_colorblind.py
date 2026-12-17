import zipfile

from loker import cv, scoring
from loker.models import Job

PROFILE = {"target_roles": ["QA Engineer"], "skills": ["selenium"], "locations": ["Jakarta"],
           "buta_warna": {"hindari_lowongan_bersyarat": True}}
LONG = " Kami mencari kandidat yang teliti dan mampu bekerja dalam tim." * 4


def check(title, desc=LONG, profile=PROFILE):
    return scoring.colorblind_check(Job(title, "PT A", "Jakarta", description=desc), profile)


def test_detects_requirement_variants():
    assert check("QA Engineer", "Syarat: S1, tidak buta warna, jujur." + LONG) == "syarat"
    assert check("QA Engineer", "Requirements: not colour blind" + LONG) == "syarat"
    assert check("QA Engineer", "Lulus tes Ishihara" + LONG) == "syarat"
    assert check("QA Engineer", "Tidak Buta  Warna (parsial/total)" + LONG) == "syarat"


def test_allows_when_explicitly_accepted():
    assert check("QA Engineer", "Buta warna diperbolehkan." + LONG) == ""
    assert check("QA Engineer", "Kami menerima kandidat buta warna." + LONG) == ""


def test_risky_titles_and_short_descriptions():
    assert check("Analis Laboratorium") == "berisiko"
    assert check("Teknisi Listrik Gedung") == "berisiko"
    assert check("QA Engineer", desc="") == "belum_dicek"
    assert check("QA Engineer") == ""


def test_disabled_by_default():
    assert check("QA Engineer", "tidak buta warna" + LONG, profile={}) == ""


def test_score_jobs_applies_colorblind_rules(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    req = Job("QA Engineer", "PT A", "Jakarta", description="Wajib tidak buta warna." + LONG)
    risky = Job("QA Engineer Laboratorium", "PT B", "Jakarta", description="selenium" + LONG)
    ok = Job("QA Engineer", "PT C", "Jakarta", description="selenium" + LONG)
    scoring.score_jobs([req, risky, ok], PROFILE, "claude-haiku-5-5")
    assert req.score == 0 and "buta warna" in req.reason
    assert risky.colorblind == "berisiko" and risky.score == ok.score - 20
    assert "cek dulu" in risky.reason
    assert ok.colorblind == ""


def test_cv_txt_cleans_contacts(tmp_path):
    (tmp_path / "cv.txt").write_text(
        "Budi Santoso\nbudi.s@gmail.com | +62 812-3456-7890\n\n\nPengalaman: QA Engineer 2 tahun, Selenium")
    text = cv.load_cv(tmp_path)
    assert "gmail" not in text and "3456" not in text
    assert "[email]" in text and "[telepon]" in text and "Selenium" in text


def test_cv_docx(tmp_path):
    xml = ('<w:document><w:body><w:p><w:r><w:t>Pengalaman QA</w:t></w:r></w:p>'
           '<w:p><w:r><w:t>Skill: Postman</w:t></w:r></w:p></w:body></w:document>')
    with zipfile.ZipFile(tmp_path / "cv.docx", "w") as z:
        z.writestr("word/document.xml", xml)
    assert cv.load_cv(tmp_path) == "Pengalaman QA\nSkill: Postman"


def test_no_cv(tmp_path):
    assert cv.load_cv(tmp_path) == ""


def test_cv_sent_to_claude_in_cached_system(monkeypatch):
    import json
    import anthropic

    seen = {}

    class M:
        def create(self, **kw):
            seen.update(kw)
            block = type("B", (), {"type": "text", "text": json.dumps({"results": []})})()
            return type("R", (), {"stop_reason": "end_turn", "content": [block]})()

    class C:
        messages = M()
        beta = type("Beta", (), {"messages": M()})()

    monkeypatch.setattr(anthropic, "Anthropic", lambda: C())
    scoring.claude_score([Job("QA", "PT")], dict(PROFILE, cv="Pengalaman Selenium 3 tahun"),
                         "claude-haiku-5-5")
    sys_text = seen["system"][1]["text"]
    assert "CV KANDIDAT" in sys_text and "Selenium 3 tahun" in sys_text
    assert seen["system"][1]["cache_control"] == {"type": "ephemeral"}
    assert "buta warna" in seen["system"][0]["text"]


def test_cv_base64_txt_and_docx(tmp_path):
    import base64, io
    assert "Selenium" in cv.load_cv_base64(base64.b64encode(b"QA, Selenium, 0812 3456 7890").decode())
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("word/document.xml", "<w:p><w:t>Postman</w:t></w:p>")
    assert cv.load_cv_base64(base64.b64encode(buf.getvalue()).decode()) == "Postman"
    assert cv.load_cv_base64("bukan base64!!") == ""


def test_dashboard_writes_pwa_assets(tmp_path):
    from loker import dashboard
    import json
    dashboard.build([], tmp_path / "index.html")
    for f in ["manifest.webmanifest", "sw.js", "icon.svg", "icon-192.png", "icon-512.png", "robots.txt"]:
        assert (tmp_path / f).exists(), f
    assert json.loads((tmp_path / "manifest.webmanifest").read_text())["display"] == "standalone"


def test_dashboard_embeds_repo_and_stamp(tmp_path):
    from loker import dashboard
    page = dashboard.build([], tmp_path / "index.html", repo="a/b").read_text()
    assert 'const REPO = "a/b" ||' in page
    assert 'name="loker-updated" content="20' in page
    assert "api.github.com" in page and "btn-search" in page


def test_docx_entities_and_offsets(tmp_path):
    xml = ('<w:document><wp:posOffset>75844</wp:posOffset><w:p><w:t>QA &amp; QC</w:t></w:p>'
           '<w:p><w:t>linkedin.com/in/someone</w:t></w:p></w:document>')
    with zipfile.ZipFile(tmp_path / "cv.docx", "w") as z:
        z.writestr("word/document.xml", xml)
    assert cv.load_cv(tmp_path) == "QA & QC\n[linkedin]"
