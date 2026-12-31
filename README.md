# cari-jurnal

Skill untuk mencari bahan penelitian (jurnal, tesis/disertasi, prosiding, preprint,
buku) dari **6 sumber gratis**, lalu menyimpannya menjadi file Excel yang rapi.

Dibuat untuk keperluan penelitian tesis/tesis S2, tapi bisa dipakai siapa saja.

## Sumber data

| Sumber | Keterangan |
|---|---|
| OpenAlex | 250+ juta karya ilmiah; **perlu kunci API gratis** agar jatahnya 10.000/hari |
| Crossref | metadata DOI, sangat lengkap untuk jurnal |
| DOAJ | jurnal akses terbuka |
| OpenAIRE | repositori & hasil penelitian Eropa |
| arXiv | preprint (tema berbahasa Inggris) |
| Semantic Scholar | butuh kunci API agar tidak kena batas laju (HTTP 429) |

Semua sumber gratis. Yang memerlukan kunci: OpenAlex (didaftar di
<https://openalex.org>) dan Semantic Scholar (<https://www.semanticscholar.org/product/api>).

## Apa yang dihasilkan

Satu file Excel berisi: judul, penulis, tahun, jurnal, jenis dokumen, DOI, tautan,
jumlah sitasi, potongan abstrak, asal database, dan penanda keterkaitan
(**persis / berkaitan / kemiripan / teori**).

Fitur penting:

- **Blok "teori"** (15 baris terakhir, ungu): buku/bab buku/artikel review untuk
  landasan teori Bab 2, boleh lebih tua dari batas tahun.
- **`cek_tautan.py`**: menambahkan kolom Status Link (OK / DIBLOKIR / HILANG / GAGAL)
  dan Link Alternatif (Google Scholar).
- **`cari_gabungan.py`**: satu file Excel berisi lembar **Nasional** + **Internasional**
  + lembar **Cara Baca**.
- **`nilai_isi.py`**: menilai kemiripan berdasarkan **isi artikel** (bukan cuma kata kunci
  judul), menambah kolom *Skor Isi (%)*, *Dasar Penilaian*, dan *Link Teks Penuh*.
  **5 artikel teratas tiap lembar otomatis dicarikan teks penuhnya** (PDF atau HTML).
- **`--simpan-pdf`**: berkas **PDF asli** 5 artikel teratas itu langsung diunduh ke
  satu folder (`Nasional/01 - Judul.pdf`, `Internasional/01 - Judul.pdf`, dst.).

## Cara pakai

Cari biasa (satu tema, 100 artikel):

```bash
pip install openpyxl certifi
python scripts/cari_jurnal.py --tema "digitalisasi arsip" --dari 2016 --keluaran hasil.xlsx
```

Cari dua lembar sekaligus (Nasional + Internasional):

```bash
python scripts/cari_gabungan.py --tema-id "digitalisasi arsip" --tema-en "archive digitization" \
    --dari 2016 --keluaran hasil-gabungan.xlsx
```

Periksa semua tautan setelahnya:

```bash
python scripts/cek_tautan.py --file hasil-gabungan.xlsx
```

Nilai kemiripan dari isi artikel **+ unduh PDF 5 teratas** (dijalankan sesudah `cek_tautan.py`):

```bash
python scripts/nilai_isi.py --file hasil-gabungan.xlsx \
    --tema-id "digitalisasi arsip" --tema-en "archive digitization" \
    --atas 5 --simpan-pdf "PDF-hasil"
```

Sekali jalan, skrip ini mengerjakan sendiri tanpa langkah tambahan:

1. **5 artikel teratas tiap lembar** (Nasional & Internasional) dicari teks penuhnya lewat
   semua jalur: OpenAlex, Unpaywall, Semantic Scholar, arXiv, halaman artikel,
   teks HTML, salinan repositori (OpenAIRE), dan CORE bila kuncinya ada.
2. Teksnya dipakai menghitung *Skor Isi (%)*; kalau semua jalur gagal, ditandai
   `Tak Ada Teks Penuh` dan tautan halamannya diisi.
3. Dengan `--simpan-pdf`, **berkas .pdf aslinya diunduh** ke
   `PDF-hasil/Nasional/01 - Judul.pdf` (hanya `--atas` baris teratas tiap lembar).

| Opsi | Arti |
|---|---|
| `--atas N` | jumlah artikel teratas tiap lembar yang dicari teks penuhnya (bawaan **5**; `0` = matikan) |
| `--simpan-pdf [FOLDER]` | simpan PDF asli baris teratas ke `FOLDER`; tanpa nilai → folder `Teks-Penuh` di samping file Excel |
| `--maks N` | batasi jumlah baris yang dinilai (mis. 6 untuk uji cepat) |
| `--urut` | urutkan ulang tiap lembar: Skor Isi tertinggi dulu |
| `--tanpa-pdf` | jangan unduh PDF sama sekali (hanya abstrak) |

> Tanpa `--simpan-pdf` skrip tetap bekerja — teksnya diambil untuk penilaian, tetapi
> tidak disimpan sebagai berkas .pdf.

Jenjang *Dasar Penilaian*: `Isi Penuh` > `Bab Hasil` > `Abstrak` > `Judul+Topik`.
Artikel teratas yang tidak punya versi terbuka ditandai `Tak Ada Teks Penuh`
(skornya dari abstrak, link halamannya diisi di kolom *Link Teks Penuh*).

Opsi yang sering dipakai:

| Opsi | Arti |
|---|---|
| `--dari` / `--sampai` | rentang tahun |
| `--jumlah` | batas total artikel (bawaan 100) |
| `--bahasa en\|id\|semua` | saring bahasa |
| `--jenis jurnal\|penelitian\|semua` | jenis dokumen |
| `--teori N` | jatah baris landasan teori (`0` = tanpa teori) |
| `--sumber openalex,crossref,...` | pilih sumber tertentu |

> **Penting:** kalau minta hasil internasional, temanya harus ditulis dalam bahasa
> Inggris. Tema Indonesia + `--bahasa en` akan menghasilkan 0 artikel.

## Memasang kunci API

Kunci **tidak boleh** ditulis di dalam kode. Simpan di salah satu tempat ini:

1. Variabel lingkungan: `OPENALEX_API_KEY`, `SEMANTIC_SCHOLAR_API_KEY`, `CORE_API_KEY`
2. Berkas di folder skill ini: `kunci-openalex.txt`, `kunci-s2.txt`, `kunci-core.txt`
   (satu baris berisi kunci; baris berawalan `#` diabaikan)

Berkas `kunci-*.txt` sudah masuk `.gitignore`, jadi aman dari unggahan.
Tanpa kunci pun skrip tetap jalan — hanya lebih sering terkena batas laju.

Untuk jalur Unpaywall, isi alamat email di `email-unpaywall.txt` (sudah masuk `.gitignore`).
Jalur CORE hanya aktif bila `kunci-core.txt` terisi (daftar gratis di
<https://core.ac.uk/services/api>); tanpa itu jalur CORE dilewati dan jalur lain tetap jalan.

## Catatan

- Semantic Scholar sering membalas **429 Too Many Requests** (jatah berbagi semua
  pengguna tanpa kunci). Skrip melewatinya otomatis dan tetap memakai 5 sumber lain.
- Garuda & Neliti memblokir permintaan otomatis, jadi tidak dipakai.
- **Sci-Hub tidak dipakai**: menyalin artikel berbayar tanpa izin penerbit melanggar hak
  cipta. Jalur yang dipakai hanya sumber resmi/terbuka; kalau teks penuh tidak tersedia,
  artikel ditandai `Tak Ada Teks Penuh` beserta tautan halaman untuk dibuka manual
  (atau diakses lewat perpustakaan/penulis).
- Teks PDF/HTML yang sudah diunduh disimpan di `cache-teks/` (boleh dihapus, dibuat ulang
  otomatis). Batas per artikel: 10 MB, 20 detik.
- Python 3.10+ ; hanya butuh pustaka standar + `openpyxl` (dan `certifi` untuk arXiv).

## Lisensi

MIT — lihat [LICENSE](LICENSE).
