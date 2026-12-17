from datetime import date

from loker import education, main
from loker.models import Job
from loker.store import Store

SET = {"filter_pendidikan": {"aktif": True, "minimal": "D3", "maksimal": "S1",
                             "tampilkan_jika_tidak_disebut": True}}
PROF = {"buta_warna": {"hindari_lowongan_bersyarat": True}}


def test_minimum_education():
    assert education.passes("Pendidikan minimal SMA/SMK sederajat") == (False, "SMA/SMK")
    assert education.passes("Minimal SMK/D3") == (False, "SMA/SMK/D3")
    assert education.passes("Min. D3/S1 Teknik Kimia") == (True, "D3/S1")
    assert education.passes("Bachelor's degree in Food Technology") == (True, "S1")
    assert education.passes("Diploma III Farmasi") == (True, "D3")
    assert education.passes("Master degree required")[0] is False
    assert education.passes("Pengalaman 2 tahun di bidang QA, dibutuhkan di Karawang") == (True, "")
    assert education.passes("tidak disebut", show_unknown=False) == (False, "")


def test_keep_job_filters_and_tags():
    s1 = Job("Staff Admin", description="Lulusan S1 semua jurusan")
    sma = Job("Operator", description="Min SMA/SMK")
    cb = Job("QC", description="S1 Kimia, tidak buta warna")
    unknown = Job("Supervisor", description="")
    assert main.keep_job(s1, SET, PROF) and s1.education == "S1"
    assert not main.keep_job(sma, SET, PROF)
    assert not main.keep_job(cb, SET, PROF)
    assert main.keep_job(unknown, SET, PROF) and unknown.education == ""
    off = {"filter_pendidikan": {"aktif": False}, "sembunyikan_syarat_buta_warna": False}
    assert main.keep_job(sma, off, PROF) and main.keep_job(cb, off, PROF)


def test_purge_store_removes_old_jobs(tmp_path):
    s = Store(tmp_path)
    s.add([Job("A", "X", description="Min SMA"), Job("B", "Y", description="Min D3")],
          today=date(2026, 12, 17))
    main.purge_store(s, SET, PROF)
    assert [j["title"] for j in s.jobs] == ["B"] and s.jobs[0]["found"] == "2026-12-17"
