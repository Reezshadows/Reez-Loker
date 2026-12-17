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
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="robots" content="noindex, nofollow">
<meta http-equiv="Content-Security-Policy" content="default-src 'self'; script-src 'unsafe-inline' 'self'; style-src 'unsafe-inline'; img-src 'self' data:; connect-src 'self' https://api.github.com">
<meta name="loker-updated" content="__STAMP__">
<meta name="theme-color" content="#2f5bea">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="Loker">
<link rel="manifest" href="manifest.webmanifest">
<link rel="icon" href="icon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="icon-192.png">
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
  @media (max-width: 600px) {
    header { padding:14px 12px 4px; } h1 { font-size:19px; }
    .controls { position:static; padding:8px 12px; }
    .controls select { flex:1 1 30%; min-width:0; }
    .tabs { flex-wrap:nowrap; overflow-x:auto; width:100%; scrollbar-width:none; }
    .tabs button { white-space:nowrap; flex:0 0 auto; }
    main { padding:10px 12px 40px; }
    .job { grid-template-columns:44px 1fr; gap:10px; padding:12px; }
    .score { font-size:17px; padding:6px 0; }
  }
  .actions { display:flex; gap:8px; flex-wrap:wrap; margin-top:10px; }
  button.primary, .actions button, .setup button { font:inherit; font-size:14px; padding:8px 12px;
    border-radius:8px; border:1px solid var(--line); background:var(--card); color:var(--ink); cursor:pointer; }
  button.primary { background:var(--accent); border-color:var(--accent); color:#fff; }
  button:disabled { opacity:.6; cursor:default; }
  #refresh-status { margin-top:6px; }
  .setup { margin-top:10px; padding:12px; border:1px solid var(--line); border-radius:10px;
           background:var(--card); font-size:14px; }
  .setup ol { padding-left:20px; margin:8px 0; }
  .setup input { width:100%; margin:6px 0; }
  .setup a, #refresh-status a { color:var(--accent); }
  .tag.warn { color:var(--mid); border-color:var(--mid); }
  .empty { color:var(--muted); text-align:center; padding:40px 0; }
  .stats { color:var(--muted); font-size:13px; margin-bottom:8px; }
</style>
</head>
<body>
<header>
  <h1>Lowongan untuk __NAME__</h1>
  <div class="sub">Diperbarui __UPDATED__ · __TOTAL__ lowongan dalam __DAYS__ hari terakhir</div>
  <div class="actions">
    <button id="btn-search" class="primary">🔍 Cari loker baru sekarang</button>
    <button id="btn-reload">↻ Muat ulang</button>
  </div>
  <div id="refresh-status" class="sub" role="status" aria-live="polite"></div>
  <div id="setup" class="setup" hidden>
    <b>Sekali saja: hubungkan tombol ini ke GitHub</b>
    <ol>
      <li>Buka <a href="https://github.com/settings/personal-access-tokens/new" target="_blank" rel="noopener">pembuatan token GitHub</a> (login dulu).</li>
      <li>Token name: <i>loker-hp</i> · Expiration: pilih 1 tahun.</li>
      <li>Repository access: <b>Only select repositories</b> → pilih repo loker kamu.</li>
      <li>Permissions → Repository permissions → <b>Actions: Read and write</b>.</li>
      <li><b>Generate token</b>, salin, lalu tempel di bawah.</li>
    </ol>
    <input id="tok" type="password" placeholder="github_pat_…" autocomplete="off">
    <button id="tok-save" class="primary">Simpan</button>
    <button id="tok-cancel">Batal</button>
    <div class="sub">Token hanya tersimpan di browser perangkat ini dan hanya bisa menjalankan pencarian loker di repo itu.
      Tanpa token, kamu tetap bisa menjalankan pencarian lewat <a id="actions-link" target="_blank" rel="noopener">halaman Actions</a> → <i>Run workflow</i>.</div>
  </div>
</header>
<div class="controls">
  <input type="search" id="q" placeholder="Cari judul, perusahaan, lokasi…">
  <select id="min" aria-label="Skor kecocokan CV minimal">
    <option value="0" selected>Semua skor</option>
    <option value="40">Skor ≥ 40</option>
    <option value="60">Skor ≥ 60</option>
    <option value="80">Skor ≥ 80</option>
  </select>
  <select id="edu" aria-label="Pendidikan">
    <option value="">Pendidikan: semua</option>
    <option value="known">Hanya yang jelas D3/S1</option>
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
  c.title = "Skor = kecocokan dengan CV";
  c.appendChild(el("div", "score " + (s >= 75 ? "s-hi" : s >= 50 ? "s-mid" : "s-lo"), s));
  const body = el("div");
  const a = el("a", "title", j.title); a.href = safeUrl(j.url); a.target = "_blank"; a.rel = "noopener";
  body.appendChild(a);
  body.appendChild(el("div", "meta", [j.company, j.location, j.salary].filter(Boolean).join(" · ")));
  if (j.reason) body.appendChild(el("div", "reason", j.reason));
  const row = el("div", "row");
  if (CB[j.colorblind]) row.appendChild(el("span", "tag " + CB[j.colorblind][1], CB[j.colorblind][0]));
  row.appendChild(el("span", "tag", "🎓 " + (j.education || "pendidikan tidak disebut")));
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
    .filter(j => $("edu").value !== "known" || !!j.education)
    .filter(j => !q || [j.title, j.company, j.location].join(" ").toLowerCase().includes(q))
    .sort((a, b) => (b.score ?? 0) - (a.score ?? 0) || (b.found || "").localeCompare(a.found || ""));
  $("stats").textContent = `${rows.length} lowongan ditampilkan`;
  const list = $("list"); list.innerHTML = "";
  if (!rows.length) list.appendChild(el("div", "empty", "Belum ada lowongan di sini."));
  rows.forEach(j => list.appendChild(card(j)));
}
["q", "min", "src", "edu"].forEach(id => $(id).addEventListener("input", render));
render();
// ---- Cari loker baru sekarang (menjalankan GitHub Actions) & muat ulang ----
const REPO = __REPO__ || (location.hostname.endsWith(".github.io")
  ? location.hostname.split(".")[0] + "/" + (location.pathname.split("/")[1] || "") : "");
