from datetime import datetime, timezone

from loker.sources import gmail_alerts, jooble, telegram_channels

LINKEDIN_ALERT = """
<html><head><style>.x{}</style></head><body>
<a href="https://www.linkedin.com/comm/jobs/view/4012345678/?trackingId=abc">QA Engineer</a>
<p>PT Maju Jaya</p><p>Jakarta, Indonesia</p>
<a href="https://www.linkedin.com/comm/jobs/view/4012345678/?trk=2">View job</a>
<a href="https://www.linkedin.com/comm/jobs/view/4099999999/">Software Tester</a>
<p>Startup Hebat</p><p>Remote</p>
<a href="https://www.linkedin.com/help">Bantuan</a>
</body></html>
"""


def test_gmail_parses_linkedin_alert_and_dedupes_links():
    jobs = gmail_alerts.parse_alert_html(LINKEDIN_ALERT)
    assert [j.title for j in jobs] == ["QA Engineer", "Software Tester"]
    assert jobs[0].company == "PT Maju Jaya"
    assert jobs[0].location == "Jakarta, Indonesia"
    assert jobs[1].source == "email/linkedin"


def test_gmail_detects_sites():
    assert gmail_alerts.detect_site("https://id.jobstreet.com/id/job/81234567?x=1") == "jobstreet"
    assert gmail_alerts.detect_site("https://glints.com/id/opportunities/jobs/qa/abc") == "glints"
    assert gmail_alerts.detect_site("https://example.com/job/1") is None


def test_jooble_parse():
    data = {"jobs": [
        {"title": "<b>QA</b> Engineer", "company": "PT A", "location": "Jakarta",
         "link": "https://jooble.org/desc/1", "snippet": "Selenium &amp; SQL",
         "salary": "", "source": "jobstreet.co.id", "updated": "2026-12-16T10:00:00"},
        {"title": "", "link": "x"},
    ]}
    jobs = jooble.parse_response(data)
    assert len(jobs) == 1
    assert jobs[0].title == "QA Engineer"
    assert jobs[0].description == "Selenium & SQL"
    assert jobs[0].source == "jooble/jobstreet.co.id"
    assert jobs[0].posted == "2026-12-16"


TG_PAGE = """
<div class="tgme_widget_message_wrap"><div class="tgme_widget_message" data-post="lokerjkt/101">
 <div class="tgme_widget_message_text js-message_text" dir="auto">📌 LOWONGAN KERJA<br/>Posisi: QA Engineer<br/>Perusahaan: PT Sinar &amp; Co<br/>Lokasi: Jakarta Selatan</div>
 <time datetime="2026-12-17T02:00:00+00:00" class="time">09:00</time></div></div>
<div class="tgme_widget_message_wrap"><div class="tgme_widget_message" data-post="lokerjkt/102">
 <div class="tgme_widget_message_text" dir="auto">Selamat pagi semua!</div>
 <time datetime="2026-12-17T03:00:00+00:00">10:00</time></div></div>
<div class="tgme_widget_message_wrap"><div class="tgme_widget_message" data-post="lokerjkt/50">
 <div class="tgme_widget_message_text" dir="auto">Loker lama<br/>Posisi: Admin</div>
 <time datetime="2026-11-01T03:00:00+00:00">10:00</time></div></div>
"""


def test_telegram_preview_parse():
    since = datetime(2026, 12, 16, tzinfo=timezone.utc)
    jobs = telegram_channels.parse_preview(TG_PAGE, "lokerjkt", since)
    assert len(jobs) == 1  # sapaan dilewati, pesan lama dilewati
    j = jobs[0]
    assert j.title == "QA Engineer"
    assert j.company == "PT Sinar & Co"
    assert j.location == "Jakarta Selatan"
    assert j.url == "https://t.me/lokerjkt/101"
    assert j.posted == "2026-12-17"
