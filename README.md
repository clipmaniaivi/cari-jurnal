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

1. Variabel lingkungan: `OPENALEX_API_KEY`, `SEMANTIC_SCHOLAR_API_KEY`
2. Berkas di folder skill ini: `kunci-openalex.txt`, `kunci-s2.txt`
   (satu baris berisi kunci; baris berawalan `#` diabaikan)

Berkas `kunci-*.txt` sudah masuk `.gitignore`, jadi aman dari unggahan.

Tanpa kunci pun skrip tetap jalan — hanya lebih sering terkena batas laju.

## Catatan

- Semantic Scholar sering membalas **429 Too Many Requests** (jatah berbagi semua
  pengguna tanpa kunci). Skrip melewatinya otomatis dan tetap memakai 5 sumber lain.
- Garuda & Neliti memblokir permintaan otomatis, jadi tidak dipakai.
- Python 3.10+ ; hanya butuh pustaka standar + `openpyxl` (dan `certifi` untuk arXiv).

## Lisensi

MIT — lihat [LICENSE](LICENSE).