const WF = "daily.yml", TKEY = "loker-gh-token";
const STAMP = document.querySelector('meta[name="loker-updated"]').content;
const sleep = (ms) => new Promise(r => setTimeout(r, ms));
const statusEl = $("refresh-status");
const say = (text, link) => { statusEl.textContent = text;
  if (link) { const a = el("a", null, " Lihat log"); a.href = link; a.target = "_blank"; statusEl.appendChild(a); } };
const freshUrl = () => location.pathname + "?t=" + Date.now();
if (REPO) $("actions-link").href = `https://github.com/${REPO}/actions/workflows/${WF}`;

$("btn-reload").onclick = () => location.replace(freshUrl());
$("tok-cancel").onclick = () => { $("setup").hidden = true; };
$("tok-save").onclick = () => {
  const t = $("tok").value.trim();
  if (!t) return;
  localStorage.setItem(TKEY, t); $("tok").value = ""; $("setup").hidden = true; searchNow();
};
$("btn-search").onclick = () => searchNow();

async function gh(path, opt = {}) {
  return fetch(`https://api.github.com/repos/${REPO}${path}`, { ...opt, cache: "no-store",
    headers: { Authorization: `Bearer ${localStorage.getItem(TKEY)}`,
               Accept: "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28" } });
}

async function searchNow() {
  if (!REPO) { say("Alamat repo tidak dikenali. Buka dashboard lewat GitHub Pages."); return; }
  if (!localStorage.getItem(TKEY)) { $("setup").hidden = false; return; }
  const btn = $("btn-search"); btn.disabled = true;
  try {
    const since = new Date(Date.now() - 60000).toISOString();
    say("Memulai pencarian…");
    const r = await gh(`/actions/workflows/${WF}/dispatches`,
                       { method: "POST", body: JSON.stringify({ ref: "main" }) });
    if ([401, 403, 404].includes(r.status)) {
      localStorage.removeItem(TKEY); $("setup").hidden = false;
      say("Token tidak valid atau izinnya kurang (perlu Actions: Read and write). Buat ulang token."); return;
    }
    if (!r.ok) { say(`Gagal memulai (${r.status}). Coba lagi sebentar lagi.`); return; }
    let run = null;
    for (let i = 0; i < 90; i++) {           // maks ±15 menit
      await sleep(10000);
      const res = await gh(`/actions/workflows/${WF}/runs?event=workflow_dispatch&per_page=1`);
      const latest = res.ok ? (await res.json()).workflow_runs?.[0] : null;
      if (!latest || latest.created_at < since) { say("Menunggu antrean GitHub…"); continue; }
      run = latest;
      if (run.status !== "completed") {
        say(run.status === "queued" ? "Antre di GitHub…" : "Sedang mengumpulkan & menilai loker… (1–3 menit)"); continue;
      }
      break;
    }
    if (!run || run.status !== "completed") { say("Masih berjalan. Tekan Muat ulang beberapa menit lagi."); return; }
    if (run.conclusion !== "success") { say("Pencarian gagal.", run.html_url); return; }
    say("Selesai! Menunggu dashboard diperbarui… (±1–2 menit)");
    for (let i = 0; i < 30; i++) {
      await sleep(10000);
      const page = await fetch(freshUrl(), { cache: "no-store" }).then(x => x.text()).catch(() => "");
      if (page && !page.includes(`content="${STAMP}"`)) { location.replace(freshUrl()); return; }
    }
    say("Pencarian selesai, tapi dashboard belum berubah. Tekan Muat ulang sebentar lagi.");
  } catch (e) {
    say("Tidak bisa terhubung ke GitHub. Periksa koneksi internet.");
  } finally { btn.disabled = false; }
}

