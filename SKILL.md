---
name: cari-jurnal
description: 'Cari bahan penelitian (jurnal/artikel ilmiah) berdasarkan tema atau judul yang dipilih pengguna. Hasilnya file Excel berisi judul, penulis, tahun terbit, jurnal, DOI, tautan, jumlah sitasi, potongan abstrak, asal database, dan penanda keterkaitan (persis / berkaitan / kemiripan). Pakai ini kalau pengguna minta "carikan jurnal", "cari bahan penelitian", "cari referensi untuk tesis/penelitian", atau menyebut tema penelitian lalu minta literatur. 6 sumber gratis: OpenAlex, Crossref, DOAJ, OpenAIRE, arXiv, Semantic Scholar (OpenAlex perlu kunci API gratis bila kena batas laju 429).'
---

# cari-jurnal

Mencari bahan penelitian dari OpenAlex (250+ juta artikel) dan menambah dari Crossref bila
hasilnya sedikit. Hasil selalu berupa **file Excel**.

## Jenis dokumen

Bukan cuma artikel jurnal: **disertasi/tesis** (dari repositori kampus, lewat OpenAlex
`type:dissertation`), **prosiding**, **preprint**, **laporan penelitian**, **bab buku/buku**
ikut diambil. Untuk itu OpenAlex dipanggil dua kali: pencarian biasa + pencarian khusus
`type:dissertation|conference-paper|preprint|report|book-chapter|book` (40 hasil).
Hasil uji tema "digitalisasi arsip daerah": 76 artikel jurnal + 20 disertasi/tesis + 2 prosiding
+ 1 preprint + 1 bab buku (total 100).

## Kalau pengguna minta yang INTERNASIONAL

1. Pakai `--bahasa en`. **PENTING:** tema juga harus diterjemahkan ke Inggris oleh Anda
   (mis. "digitalisasi arsip daerah" -> `archive digitization local government records
   management`). Kalau temanya tetap bahasa Indonesia + `--bahasa en`, hasilnya bisa 0
   (hanya blok teori yang muncul) - itu wajar, bukan error.
2. Jangan pakai kolom bahasa OpenAlex (`language:en`): sering keliru, jurnal Indonesia
   banyak di-tag `en`. Skill ini mendeteksi sendiri dari judul (kata fungsi khas Indonesia
   seperti *dan, yang, dengan, arsip, penelitian* vs *the, of, records, management*).
3. Hasil uji: `--bahasa en` + tema Inggris -> 100 artikel internasional (80 link OK).
   Tema Indonesia + `--bahasa en` -> 0 bahan (hanya 15 teori).

## Blok "teori" (landasan teori)

Selain bahan penelitian, selalu ada **15 baris terakhir berlabel `teori`** (ungu) berisi
**buku / bab buku / artikel review** untuk landasan teori Bab 2. Cara kerjanya:

1. Ambil **topik OpenAlex** dari 3 hasil teratas (mis. `T11657 Digital and Traditional
   Archives Management`).
2. Cari `topics.id:T11657,type:book|book-chapter|review` diurut dari sitasi terbanyak.
3. Tambah buku teori berbahasa Indonesia/Inggris: `"<tema> teori"` dan `"<tema> theory"`.

Teori **boleh lebih tua** dari batas tahun (maksimal 25 tahun sebelum `--dari`).
Teori tidak dihitung dengan skor relevansi - selalu dapat jatah 15 baris, diurut dari
sitasi terbanyak. Contoh hasil: *Archive Fever* (1996), *The Power of the Archive and its
Limits* (2002), *Along the Archival Grain* (2008).

## Sumber data (6 buah, semua gratis; OpenAlex punya kunci API gratis)

| Kode `--sumber` | Isi | Catatan |
|---|---|---|
| `openalex` | 250+ juta artikel sedunia | paling produktif, ada *related works* |
| `crossref` | metadata DOI resmi | penerbit internasional |
| `doaj` | jurnal *open access* | banyak jurnal Indonesia |
| `openaire` | repositori kampus & agregator Eropa | |
| `arxiv` | preprint sains/teknik | perlu tema berbahasa Inggris |
| `s2` | Semantic Scholar | **sering 429 (batas laju)** – kalau 0, wajar, lanjut saja |

Bawaan: keenamnya dipakai. Bisa dibatasi, mis. `--sumber openalex,doaj`.
Duplikat antar-sumber (DOI sama / judul sama) dibuang otomatis.
Yang gagal/diblokir dan sudah diuji: Garuda (timeout), Neliti (403), CORE (minta kunci).

