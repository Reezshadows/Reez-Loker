from loker.sources import google_alerts, telegram_inbox

FEED = """<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
 <title>Google Alert - site:linkedin.com/posts hiring QA</title>
 <entry>
  <id>tag:google.com,2013:googlealerts/feed:1</id>
  <title type="html">Siti Rahma on LinkedIn: #&lt;b&gt;hiring&lt;/b&gt; QA Engineer Jakarta</title>
  <link href="https://www.google.com/url?rct=j&amp;sa=t&amp;url=https://www.linkedin.com/posts/siti-rahma_hiring-qa-activity-7123/&amp;ct=ga&amp;cd=x"/>
  <published>2026-12-16T09:00:00Z</published>
  <content type="html">Kami membuka posisi &lt;b&gt;QA Engineer&lt;/b&gt; di PT Contoh, kirim CV ke ...</content>
 </entry>
 <entry><title type="html"></title><link href="https://x"/></entry>
</feed>"""


def test_google_alerts_feed():
    jobs = google_alerts.parse_feed(FEED)
    assert len(jobs) == 1
    j = jobs[0]
    assert j.title == "#hiring QA Engineer Jakarta"
    assert j.url == "https://www.linkedin.com/posts/siti-rahma_hiring-qa-activity-7123/"
    assert j.source == "google-alert/linkedin-post"
    assert j.description.startswith("Dibagikan oleh Siti Rahma.")
    assert j.posted == "2026-12-16"


def test_google_alerts_bad_xml():
    assert google_alerts.parse_feed("<not xml") == []


def upd(text, chat=42, entities=None):
    return {"update_id": 1, "message": {"chat": {"id": chat}, "date": 1797500000, "text": text,
                                        "entities": entities or []}}


def test_inbox_shared_linkedin_post_with_text():
    text = ("We're hiring!\nPosisi: QA Engineer\nPerusahaan: PT Maju\nLokasi: Jakarta\n"
            "https://www.linkedin.com/posts/budi_hiring-activity-1?utm_source=share")
    j = telegram_inbox.update_to_job(upd(text), "42")
    assert (j.title, j.company, j.location) == ("QA Engineer", "PT Maju", "Jakarta")
    assert j.source == "dibagikan/linkedin-post"
    assert j.url.startswith("https://www.linkedin.com/posts/budi_hiring-activity-1")


def test_inbox_link_only_and_filters():
    j = telegram_inbox.update_to_job(upd("https://www.linkedin.com/feed/update/urn:li:activity:1/"), "42")
    assert "buka link" in j.title and j.source == "dibagikan/linkedin-post"
    assert telegram_inbox.update_to_job(upd("Loker QA", chat=999), "42") is None  # orang lain
    assert telegram_inbox.update_to_job(upd("/start"), "42") is None


def test_inbox_fetch(monkeypatch):
    class R:
        def raise_for_status(self): pass
        def json(self): return {"ok": True, "result": [upd("Posisi: Tester\nhttps://lnkd.in/abc")]}

    class S:
        def get(self, *a, **kw): return R()

    jobs = telegram_inbox.fetch("TOKEN", "42", session=S())
    assert len(jobs) == 1 and jobs[0].title == "Tester" and jobs[0].source == "dibagikan/lnkd.in"