if ("serviceWorker" in navigator && location.protocol.startsWith("http")) {
  navigator.serviceWorker.register("sw.js");
}
</script>
</body>
</html>
"""


MANIFEST = {
    "name": "Loker Finder",
    "short_name": "Loker",
    "start_url": "./",
    "scope": "./",
    "display": "standalone",
    "background_color": "#f6f7f9",
    "theme_color": "#2f5bea",
    "icons": [
        {"src": "icon-192.png", "sizes": "192x192", "type": "image/png"},
        {"src": "icon-512.png", "sizes": "512x512", "type": "image/png"},
        {"src": "icon.svg", "sizes": "any", "type": "image/svg+xml"},
    ],
}

ICON_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">
<rect width="512" height="512" rx="112" fill="#2f5bea"/>
<rect x="136" y="196" width="240" height="168" rx="28" fill="none" stroke="#fff" stroke-width="30"/>
<path d="M206 196v-28a26 26 0 0 1 26-26h48a26 26 0 0 1 26 26v28" fill="none" stroke="#fff" stroke-width="30"/>
<circle cx="372" cy="364" r="62" fill="#2f5bea" stroke="#fff" stroke-width="26"/>
<path d="M416 408l44 44" stroke="#fff" stroke-width="30" stroke-linecap="round"/>
</svg>
"""

# Network-first: selalu ambil data terbaru jika online, pakai salinan terakhir jika offline.
SERVICE_WORKER = """const CACHE = "loker-v1";
self.addEventListener("install", (e) => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", (e) => {
  if (e.request.method !== "GET" || new URL(e.request.url).origin !== location.origin) return;
  e.respondWith(
    fetch(e.request).then((res) => {
      const copy = res.clone();
      caches.open(CACHE).then((c) => c.put(e.request, copy));
      return res;
    }).catch(() => caches.match(e.request))
  );
});
"""

ASSETS_DIR = Path(__file__).resolve().parent / "assets"


def write_assets(out_dir: Path) -> None:
    (out_dir / "manifest.webmanifest").write_text(json.dumps(MANIFEST, indent=1), encoding="utf-8")
    (out_dir / "icon.svg").write_text(ICON_SVG, encoding="utf-8")
    (out_dir / "sw.js").write_text(SERVICE_WORKER, encoding="utf-8")
    (out_dir / "robots.txt").write_text("User-agent: *\nDisallow: /\n", encoding="utf-8")
    for png in ("icon-192.png", "icon-512.png"):
        src = ASSETS_DIR / png
        if src.exists():
            (out_dir / png).write_bytes(src.read_bytes())


def build(jobs: list[dict], out_path: str | Path, name: str = "", keep_days: int = 45,
          now: datetime | None = None, repo: str = "") -> Path:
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
            .replace("__STAMP__", now.isoformat(timespec="seconds"))
            .replace("__REPO__", json.dumps(repo or ""))
            .replace("__DATA__", data))
    out.write_text(page, encoding="utf-8")
    write_assets(out.parent)
    return out
