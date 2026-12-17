# Loker Finder — pencari lowongan kerja pribadi

Setiap pagi (06:17 WIB) aplikasi ini otomatis:

1. **Mengumpulkan lowongan** dari
   - email **Job Alert** LinkedIn, JobStreet, Glints, dan Kalibrr di Gmail kamu
   - **Jooble API** (agregator gratis)
   - **channel Telegram** loker publik
2. **Membuang duplikat** (lowongan yang sama dari beberapa sumber dihitung satu).
3. **Memberi skor kecocokan 0–100** dengan profil dan **CV** kamu, beserta alasannya.
   - Tanpa API key: skor berbasis kata kunci (gratis).
   - Dengan `ANTHROPIC_API_KEY`: Claude membaca isi lowongan dan menilainya (lebih tepat, berbayar kecil).
   - **Filter buta warna:** lowongan yang mensyaratkan "tidak buta warna" langsung diberi skor 0.
     Posisi yang biasanya mensyaratkannya (lab, teknisi listrik, desain grafis, dsb.) diturunkan skornya dan diberi tanda ⚠️.
     Lowongan yang deskripsinya terlalu pendek untuk dicek (umumnya dari email alert/Jooble) diberi tanda ℹ️.
4. **Memperbarui dashboard** (`docs/index.html`) yang bisa dicari dan difilter, sekaligus untuk melacak status lamaran (Disimpan → Dilamar → Interview).
5. **Mengirim ringkasan ke Telegram** berisi lowongan dengan skor ≥ 70.

Semuanya berjalan gratis di **GitHub Actions**, tanpa server.

---

## Langkah pemasangan

### 1. Isi profil & CV kamu
Taruh CV di `config/cv.pdf` (bisa juga `cv.docx` atau `cv.txt`). CV dari hasil scan/foto tidak bisa dibaca, jadi pakai PDF yang teksnya bisa disalin, atau `cv.txt`.
Email dan nomor telepon di CV otomatis dihapus sebelum dikirim ke Claude.

Edit `config/profile.yaml`: posisi yang dicari, skill, lokasi, gaji, dan hal yang dihindari.
Lalu cek `config/settings.yaml`, terutama **daftar channel Telegram**: ganti contohnya dengan channel loker yang kamu ikuti.

### 2. Taruh di GitHub
Buat repository **private** (disarankan, karena profil dan daftar lamaranmu ada di sana), lalu upload folder ini.

### 3. Pasang Job Alert (5 menit per situs)
Login ke tiap situs dengan email Gmail kamu, cari posisi yang diinginkan, lalu aktifkan alert:
- **LinkedIn**: Jobs → cari → aktifkan *Set alert* (frekuensi: harian)
- **JobStreet**: cari → *Simpan pencarian / Job alert*
- **Glints / Kalibrr**: aktifkan notifikasi lowongan lewat email

### 4. Isi rahasia di GitHub Secrets
Repo → **Settings → Secrets and variables → Actions → New repository secret**.
Semuanya opsional: sumber yang rahasianya kosong akan dilewati.

| Secret | Cara mendapatkan |
|---|---|
| `GMAIL_ADDRESS` | alamat Gmail kamu |
| `GMAIL_APP_PASSWORD` | Akun Google → Keamanan → aktifkan Verifikasi 2 Langkah → **Sandi Aplikasi** (16 huruf). *Bukan* password Gmail biasa. Akses hanya-baca dipakai untuk mencari email alert. |
| `JOOBLE_API_KEY` | daftar gratis di https://jooble.org/api/about |
| `TELEGRAM_BOT_TOKEN` | chat **@BotFather** di Telegram → `/newbot` → salin token |
| `TELEGRAM_CHAT_ID` | kirim pesan apa saja ke bot kamu, lalu buka `https://api.telegram.org/bot<TOKEN>/getUpdates` dan salin angka `chat.id` |
| `PROFILE_YAML`, `CV_BASE64` | *(khusus repo public)* lihat langkah 6 |
| `ANTHROPIC_API_KEY` | *(opsional, berbayar)* dari https://platform.claude.com. Kosongkan untuk mode gratis. |

### 5. Jalankan
Tab **Actions** → *Cari lowongan harian* → **Run workflow**. Setelah itu workflow berjalan sendiri setiap pagi.

### 6. Buka di HP (dan laptop)
Dashboard dibuat sebagai **web app yang bisa dipasang di HP**: ada ikon di layar utama, terbuka layar penuh seperti aplikasi, dan tetap bisa dibuka saat offline (menampilkan data terakhir).

1. Aktifkan GitHub Pages: repo → **Settings → Pages** → Source: *Deploy from a branch* → branch `main`, folder `/docs` → Save.
2. Setelah 1–2 menit, buka alamatnya (`https://<username>.github.io/<nama-repo>/`) di HP.
3. Pasang ke layar utama:
   - **Android (Chrome):** menu ⋮ → *Tambahkan ke layar utama / Instal aplikasi*
   - **iPhone (Safari):** tombol Bagikan → *Tambahkan ke Layar Utama*

**Soal privasi.** GitHub Pages gratis hanya untuk repo **public**, dan isi repo public bisa dilihat orang lain. Jadi kalau repo-nya public:
- **Jangan** taruh CV di folder `config/`. Simpan profil dan CV di GitHub Secrets:
  - `PROFILE_YAML`: salin seluruh isi `config/profile.yaml` yang sudah kamu isi
  - `CV_BASE64`: isi file CV dalam format base64. Buat dengan perintah `base64 -w0 cv.pdf` (Linux), `base64 -i cv.pdf` (Mac), atau situs "file to base64".
- Kosongkan `nama` di profil kalau tidak ingin namamu tampil di dashboard.
- Dashboard tidak akan muncul di Google (sudah diberi tanda *noindex*), tapi siapa pun yang tahu link-nya bisa membukanya.

Kalau repo-nya private (dengan GitHub Pro), profil dan CV boleh disimpan sebagai file biasa.

Status lamaran (Disimpan/Dilamar/...) tersimpan **per perangkat**: status yang ditandai di HP tidak otomatis muncul di laptop.

---

## Biaya
- GitHub Actions, Gmail, Jooble, Telegram: **gratis**.
- Claude (opsional): perkiraan ±Rp 5.000/hari dengan `claude-opus-5-5`, atau ±Rp 150/hari dengan `claude-haiku-5-5` (ubah `claude_model` di `config/settings.yaml`). Jika model menolak menilai, API otomatis memakai model cadangan.

## Jalankan di komputer sendiri (opsional)
```bash
pip install -r requirements.txt
python -m pytest -q
python -m loker.main --dry-run   # coba tanpa menyimpan/mengirim
```
Rahasia diisi sebagai environment variable (misalnya `export JOOBLE_API_KEY=...`).

## Kenapa tidak scraping LinkedIn/JobStreet langsung?
Aturan pakai LinkedIn melarangnya, dan akun yang ketahuan bisa diblokir. JobStreet memakai anti-bot sehingga script sering rusak. Email alert memberikan data yang sama dari situs aslinya, dengan cara yang aman dan stabil.

## Struktur
```
config/          profil & pengaturan (edit ini)
loker/sources/   pengambil data: gmail_alerts, jooble, telegram_channels
loker/scoring.py penilaian (kata kunci / Claude) + filter buta warna
loker/cv.py      pembaca CV (pdf/docx/txt)
loker/store.py   penyimpanan + anti-duplikat (data/*.json)
loker/dashboard.py  pembuat docs/index.html
loker/notify.py  ringkasan Telegram
.github/workflows/daily.yml  jadwal harian
```
