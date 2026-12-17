"""Bangun dashboard statis (docs/index.html) dari data lowongan.

Data disematkan langsung ke HTML, jadi halaman bisa dibuka tanpa server
(GitHub Pages atau dobel-klik file-nya). Status lamaran disimpan di browser (localStorage).
"""
from __future__ import annotations

import html
import json
from datetime import datetime, timezone, timedelta
from pathlib import Path

WIB = timezone(timedelta(hours=7))
BULAN = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]

TEMPLATE = """<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Lowongan untuk __NAME__</title>
<style>
  :root { --bg:#f6f7f9; --card:#fff; --ink:#1d2330; --muted:#667085; --line:#e4e7ec;
          --hi:#12805c; --mid:#b26b00; --lo:#98a2b3; --accent:#2f5bea; }
  @media (prefers-color-scheme: dark) {
    :root { --bg:#101318; --card:#181c23; --ink:#e7eaf0; --muted:#98a2b3; --line:#2a303b;
            --hi:#3ccf91; --mid:#f0b54a; --lo:#667085; --accent:#7b9bff; }
  }
  * { box-sizing:border-box; }
  body { margin:0; font:15px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;
         background:var(--bg); color:var(--ink); }
  header { padding:20px 16px 8px; max-width:960px; margin:auto; }
  h1 { margin:0; font-size:22px; }
  .sub { color:var(--muted); font-size:13px; }
  .controls { position:sticky; top:0; z-index:2; background:var(--bg); padding:10px 16px;
              max-width:960px; margin:auto; display:flex; flex-wrap:wrap; gap:8px;
              border-bottom:1px solid var(--line); }
  input, select { font:inherit; padding:7px 10px; border:1px solid var(--line); border-radius:8px;
                  background:var(--card); color:var(--ink); }
  input[type=search] { flex:1 1 220px; }
  .tabs { display:flex; gap:4px; flex-wrap:wrap; }
  .tabs button { font:inherit; font-size:13px; padding:6px 10px; border-radius:999px; cursor:pointer;
                 border:1px solid var(--line); background:var(--card); color:var(--ink); }
  .tabs button.on { background:var(--accent); border-color:var(--accent); color:#fff; }
  main { max-width:960px; margin:auto; padding:12px 16px 40px; }
  .job { background:var(--card); border:1px solid var(--line); border-radius:12px; padding:14px;
         margin-bottom:10px; display:grid; grid-template-columns:54px 1fr; gap:12px; }
  .score { font-weight:700; font-size:20px; text-align:center; border-radius:10px; padding:8px 0;
           border:2px solid currentColor; height:fit-content; }
  .s-hi { color:var(--hi); } .s-mid { color:var(--mid); } .s-lo { color:var(--lo); }
  .title { font-weight:600; font-size:16px; color:var(--ink); text-decoration:none; }
  .title:hover { text-decoration:underline; }
  .meta { color:var(--muted); font-size:13px; }
  .reason { font-size:13px; margin-top:4px; }
  .row { display:flex; gap:8px; align-items:center; flex-wrap:wrap; margin-top:8px; }
  .tag { font-size:12px; padding:2px 8px; border-radius:999px; background:var(--bg);
         border:1px solid var(--line); color:var(--muted); }
  .tag.warn { color:var(--mid); border-color:var(--mid); }
  .empty { color:var(--muted); text-align:center; padding:40px 0; }
  .stats { color:var(--muted); font-size:13px; margin-bottom:8px; }
</style>
</head>
<body>
<header>
  <h1>Lowongan untuk __NAME__</h1>
  <div class="sub">Diperbarui __UPDATED__ · __TOTAL__ lowongan dalam __DAYS__ hari terakhir</div>
</header>
<div class="controls">
  <input type="search" id="q" placeholder="Cari judul, perusahaan, lokasi…">
  <select id="min" aria-label="Skor minimal">
    <option value="0">Semua skor</option>
    <option value="40">Skor ≥ 40</option>
    <option value="60" selected>Skor ≥ 60</option>
    <option value="80">Skor ≥ 80</option>
  </select>
  <select id="src" aria-label="Sumber"><option value="">Semua sumber</option></select>
  <div class="tabs" id="tabs"></div>
</div>
<main>
  <div class="stats" id="stats"></div>
  <div id="list"></div>
</main>
<script id="data" type="application/json">__DATA__</script>
<script>
const JOBS = JSON.parse(document.getElementById("data").textContent);
const STATUSES = [["baru","Baru"],["simpan","Disimpan"],["lamar","Dilamar"],
                  ["interview","Interview"],["tolak","Ditolak / lewati"]];
const KEY = "loker-status-v1";
const CB = {syarat: ["🚫 syarat tidak buta warna", "warn"],
            berisiko: ["⚠️ cek syarat buta warna", "warn"],
            belum_dicek: ["ℹ️ syarat buta warna belum terlihat", ""]};
let status = JSON.parse(localStorage.getItem(KEY) || "{}");
let tab = "baru";

const $ = (id) => document.getElementById(id);
const el = (tag, cls, text) => { const e = document.createElement(tag);
  if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
const safeUrl = (u) => /^https?:\\/\\//i.test(u || "") ? u : "#";
const srcName = (s) => (s || "").split("/")[0];

[...new Set(JOBS.map(j => srcName(j.source)))].sort().forEach(s => {
  const o = el("option", null, s); o.value = s; $("src").appendChild(o); });

function renderTabs() {
  const t = $("tabs"); t.innerHTML = "";
  STATUSES.forEach(([k, label]) => {
    const n = JOBS.filter(j => (status[j.id] || "baru") === k).length;
    const b = el("button", k === tab ? "on" : "", `${label} (${n})`);
    b.onclick = () => { tab = k; render(); };
    t.appendChild(b);
  });
}

function card(j) {
  const s = j.score ?? 0;
  const c = el("div", "job");
  c.appendChild(el("div", "score " + (s >= 75 ? "s-hi" : s >= 50 ? "s-mid" : "s-lo"), s));
  const body = el("div");
  const a = el("a", "title", j.title); a.href = safeUrl(j.url); a.target = "_blank"; a.rel = "noopener";
  body.appendChild(a);
  body.appendChild(el("div", "meta", [j.company, j.location, j.salary].filter(Boolean).join(" · ")));
  if (j.reason) body.appendChild(el("div", "reason", j.reason));
  const row = el("div", "row");
  if (CB[j.colorblind]) row.appendChild(el("span", "tag " + CB[j.colorblind][1], CB[j.colorblind][0]));
  row.appendChild(el("span", "tag", j.source));
  row.appendChild(el("span", "tag", "ditemukan " + (j.found || "")));
  const sel = el("select"); sel.setAttribute("aria-label", "Status lamaran");
  STATUSES.forEach(([k, label]) => { const o = el("option", null, label); o.value = k; sel.appendChild(o); });
  sel.value = status[j.id] || "baru";
  sel.onchange = () => { status[j.id] = sel.value; localStorage.setItem(KEY, JSON.stringify(status)); render(); };
  row.appendChild(sel);
  body.appendChild(row);
  c.appendChild(body);
  return c;
}

function render() {
  renderTabs();
  const q = $("q").value.trim().toLowerCase();
  const min = +$("min").value, src = $("src").value;
  const rows = JOBS.filter(j => (status[j.id] || "baru") === tab)
    .filter(j => tab !== "baru" || (j.score ?? 0) >= min)
    .filter(j => !src || srcName(j.source) === src)
    .filter(j => !q || [j.title, j.company, j.location].join(" ").toLowerCase().includes(q))
    .sort((a, b) => (b.score ?? 0) - (a.score ?? 0) || (b.found || "").localeCompare(a.found || ""));
  $("stats").textContent = `${rows.length} lowongan ditampilkan`;
  const list = $("list"); list.innerHTML = "";
  if (!rows.length) list.appendChild(el("div", "empty", "Belum ada lowongan di sini."));
  rows.forEach(j => list.appendChild(card(j)));
}
["q", "min", "src"].forEach(id => $(id).addEventListener("input", render));
render();
</script>
</body>
</html>
"""


def build(jobs: list[dict], out_path: str | Path, name: str = "", keep_days: int = 45,
          now: datetime | None = None) -> Path:
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    now = (now or datetime.now(WIB)).astimezone(WIB)
    # "</" di-escape supaya isi lowongan tidak bisa menutup tag <script>.
    data = json.dumps(jobs, ensure_ascii=False).replace("</", "<\\/")
    page = (TEMPLATE
            .replace("__NAME__", html.escape(name or "saya"))
            .replace("__UPDATED__", f"{now.day} {BULAN[now.month - 1]} {now:%Y %H:%M} WIB")
            .replace("__TOTAL__", str(len(jobs)))
            .replace("__DAYS__", str(keep_days))
            .replace("__DATA__", data))
    out.write_text(page, encoding="utf-8")
    return out
