#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""cari_gabungan.py - satu file Excel, dua lembar: NASIONAL (Indonesia) + INTERNASIONAL (Inggris).

Pemakaian:
  python cari_gabungan.py --tema-id "digitalisasi arsip daerah" \
      --tema-en "archive digitization local government records management" \
      --dari 2016 --sampai 2026 --jumlah 100 \
      --keluaran "D:/DATA 2026/PENELITIAN S2/cari-jurnal-digitalisasi-arsip.xlsx"

Isi file:
  Lembar 1  "Nasional"      : tema Indonesia, hanya artikel berbahasa Indonesia
  Lembar 2  "Internasional" : tema Inggris, hanya artikel berbahasa Inggris
  Lembar 3  "Cara Baca"     : petunjuk warna & kolom
"""
import argparse
import os
import re
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cari_jurnal as C  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description="Cari bahan penelitian: nasional + internasional dalam 1 file.")
    ap.add_argument("--tema-id", required=True, help="tema/judul dalam Bahasa Indonesia")
    ap.add_argument("--tema-en", default="", help="tema yang sama dalam Bahasa Inggris (untuk lembar Internasional)")
    ap.add_argument("--dari", type=int, default=None)
    ap.add_argument("--sampai", type=int, default=None)
    ap.add_argument("--jumlah", type=int, default=100, help="batas baris TIAP lembar (bawaan 100)")
    ap.add_argument("--teori", type=int, default=15, help="jatah baris teori tiap lembar (bawaan 15)")
    ap.add_argument("--jenis", default="semua")
    ap.add_argument("--sumber", default="openalex,crossref,doaj,openaire,arxiv,s2,teori")
    ap.add_argument("--keluaran", default=None)
    a = ap.parse_args()

    sampai = a.sampai or datetime.now().year
    dari = a.dari or (sampai - 9)
    daftar = [s.strip().lower() for s in a.sumber.split(",") if s.strip()]
    out = a.keluaran or ("cari-jurnal-%s.xlsx" % re.sub(r"[^0-9A-Za-z]+", "-", a.tema_id).strip("-")[:40])

    from openpyxl import Workbook
    wb = Workbook()
    wb.remove(wb.active)

    print("=== LEMBAR 1: NASIONAL (bahasa Indonesia)")
    print("Tema   : %s" % a.tema_id)
    rows_id, ps_id = C.cari(a.tema_id, dari, sampai, a.jumlah, daftar, a.jenis, a.teori, "id")
    C.isi_sheet(wb.create_sheet("Nasional"), rows_id, a.tema_id, dari, sampai, ps_id, "Nasional")

    ps_gabung = dict(ps_id)
    if a.tema_en:
        print("\n=== LEMBAR 2: INTERNASIONAL (bahasa Inggris)")
        print("Tema   : %s" % a.tema_en)
        rows_en, ps_en = C.cari(a.tema_en, dari, sampai, a.jumlah, daftar, a.jenis, a.teori, "en",
                                hanya_internasional=True)
        C.isi_sheet(wb.create_sheet("Internasional"), rows_en, a.tema_en, dari, sampai, ps_en,
                    "Internasional")
        for k, v in ps_en.items():
            ps_gabung["%s (en)" % k] = v
    else:
        print("\n(tema Inggris tidak diberikan -> lembar Internasional dilewati)")

    C.tulis_cara_baca(wb, ps_gabung)

    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    wb.save(out)
    print("\nSELESAI -> %s" % out)
    print("  Lembar 'Nasional'      : %d baris" % len(rows_id))
    if a.tema_en:
        print("  Lembar 'Internasional' : %d baris" % len(rows_en))
    print("\nJangan lupa jalankan cek_tautan.py untuk memeriksa semua tautan.")


if __name__ == "__main__":
    main()