### Kunci API OpenAlex (penting – sering kena 429)
Sejak 2026 OpenAlex membatasi pemakaian per-IP (jatah harian bersama). Tanpa kunci,
permintaan sering ditolak **429 Too Many Requests** dan hasilnya jadi 0 (teori ikut kosong).

Cara memasang (gratis, ±1 menit):
1. Buka https://openalex.org/ → **Sign in** pakai email → **Settings → API key** → Copy.
2. Tempel kunci itu ke berkas: `~/.free-pi/agent/skills/cari-jurnal/kunci-openalex.txt`
   (satu baris, tanpa tanda kutip; baris berawalan `#` diabaikan).
   Alternatif: variabel lingkungan `OPENALEX_API_KEY`.
3. Tidak perlu ubah apa pun di skrip – `sumber.py` menambahkan `api_key=` sendiri.

Perilaku kalau batas laju tetap kena: host itu langsung dilewati (tidak menggantung),
muncul pesan `! api.openalex.org kena batas laju ...` dan peringatan di akhir
`PERHATIAN: OpenAlex tidak memberi hasil ...`. Sumber lain (`crossref`, `doaj`,
`openaire`) tetap jalan, jadi hasil tidak kosong total.

## Aturan penting saat memakai skill ini

1. **TANYA DULU, satu per satu (jangan dijembreng):**
   - Pertanyaan 1: *"Tema atau judul penelitiannya apa?"* (boleh diketik bebas)
   - Pertanyaan 2: *"Batas tahun terbit paling tua berapa?"*
     → WAJIB ditanyakan **setiap kali** dipakai (jangan pakai angka sisa sesi lalu),
     karena pengguna ingin rentang tahun ditanyakan dulu.
   - Pertanyaan 3 (opsional): *"Berapa artikel yang diinginkan?"* (bawaan **100** – pengguna sudah minta batas total 100)
2. Pakai format pilihan berganda untuk pertanyaan tahun, contoh:
   `(A) 10 tahun terakhir (B) 15 tahun (C) 20 tahun (D) Lainnya: ____`
3. Setelah semua dijawab, langsung jalankan tanpa bertanya lagi.

## Cara menjalankan (BAWAAN: 1 file, 2 lembar)

Pakai **`cari_gabungan.py`** -> satu file Excel berisi lembar **Nasional** + lembar
**Internasional** + lembar **Cara Baca**. Ini yang diminta pengguna (lebih enak dibaca
daripada 2 file terpisah).

```bash
PYTHONIOENCODING=utf-8 python "C:/Users/IdeaPad/.free-pi/agent/skills/cari-jurnal/scripts/cari_gabungan.py" \
  --tema-id "digitalisasi arsip daerah" \
  --tema-en "archive digitization local government records management" \
  --dari 2016 --sampai 2026 --jumlah 100 \
  --keluaran "D:/DATA 2026/PENELITIAN S2/cari-jurnal-<singkat-tema>.xlsx"
```

- `--tema-en` = terjemahan Inggris dari tema. Kalau kosong, lembar Internasional dilewati.
- `--jumlah` berlaku untuk TIAP lembar (bawaan 100), `--teori` juga per lembar (bawaan 15).
- Hanya kalau pengguna minta **satu bahasa saja** ("cuma nasional" / "cuma internasional"),
  pakai `cari_jurnal.py` dengan `--bahasa id` atau `--bahasa en`.

### Kalau hanya satu bahasa

```bash
PYTHONIOENCODING=utf-8 python "C:/Users/IdeaPad/.free-pi/agent/skills/cari-jurnal/scripts/cari_jurnal.py" \
  --tema "TEMA ATAU JUDUL" --dari 2016 --sampai 2026 --bahasa id \
  --keluaran "D:/DATA 2026/PENELITIAN S2/cari-jurnal-<singkat-tema>.xlsx"
```

- `--tema` (atau `--judul`) : tema/judul penelitian — wajib
- `--dari` : tahun paling tua (mis. 2016)
- `--sampai` : tahun terbaru (bawaan: tahun ini)
- `--jumlah` : **batas total artikel, bawaan 100**
- `--sumber` : daftar sumber dipisah koma (bawaan semuanya)
- `--jenis` : **semua** (bawaan) = artikel jurnal + disertasi/tesis + prosiding + preprint +
  laporan penelitian + bab buku/buku | `jurnal` = artikel jurnal saja | `penelitian` = hanya
  disertasi/tesis/prosiding/laporan | atau daftar sendiri: `dissertation,report`
