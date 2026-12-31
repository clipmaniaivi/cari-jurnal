#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""cari_jurnal.py - cari bahan penelitian dari 6 basis data ilmiah gratis.

Contoh:
  python cari_jurnal.py --tema "digitalisasi arsip daerah" --dari 2016 --sampai 2026 --jumlah 25
  python cari_jurnal.py --tema "kualitas layanan perpustakaan" --dari 2018 --sumber openalex,doaj

Sumber (semua gratis, tanpa kunci API):
  openalex | crossref | doaj | openaire | arxiv | s2 (Semantic Scholar)
"""
import argparse
import os
import re
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sumber as S  # noqa: E402

URUT_KAIT = {"persis": 0, "berkaitan": 1, "kemiripan": 2, "teori": 3}


def skor_relevansi(n, kws):
    """Skor 0-100: kata kunci tema muncul di judul (bobot 3) atau abstrak (bobot 1)."""
    if not kws:
        return 0
    judul = (n.get("judul") or "").lower()
    abs_ = (n.get("abstrak") or "").lower()
    kws = list(dict.fromkeys(kws))
    tot = 3 * len(kws)
    hit = 0
    for w in kws:
        if w in judul:
            hit += 3
        elif w in abs_:
            hit += 1
    return int(round(100.0 * hit / tot))


def kunci_doi(n):
    return ("doi:" + n["doi"].lower()) if n["doi"] else None


def rapikan_judul(j):
    return re.sub(r"[^0-9a-z]+", "", (j or "").lower())[:70]


def jenis_diizinkan(pilihan):
    """'semua' (bawaan) = jurnal + disertasi/tesis + prosiding + preprint + laporan + buku.
    'jurnal' = hanya artikel jurnal/review. Bisa juga daftar: 'dissertation,report'."""
    p = (pilihan or "semua").strip().lower()
    if p in ("semua", "all", ""):
        return set(S.JENIS_JURNAL) | set(S.JENIS_LAIN)
    if p in ("jurnal", "journal", "artikel"):
        return set(S.JENIS_JURNAL)
    if p in ("penelitian", "riset", "research", "tesis"):
        return set(S.JENIS_LAIN)
    return {x.strip() for x in p.split(",") if x.strip()}


PENANDA_ID = ("universitas", "sekolah tinggi", "politeknik", "akademi", "uin ", "stai", "stie",
              "negeri", "kementerian", "dinas ", "jurnal ", "indonesia")


def cari(tema, dari, sampai, jumlah, daftar_sumber, jenis="semua", kuota_teori=15, bahasa="semua",
         hanya_internasional=False):
    kws = S.kata_kunci(tema)
    boleh = jenis_diizinkan(jenis)
    S.set_bahasa(bahasa)
    dibuang = 0
    dibuang_bahasa = 0
    dibuang_negara = 0
    hasil, terlihat_doi, terlihat_judul = [], set(), set()
    jumlah_per_sumber = {}

    for nama in daftar_sumber:
        fn = S.SUMBER.get(nama)
        if not fn:
            print("  ? sumber tidak dikenal: %s" % nama)
            continue
        try:
            rows = fn(tema, dari, sampai, jumlah) or []
        except Exception as e:  # noqa
            print("  ! %s error: %s" % (nama, str(e)[:70]))
            rows = []
        baru = 0
        for n in rows:
            if not n.get("judul") or not n.get("tahun"):
                continue
            try:
                th = int(n["tahun"])
            except Exception:
                continue
            n["tahun"] = th
            if not (th <= sampai):        # terlalu baru -> buang
                continue
            if not n.get("bebas_tahun") and th < dari:
                continue                  # teori klasik boleh lebih tua dari --dari
            if n.get("bebas_tahun") and th < dari - 25:
                continue                  # ... tapi maksimal 25 tahun sebelum --dari
            jns = (n.get("jenis") or "").strip().lower()
            if jns in S.JENIS_BUANG or (jns and jns not in boleh):
                dibuang += 1
                continue
            n["jenis_label"] = S.label_jenis(jns)
            # saringan bahasa: pakai pendeteksi sendiri (kolom bahasa OpenAlex sering keliru:
            # jurnal Indonesia banyak ditandai 'en'), jadi berlaku untuk SEMUA sumber.
            if S.BAHASA:
                if S.deteksi_bahasa(n["judul"], n["abstrak"]) != S.BAHASA:
                    dibuang_bahasa += 1
                    continue
            # lembar internasional: buang terbitan Indonesia (bukan cuma masalah bahasa)
            if hanya_internasional:
                neg = (n.get("negara") or "").upper()
                jr = (n.get("jurnal") or "").lower()
                if neg == "ID" or any(t in jr for t in PENANDA_ID):
                    dibuang_negara += 1
                    continue
            kd, kj = kunci_doi(n), rapikan_judul(n["judul"])
            if (kd and kd in terlihat_doi) or (kj and kj in terlihat_judul):
                continue
            if kd:
                terlihat_doi.add(kd)
            if kj:
                terlihat_judul.add(kj)
            if n["kait"] not in ("kemiripan", "teori"):
                n["kait"] = "persis" if S.judul_persis(n["judul"], kws) else "berkaitan"
            n["skor"] = skor_relevansi(n, kws)
            hasil.append(n)
            baru += 1
        jumlah_per_sumber[nama] = baru
        print("   %-12s : %d artikel" % (nama, baru))

    # urutan: keterkaitan dulu (skor), BUKAN asal database
    # pisahkan blok teori supaya selalu dapat jatah (skornya biasanya 0 karena judulnya beda kata)
    teori = [r for r in hasil if r["kait"] == "teori"]
    biasa = [r for r in hasil if r["kait"] != "teori"]
    teori.sort(key=lambda r: -(r["sitasi"] or 0))
    biasa.sort(key=lambda r: (-r["skor"], URUT_KAIT.get(r["kait"], 9), -(r["sitasi"] or 0)))

    jatah_teori = min(kuota_teori, len(teori))
    ambil_biasa = max(0, jumlah - jatah_teori)
    akhir = biasa[:ambil_biasa] + teori[:jatah_teori]
    if "openalex" in jumlah_per_sumber and not jumlah_per_sumber.get("openalex"):
        print("   PERHATIAN: OpenAlex tidak memberi hasil (batas laju / jatah harian habis).")
        print("              Hasil jadi lebih sedikit & blok teori kosong.")
        print("              Pasang kunci API OpenAlex gratis di: %s" % getattr(S, "file_kunci", lambda: "")())
    print("   total terkumpul %d dokumen (dibuang %d bukan bahan penelitian, %d salah bahasa, "
          "%d terbitan Indonesia)" % (len(hasil), dibuang, dibuang_bahasa, dibuang_negara))
    print("   diambil %d: %d bahan + %d teori" % (len(akhir), len(akhir) - jatah_teori, jatah_teori))
    return akhir, jumlah_per_sumber


def isi_sheet(ws, rows, tema, dari, sampai, per_sumber, judul_sheet="Hasil Pencarian"):
    """Tulis satu lembar hasil pencarian ke objek worksheet."""
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    ws.title = judul_sheet

    ws["A1"] = "PENCARIAN BAHAN PENELITIAN - %s" % judul_sheet.upper()
    ws["A1"].font = Font(bold=True, size=14)
    ws["A2"] = "Tema/Judul: %s" % tema
    ws["A3"] = "Rentang tahun: %s - %s" % (dari, sampai)
    ws["A4"] = "Dibuat: %s  |  %d artikel  |  Sumber: %s" % (
        datetime.now().strftime("%d-%m-%Y %H:%M"), len(rows),
        ", ".join("%s(%d)" % (k, v) for k, v in per_sumber.items() if v))
    for c in ("A2", "A3", "A4"):
        ws[c].font = Font(italic=True, size=10)

    head = ["No", "Judul", "Penulis", "Tahun", "Jurnal/Penerbit", "Negara", "Jenis Dokumen",
            "DOI", "Tautan", "Sitasi", "Keterkaitan", "Skor (%)", "Asal Data", "Open Access",
            "Bahasa", "Abstrak (potongan)"]
    r0 = 6
    for j, h in enumerate(head, 1):
        c = ws.cell(row=r0, column=j, value=h)
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="1F4E79")
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    warna = {"persis": "C6EFCE", "berkaitan": "FFF2CC", "kemiripan": "DDEBF7",
             "teori": "E4D7F5"}
    for i, n in enumerate(rows, 1):
        r = r0 + i
        bh = (n.get("bahasa") or S.deteksi_bahasa(n["judul"], n["abstrak"]) or "").lower()[:2]
        bh = {"en": "Inggris", "id": "Indonesia"}.get(bh, bh.upper() or "-")
        vals = [i, n["judul"], n["penulis"], n["tahun"], n["jurnal"],
                n.get("negara") or "", n.get("jenis_label") or n["jenis"], n["doi"],
                n["tautan"], n["sitasi"], n["kait"], n.get("skor", 0), n["asal"],
                "Ya" if n["oa"] else "", bh, n["abstrak"]]
        for j, v in enumerate(vals, 1):
            c = ws.cell(row=r, column=j, value=v)
            c.alignment = Alignment(vertical="top", wrap_text=j in (2, 3, 5, 16))
            if j in (6, 12):
                c.alignment = Alignment(horizontal="center", vertical="top")
        ws.cell(row=r, column=11).fill = PatternFill("solid", fgColor=warna.get(n["kait"], "FFFFFF"))
        link = n["tautan"] if str(n.get("tautan", "")).startswith("http") else None
        if not link:   # tidak ada DOI/URL -> beri link pencarian Google Scholar
            from urllib.parse import quote
            link = "https://scholar.google.com/scholar?q=" + quote((n["judul"] or "")[:200])
            ws.cell(row=r, column=9, value=link)
        c = ws.cell(row=r, column=9)
        c.hyperlink = link
        c.font = Font(color="0563C1", underline="single")

    for col, w in zip(range(1, 17),
                      [5, 55, 26, 8, 28, 9, 12, 26, 30, 8, 13, 10, 16, 12, 11, 60]):
        ws.column_dimensions[get_column_letter(col)].width = w
    ws.freeze_panes = "A7"
    ws.auto_filter.ref = "A%d:P%d" % (r0, r0 + len(rows))

def tulis_cara_baca(wb, per_sumber):
    """Tambah lembar petunjuk 'Cara Baca'."""
    from openpyxl.styles import Font

    ws2 = wb.create_sheet("Cara Baca")
    teks = [
        "Urutan daftar: Skor (%) dari yang paling tinggi - asal database tidak diutamakan.",
        "  Skor 100 = semua kata kunci tema ada di judul; semakin kecil semakin longgar.",
        "",
        "Arti kolom 'Keterkaitan' (warnanya):",
        "  persis     = judul memuat hampir semua kata kunci tema (hijau)  -> rujukan utama",
        "  berkaitan  = topik berhubungan tetapi judulnya lain (kuning)    -> pelengkap",
        "  kemiripan  = artikel 'related works' OpenAlex (biru)            -> perluas Bab 2",
        "  teori      = buku/bab buku/review & artikel klasik paling banyak dikutip (ungu)",
        "               untuk kerangka teori (landasan teori) Bab 2, boleh tahun lebih tua",
        "               dan SELALU dapat jatah 15 baris terakhir walau skornya kecil",
        "               (diurutkan dari yang paling banyak dikutip).",
        "",
        "Kolom 'Asal Data' = database tempat artikel ditemukan:",
        "  OpenAlex, Crossref, DOAJ, OpenAIRE, arXiv, Semantic Scholar.",
        "  Semua gratis dan tanpa kunci API. DOI bisa dobel walau judulnya sama dari sumber lain,",
        "  karena itu duplikat sudah dibuang otomatis.",
        "",
        "Cara pakai hasil:",
        "  1. Saring dulu yang 'persis' (hijau).",
        "  2. Tambah 'kemiripan' (biru) untuk memperluas Bab 2.",
        "  3. Selalu cek DOI/link sebelum dikutip - abstrak hanya potongan, bisa keliru.",
        "",
        "Jumlah artikel per sumber pada pencarian ini:",
    ] + ["  %-18s : %d" % (k, v) for k, v in per_sumber.items()] + [
        "",
        "Jenis dokumen yang ikut (lihat kolom 'Jenis Dokumen'):",
        "  Artikel Jurnal, Artikel Review, Disertasi/Tesis, Prosiding, Preprint,",
        "  Laporan Penelitian, Bab Buku, Buku.",
        "  Jenis lain (editorial, dataset, paratext, dll) dibuang otomatis.",
    ]
    for i, t in enumerate(teks, 1):
        ws2.cell(row=i, column=1, value=t)
    ws2.cell(row=1, column=1).font = Font(bold=True)
    ws2.column_dimensions["A"].width = 95


def buat_excel(rows, tema, dari, sampai, per_sumber, path):
    """Satu tema -> satu file, satu lembar hasil + lembar Cara Baca."""
    from openpyxl import Workbook

    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    wb = Workbook()
    isi_sheet(wb.active, rows, tema, dari, sampai, per_sumber)
    tulis_cara_baca(wb, per_sumber)
    wb.save(path)


def main():
    ap = argparse.ArgumentParser(description="Cari bahan penelitian berdasarkan tema/judul.")
    ap.add_argument("--tema", "--judul", dest="tema", required=True)
    ap.add_argument("--dari", type=int, default=None, help="tahun paling tua, mis. 2016")
    ap.add_argument("--sampai", type=int, default=None, help="tahun terbaru (bawaan: tahun ini)")
    ap.add_argument("--jumlah", type=int, default=100, help="batas total artikel (bawaan 100)")
    ap.add_argument("--sumber", default="openalex,crossref,doaj,openaire,arxiv,s2,teori",
                    help="daftar sumber dipisah koma (bawaan: semua)")
    ap.add_argument("--internasional", action="store_true",
                    help="buang terbitan Indonesia (jurnal negara ID / nama jurnal Indonesia)")
    ap.add_argument("--bahasa", default="semua",
                    help="semua (bawaan) | en = internasional (Inggris) | id = Indonesia")
    ap.add_argument("--teori", type=int, default=15,
                    help="jatah slot khusus teori/landasan teori (bawaan 15, 0 = tanpa teori)")
    ap.add_argument("--jenis", default="semua",
                    help="semua (bawaan) | jurnal | penelitian | atau daftar: dissertation,report")
    ap.add_argument("--keluaran", default=None, help="path file Excel")
    a = ap.parse_args()

    sampai = a.sampai or datetime.now().year
    dari = a.dari or (sampai - 9)
    daftar = [s.strip().lower() for s in a.sumber.split(",") if s.strip()]
    out = a.keluaran or ("cari-jurnal-%s.xlsx" % re.sub(r"[^0-9A-Za-z]+", "-", a.tema).strip("-")[:50])

    print("Tema   : %s\nTahun  : %d - %d\nSumber : %s\nJenis  : %s\nBahasa : %s\nMencari ..."
          % (a.tema, dari, sampai, ", ".join(daftar), a.jenis, a.bahasa))
    rows, per_sumber = cari(a.tema, dari, sampai, a.jumlah, daftar, a.jenis, a.teori, a.bahasa,
                            a.internasional)
    buat_excel(rows, a.tema, dari, sampai, per_sumber, out)

    print("\nSELESAI -> %s" % out)
    print("Total %d artikel | persis=%d berkaitan=%d kemiripan=%d teori=%d" % (
        len(rows), sum(1 for r in rows if r["kait"] == "persis"),
        sum(1 for r in rows if r["kait"] == "berkaitan"),
        sum(1 for r in rows if r["kait"] == "kemiripan"),
        sum(1 for r in rows if r["kait"] == "teori")))
    for r in rows[:10]:
        print("  [%s|%s|%s|%s] %s" % (r["tahun"], r.get("jenis_label", ""), r["kait"],
                                     r["asal"], r["judul"][:70]))


if __name__ == "__main__":
    main()
