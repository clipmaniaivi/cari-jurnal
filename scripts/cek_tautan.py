#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""cek_tautan.py - periksa apakah tautan/DOI pada file Excel cari-jurnal masih bisa dibuka.

Pemakaian:
  python cek_tautan.py --file "D:/DATA 2026/PENELITIAN S2/cari-jurnal-xxx.xlsx"

Yang dilakukan:
  * Membuka tautan tiap baris (HEAD, kalau gagal pakai GET) lalu mencatat statusnya.
  * Menambah 2 kolom di kanan: "Status Link" dan "Link Alternatif".
  * "Link Alternatif" = pencarian judul di Google Scholar (selalu bisa dibuka manual).
Status yang dicatat:
  OK          = bisa dibuka
  DIBLOKIR    = 401/403 (situs menolak bot; biasanya tetap bisa dibuka di browser)
  HILANG      = 404/410 (alamat mati)
  GAGAL       = tidak ada koneksi / domain mati (paling penting untuk diketahui)
"""
import argparse
import concurrent.futures as cf
import ssl
import urllib.error
import urllib.parse
import urllib.request

try:
    import certifi
    CTX = ssl.create_default_context(cafile=certifi.where())
except Exception:
    CTX = ssl.create_default_context()

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/125.0 Safari/537.36")


def cek_satu(url):
    if not url or not str(url).startswith("http"):
        return "TIDAK ADA LINK"
    for method in ("HEAD", "GET"):
        try:
            req = urllib.request.Request(url, method=method, headers={
                "User-Agent": UA, "Accept": "text/html,application/xhtml+xml,*/*;q=0.8"})
            with urllib.request.urlopen(req, timeout=25, context=CTX) as r:
                if r.status < 400:
                    return "OK"
        except urllib.error.HTTPError as e:
            if e.code in (401, 403, 429):
                return "DIBLOKIR (%d)" % e.code
            if e.code in (404, 410):
                return "HILANG (%d)" % e.code
            if method == "GET":
                return "DIBLOKIR (%d)" % e.code
        except Exception:
            if method == "GET":
                return "GAGAL"
    return "GAGAL"


def scholar(judul):
    return "https://scholar.google.com/scholar?q=" + urllib.parse.quote(judul[:200])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", required=True, help="file Excel hasil cari-jurnal")
    ap.add_argument("--maks", type=int, default=100, help="maks baris yang diperiksa")
    a = ap.parse_args()

    from openpyxl import load_workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    wb = load_workbook(a.file)
    # periksa SEMUA lembar yang punya tabel (mis. 'Nasional' dan 'Internasional')
    for ws in list(wb.worksheets):
        if periksa_sheet(ws, a.maks):
            print("  ^ selesai lembar: %s" % ws.title)
    wb.save(a.file)
    print("\nFile sudah diperbarui: %s" % a.file)
    print("Catatan: DIBLOKIR = situs menolak bot (biasanya tetap bisa dibuka di browser);")
    print("         HILANG/GAGAL = alamat mati -> pakai kolom 'Link Alternatif' (Google Scholar).")


def periksa_sheet(ws, maks):
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    from collections import Counter

    r0 = None
    kolom = {}
    for r in range(1, 12):
        for c in range(1, 20):
            v = ws.cell(row=r, column=c).value
            if v == "No":
                r0 = r
                for cc in range(1, 25):
                    h = ws.cell(row=r, column=cc).value
                    if h:
                        kolom[str(h).strip()] = cc
                break
        if r0:
            break
    if not r0:
        return False

    c_tautan = kolom.get("Tautan")
    c_judul = kolom.get("Judul")
    c_status = kolom.get("Status Link") or (max(kolom.values()) + 1)
    c_alt = kolom.get("Link Alternatif") or (c_status + 1)

    for c, nama in ((c_status, "Status Link"), (c_alt, "Link Alternatif")):
        cell = ws.cell(row=r0, column=c, value=nama)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F4E79")
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    baris = list(range(r0 + 1, min(ws.max_row, r0 + maks) + 1))
    pekerjaan = []
    for r in baris:
        url = ws.cell(row=r, column=c_tautan).value if c_tautan else None
        judul = ws.cell(row=r, column=c_judul).value if c_judul else ""
        if not url:
            doi = ws.cell(row=r, column=kolom.get("DOI", 0)).value if kolom.get("DOI") else None
            url = ("https://doi.org/" + str(doi)) if doi else None
        pekerjaan.append((r, url, judul))

    print("Lembar '%s': memeriksa %d tautan ..." % (ws.title, len(pekerjaan)))
    hasil = {}
    with cf.ThreadPoolExecutor(max_workers=8) as ex:
        fut = {ex.submit(cek_satu, url): (r, judul) for r, url, judul in pekerjaan}
        for f in cf.as_completed(fut):
            r, judul = fut[f]
            try:
                hasil[r] = f.result()
            except Exception:
                hasil[r] = "GAGAL"

    warna = {"OK": "C6EFCE", "DIBLOKIR": "FFF2CC", "HILANG": "FFC7CE", "GAGAL": "FFC7CE",
             "TIDAK": "EDEDED"}
    hitung = Counter()
    for r, url, judul in pekerjaan:
        st = hasil.get(r, "GAGAL")
        hitung[st.split(" ")[0]] += 1
        cs = ws.cell(row=r, column=c_status, value=st)
        cs.alignment = Alignment(horizontal="center", vertical="top")
        for k, w in warna.items():
            if st.startswith(k):
                cs.fill = PatternFill("solid", fgColor=w)
        ca = ws.cell(row=r, column=c_alt, value=scholar(judul or ""))
        ca.hyperlink = ca.value
        ca.font = Font(color="0563C1", underline="single", size=9)

    ws.column_dimensions[get_column_letter(c_status)].width = 15
    ws.column_dimensions[get_column_letter(c_alt)].width = 42

    for k, v in hitung.most_common():
        print("    %-10s : %d" % (k, v))
    return True


if __name__ == "__main__":
    main()