- `--teori` : jatah slot khusus **teori / landasan teori** (bawaan **15**, `0` = tanpa teori)
- `--bahasa` : `semua` (bawaan) | `en` = internasional (Inggris) | `id` = Indonesia
- `--keluaran` : path file Excel. Simpan ke `D:/DATA 2026/PENELITIAN S2/`
  (buat foldernya kalau belum ada). Kalau tidak diberi, file muncul di folder kerja.
- Butuh `openpyxl` (sudah terpasang di laptop pengguna).

## Isi Excel yang dihasilkan

Jenis dokumen yang ikut diambil: **Artikel Jurnal, Artikel Review, Disertasi/Tesis, Prosiding,
Preprint, Laporan Penelitian, Bab Buku, Buku**. Jenis lain (editorial, dataset, paratext,
peer-review, journal-issue, dll) dibuang otomatis. Kolom *Jenis Dokumen* memakai nama Indonesia.

Sheet *Hasil Pencarian*: No, Judul, Penulis, Tahun, Jurnal/Penerbit, Jenis Dokumen, DOI, Tautan
(hyperlink), Sitasi, **Keterkaitan**, **Skor (%)**, **Asal Data**, Open Access, Abstrak (potongan).

Urutan daftar: **Skor relevansi dari yang tertinggi** — asal database tidak diutamakan.
Sheet *Cara Baca*: penjelasan warna.

Warna kolom Keterkaitan:

| Warna | Nilai | Arti |
|---|---|---|
| hijau | `persis` | judul memuat ≥75% kata kunci tema |
| kuning | `berkaitan` | topik berhubungan, judul berbeda |
| biru | `kemiripan` | artikel "related works" OpenAlex |
| ungu | `teori` | buku/bab buku/review untuk landasan teori (boleh lebih tua) |

Kolom *Asal Data* menunjukkan database asalnya (OpenAlex/Crossref/DOAJ/OpenAIRE/arXiv/Semantic Scholar).

Urutan hasil: **skor relevansi tertinggi dulu** (keterkaitan), lalu tipe keterkaitan, lalu
jumlah sitasi. Asal database tidak mempengaruhi urutan.

Rumus skor: tiap kata kunci tema bernilai 3 kalau muncul di judul, 1 kalau hanya muncul di
abstrak; skor = nilai didapat / nilai maksimal x 100. Jadi 100 = semua kata kunci ada di judul.

## WAJIB: periksa tautannya

Setelah Excel jadi, jalankan pemeriksa tautan (butuh 1–2 menit untuk 100 baris):

```bash
PYTHONIOENCODING=utf-8 python "C:/Users/IdeaPad/.free-pi/agent/skills/cari-jurnal/scripts/cek_tautan.py" \
  --file "D:/DATA 2026/PENELITIAN S2/cari-jurnal-xxx.xlsx"
```

Skrip ini memeriksa **semua lembar** yang punya tabel (Nasional & Internasional), lalu
menambah 2 kolom di kanan tiap lembar:

| Kolom | Isi |
|---|---|
| **Status Link** | `OK` (hijau), `DIBLOKIR (403)` (kuning - situs tolak bot, di browser biasanya terbuka), `HILANG (404)` / `GAGAL` (merah - alamat mati) |
| **Link Alternatif** | link pencarian judul di Google Scholar, selalu bisa dibuka manual |

Laporkan ke pengguna: berapa OK / DIBLOKIR / GAGAL, dan sebut tautan yang GAGAL.
Jangan klaim tautan bisa dibuka sebelum pemeriksaan ini dilewati.

Tautan dibuat berlapis di sumbernya: DOI -> URL halaman/PDF OpenAlex (best_oa_location,
locations) -> Google Scholar. Artikel Indonesia sering tanpa DOI, jadi lapis kedua itu penting
(pada uji: 41 baris tanpa link turun jadi 0).

## Penilaian kemiripan berbasis ISI (dianjurkan, jalankan sesudah cek tautan)

Skor kolom *Skor (%)* dari `cari_gabungan.py` hanya mencocokkan **kata kunci di judul/abstrak**.
Judul sering tidak mewakili isi, jadi ada penilai kedua yang membaca **isi terbitan**:

```bash
PYTHONIOENCODING=utf-8 python "C:/Users/IdeaPad/.free-pi/agent/skills/cari-jurnal/scripts/nilai_isi.py" \
  --file "D:/DATA 2026/PENELITIAN S2/cari-jurnal-xxx.xlsx" \
  --tema-id "digitalisasi arsip daerah" \
  --tema-en "archive digitization local government records management" \
  --maks 100
```

- `--tema-id` / `--tema-en` : **wajib sama dengan tema saat pencarian** (kata kuncinya diturunkan dari sini).
- `--keluaran` : file tujuan (bawaan: menimpa file `--file`).
- `--maks` : batasi jumlah baris yang dinilai per lembar (untuk uji cepat, mis. 6).
- `--urut` : urutkan ulang tiap lembar memakai Skor Isi.
- `--atas N` : **N artikel teratas tiap lembar dicari teks penuhnya lewat semua jalur**
  (bawaan **5**; `0` = matikan). Pakai ini supaya artikel paling relevan hampir pasti dapat isi penuh.
- `--simpan-pdf [FOLDER]` : **simpan berkas .pdf asli artikel teratas** (N = `--atas`).
  Tanpa nilai → folder `Teks-Penuh\Nasional` dan `Teks-Penuh\Internasional` di samping file Excel.
  Nama berkas: `01 - Judul.pdf`, `03 - Judul.pdf`, dst. Yang tidak punya PDF (hanya HTML atau
  berbayar) tidak tersimpan — lihat kolom *Link Teks Penuh*.

Berjenjang, berhenti di tahap pertama yang berhasil:

| Tahap | Dasar Penilaian | Yang dibaca |
|---|---|---|
| 4 | `Isi Penuh` | PDF *open access*, seluruh isi (daftar pustaka dibuang) |
| 3 | `Bab Hasil` | hanya bagian hasil / pembahasan / kesimpulan dari PDF |
| 2 | `Abstrak` | abstrak utuh dari OpenAlex (cadangan: kolom Abstrak di Excel) |
| 1 | `Judul+Topik` | judul + topik & kata kunci OpenAlex |

Yang ditambahkan ke Excel: 3 kolom di kanan — **Skor Isi (%)**, **Dasar Penilaian**,
dan **Link Teks Penuh** (URL teks yang benar-benar dipakai; bisa diklik untuk memeriksa).
Warna *Dasar Penilaian*: hijau = `Isi Penuh` / `Isi Penuh (HTML)`, hijau muda = `Bab Hasil`,
kuning = `Abstrak`, abu = `Judul+Topik`, **oranye = `Tak Ada Teks Penuh`**.

### N artikel teratas: jalur PDF berlapis (`--atas`, bawaan 5)

Untuk N baris paling atas tiap lembar (Nasional & Internasional), pencarian teks penuh
menempuh **semua jalur** (bukan cuma OpenAlex):

| Jalur | Sumber |
|---|---|
| 1 | OpenAlex `best_oa_location` + semua `locations` |
| 2 | **Unpaywall** `api.unpaywall.org` (butuh email di `email-unpaywall.txt`) |
| 3 | **Semantic Scholar** `openAccessPdf` (+ arXiv dari `externalIds`) |
| 4 | arXiv langsung dari DOI `10.48550/arXiv...` |
| 5 | Buka halaman artikel → cari `<meta name="citation_pdf_url">` / tautan `.pdf` |
| 6 | Teks **HTML** halaman artikel → `Isi Penuh (HTML)` *hanya bila* halaman memuat
  tanda metode + hasil + kesimpulan/pembahasan; kalau cuma abstrak → `Abstrak (halaman)` |
| 7 | **CORE** `api.core.ac.uk` — teks penuh dari 300 juta repositori kampus
  (perlu kunci API gratis di `kunci-core.txt`; tanpa kunci jalur ini dilewati) |
| 8 | **OpenAIRE** — salinan artikel di repositori kampus (`hdl.handle.net/...`, dsb);
  tanpa kunci API. Uji: DOI 10.1108/JD-06-2019-0112 → repo UC3M, PDF 74 ribu karakter |

Kalau setelah semua jalur tetap tidak ada versi terbuka, baris itu ditandai
**`Tak Ada Teks Penuh`** (skornya dari abstrak) dan kolom *Link Teks Penuh* diisi
halaman artikelnya supaya bisa dibuka / diunduh manual.

### Menyimpan PDF-nya (`--simpan-pdf`)

Kalau pengguna minta "5 teratas diunduh jadi PDF", tambahkan `--simpan-pdf`:

```bash
... nilai_isi.py --file "...xlsx" --tema-id "..." --tema-en "..." \
    --simpan-pdf "D:/DATA 2026/PENELITIAN S2/PDF-<tema>"
```

- Berkas diunduh dari URL yang benar-benar dipakai menilai (kolom *Link Teks Penuh*),
  jadi PDF-nya persis artikel yang dinilai.
- Hanya berkas berawalan `%PDF` yang disimpan (halaman HTML/landing tidak ikut).
- Berkas asli juga di-cache di `cache-teks/raw-*.pdf` → menjalankan ulang tidak mengunduh lagi.
- Laporkan ke pengguna: berapa PDF tersimpan, di folder mana, dan baris mana yang tidak dapat PDF.

Berkas `email-unpaywall.txt` (satu baris email, sudah dibuat) dipakai Unpaywall;
boleh juga lewat env `UNPAYWALL_EMAIL`. Tanpa email yang sah, Unpaywall menolak (422)
dan jalur itu dilewati - jalur lain tetap jalan.

Kunci API CORE (opsional, gratis, ±2 menit): daftar di https://core.ac.uk/services/api
-> salin kuncinya ke `kunci-core.txt` (satu baris) atau env `CORE_API_KEY`.
Selama belum ada, skrip mencetak keterangan "jalur CORE dilewati" dan jalur lain tetap jalan.

**Yang TIDAK dipakai**: Sci-Hub (salinan tanpa izin penerbit = melanggar hak cipta, dan
situsnya sering diblokir). Jalur sah yang bisa ditempuh pengguna: Perpusnas / perpustakaan
kampus (akses langganan), minta PDF ke penulis, atau jurnal asalnya.

Catatan penting:

- **Tidak makan credit FreePi**: API gratis, unduh PDF, dan hitung TF-IDF semuanya di skrip.
- Waktu ±2–10 menit untuk 100 artikel; teks PDF disimpan di `skills/cari-jurnal/cache-teks/`
  sehingga menjalankan ulang tidak perlu mengunduh lagi (aman dihapus kapan saja).
- Hanya ±30–50% artikel punya PDF terbuka; jurnal Indonesia sering tidak → berhenti di abstrak,
  dan itu normal. Batas per artikel: maks 10 MB, 20 detik.
- Laporkan ke pengguna: berapa `Isi Penuh`, berapa `Abstrak`, dan sebutkan skor tertinggi.

## Setelah selesai

- Sebutkan path file Excel, jumlah artikel, dan berapa yang `persis`.
- Ingatkan: cek DOI sebelum sitasi dipakai; abstrak hanya potongan.
- Tumbuhkan / tambahkan kalau pengguna minta: 20–30 artikel, atau rentang tahun lain
  (cukup jalankan skrip lagi dengan `--dari` berbeda).

## Catatan teknis

- Penilai isi: `scripts/nilai_isi.py` (`--atas` = jalur PDF berlapis untuk artikel teratas,
  cache di `skills/cari-jurnal/cache-teks/`: `meta-*.json`, `lanjut-*.json`, `hal-*.json`,
  `pdf-*.json` - semua boleh dihapus, dibuat ulang otomatis).
- Modul sumber: `scripts/sumber.py` (satu fungsi per database); mesin utama: `scripts/cari_jurnal.py`.
- OpenAlex: `search=` (judul+abstrak+isi) + `filter=publication_year:A-B`, lalu perluasan
  `related_works` dari 3 hasil teratas → inilah yang memunculkan artikel "berkaitan".
- arXiv perlu `certifi` (`pip install certifi` sudah dipasang) karena tanpa itu HTTPS gagal;
  kuerinya `all:kata1 AND all:kata2` (bukan frasa panjang dalam tanda kutip).
- Semantic Scholar sering 429 → otomatis menunggu 8 detik lalu coba lagi; kalau tetap 0, lanjut.
- Semua sumber dipanggil berurutan; butuh waktu ±1–2 menit untuk 6 sumber.
- Kunci API hanya satu: kunci OpenAlex gratis milik pengguna di `kunci-openalex.txt` (jangan pernah mencetak/menuliskan isinya ke jawaban atau Excel).
- Tidak ada panggilan berbayar; tidak memakai jatah FreePi.
