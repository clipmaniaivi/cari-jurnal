#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""nilai_isi.py - nilai kemiripan artikel dengan tema memakai ISI terbitan (berjenjang).

Pemakaian:
  python nilai_isi.py --file "D:/DATA 2026/PENELITIAN S2/cari-jurnal-xxx.xlsx" \
      --tema-id "digitalisasi arsip daerah" \
      --tema-en "archive digitization local government records management" \
      [--keluaran "file-baru.xlsx"] [--maks 100] [--urut]

Alur penilaian tiap artikel (berjenjang, berhenti di tahap pertama yang berhasil):
  4 = Isi Penuh   : PDF open access, seluruh isi (daftar pustaka dibuang)
  3 = Bab Hasil   : hanya bagian hasil / pembahasan / kesimpulan dari PDF
  2 = Abstrak     : abstrak utuh dari OpenAlex (cadangan: kolom Abstrak di Excel)
  1 = Judul+Topik : judul + topik & kata kunci OpenAlex

Yang ditambah ke Excel: kolom "Skor Isi (%)" dan "Dasar Penilaian".
Tidak memakai credit FreePi: data dari API gratis, teks diolah sendiri oleh skrip.
"""
import argparse
import concurrent.futures as cf
import hashlib
import io
import json
import os
import re
import ssl
import sys
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sumber as S          # noqa: E402  (kunci OpenAlex + pembaca JSON)

CACHE = os.path.abspath(os.path.join(HERE, "..", "cache-teks"))
UA = "cari-jurnal-skill/1.0 (nilai-isi)"
TIMEOUT = 20
MAKS_MB = 10

try:
    import certifi
    CTX = ssl.create_default_context(cafile=certifi.where())
except Exception:
    CTX = ssl.create_default_context()


# ------------------------------------------------------------------ cache
def _fname(kunci):
    return hashlib.md5(kunci.encode("utf-8", "replace")).hexdigest()


def _baca(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def _tulis(path, data):
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
    except Exception:
        pass


# ------------------------------------------------------------------ metadata OpenAlex
def meta_artikel(judul, doi):
    """Ambil URL PDF, topik/kata kunci, dan abstrak utuh dari OpenAlex."""
    kunci = (doi or "") + "|" + (judul or "")[:120]
    path = os.path.join(CACHE, "meta-%s.json" % _fname(kunci))
    d = _baca(path)
    if isinstance(d, dict):
        return d
    hasil = {"pdf": [], "istilah": [], "abstrak": ""}
    url = ""
    if doi:
        url = "https://api.openalex.org/works/doi:" + urllib.parse.quote(doi, safe="")
    elif judul:
        url = "https://api.openalex.org/works?" + urllib.parse.urlencode(
            {"search": judul, "per_page": 1})
    w = {}
    if url:
        try:
            d = json.loads(S.get(url, tries=2) or "{}")
        except Exception:
            d = {}
        w = d if d.get("id") else ((d.get("results") or [{}])[0] if d.get("results") else {})
    for loc in ([w.get("best_oa_location") or {}] + list(w.get("locations") or [])):
        u = (loc or {}).get("pdf_url") or ""
        if u and u not in hasil["pdf"]:
            hasil["pdf"].append(u)
    for daftar in ("topics", "keywords", "concepts"):
        for t in (w.get(daftar) or []):
            nm = (t.get("display_name") or "").strip()
            if nm:
                hasil["istilah"].append(nm)
    inv = w.get("abstract_inverted_index")
    if inv:
        try:
            hasil["abstrak"] = S.abstract_dari_inverted(inv)
        except Exception:
            hasil["abstrak"] = ""
    _tulis(path, hasil)
    return hasil


# ------------------------------------------------------------------ teks PDF
def _ekstrak(blob):
    teks = ""
    try:
        import pymupdf
        doc = pymupdf.open(stream=blob, filetype="pdf")
        teks = "\n".join(p.get_text() for p in doc)
        doc.close()
    except Exception:
        try:
            from pypdf import PdfReader
            r = PdfReader(io.BytesIO(blob))
            teks = "\n".join((p.extract_text() or "") for p in r.pages)
        except Exception:
            return ""
    return re.sub(r"[ \t]+", " ", teks or "")


def blob_dari_url(url):
    """Unduh berkas mentah; kembalikan bytes PDF (kosong kalau bukan PDF / gagal).

    Berkas asli disimpan di cache (`raw-*.pdf`) supaya tidak diunduh dua kali.
    """
    path = os.path.join(CACHE, "raw-%s.pdf" % _fname(url))
    if os.path.exists(path):
        try:
            with open(path, "rb") as f:
                return f.read()
        except Exception:
            pass
    blob = b""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA,
                                                   "Accept": "application/pdf,*/*"})
        with urllib.request.urlopen(req, timeout=TIMEOUT, context=CTX) as r:
            blob = r.read(MAKS_MB * 1024 * 1024 + 1)
    except Exception:
        blob = b""
    if not (0 < len(blob) <= MAKS_MB * 1024 * 1024) or b"%PDF" not in blob[:1024]:
        return b""
    try:
        os.makedirs(CACHE, exist_ok=True)
        with open(path, "wb") as f:
            f.write(blob)
    except Exception:
        pass
    return blob


def teks_dari_pdf(url):
    path = os.path.join(CACHE, "pdf-%s.json" % _fname(url))
    d = _baca(path)
    if isinstance(d, dict):
        return d.get("teks", "")
    blob = blob_dari_url(url)
    teks = _ekstrak(blob) if blob else ""
    _tulis(path, {"teks": teks})
    return teks


def nama_aman(teks, maks=70):
    """Bersihkan judul supaya aman dipakai sebagai nama berkas/folder."""
    t = re.sub(r'[\\/:*?"<>|\r\n\t]+', " ", teks or "")
    t = re.sub(r"\s+", " ", t).strip(" .")
    return (t[:maks].strip(" .") or "tanpa-judul")


# ---------------------------------------------------- jalur tambahan (artikel teratas)
def _email():
    """Email untuk Unpaywall (wajib diisi); berkas email-unpaywall.txt atau env."""
    e = os.environ.get("UNPAYWALL_EMAIL", "").strip()
    if not e:
        p = os.path.abspath(os.path.join(HERE, "..", "email-unpaywall.txt"))
        try:
            if os.path.exists(p):
                for baris in open(p, encoding="utf-8"):
                    baris = baris.strip()
                    if baris and not baris.startswith("#"):
                        e = baris
                        break
        except Exception:
            e = ""
    return e or getattr(S, "MAILTO", "pengguna@example.com")


def _json(url):
    try:
        teks = S.get(url, tries=1)
        return json.loads(teks) if teks else {}
    except Exception:
        return {}


def _kunci_api(nama_berkas, env):
    """Kunci API (opsional) dari env atau berkas di folder skill."""
    v = os.environ.get(env, "").strip()
    if v:
        return v
    p = os.path.abspath(os.path.join(HERE, "..", nama_berkas))
    try:
        if os.path.exists(p):
            for baris in open(p, encoding="utf-8"):
                baris = baris.strip()
                if baris and not baris.startswith("#"):
                    return baris
    except Exception:
        pass
    return ""


def _core_cari(doi, judul):
    """CORE (api.core.ac.uk) - teks penuh dari repositori kampus. Butuh kunci API."""
    kunci = _kunci_api("kunci-core.txt", "CORE_API_KEY")
    if not kunci:
        return []
    q = ('doi:"%s"' % doi) if doi else ('title:"%s"' % (judul or "")[:150])
    url = "https://api.core.ac.uk/v3/search/works?q=%s&limit=3" % urllib.parse.quote(q)
    out = []
    try:
        req = urllib.request.Request(url, headers={"Authorization": "Bearer " + kunci,
                                                   "User-Agent": UA})
        with urllib.request.urlopen(req, timeout=TIMEOUT + 10, context=CTX) as r:
            d = json.loads(r.read().decode("utf-8", "ignore") or "{}")
    except Exception:
        return []
    for w in (d.get("results") or []):
        isi = (w.get("fullText") or "").strip()
        if len(isi) >= 2000:
            out.append({"url": "https://core.ac.uk/works/%s" % (w.get("id") or ""),
                        "isi": isi})
        for u in ([w.get("downloadUrl")] + list(w.get("sourceFulltextUrls") or [])):
            if u and str(u).startswith("http"):
                out.append({"url": str(u), "isi": ""})
    return out


def _openaire_url(doi):
    """Salinan artikel di repositori kampus (lewat OpenAIRE). Tanpa kunci API."""
    if not doi:
        return []
    url = ("https://api.openaire.eu/search/publications?doi=%s&format=json&size=1"
           % urllib.parse.quote(doi))
    d = _json(url)
    hasil = (((d.get("response") or {}).get("results") or {}).get("result") or [])
    if isinstance(hasil, dict):
        hasil = [hasil]
    out = []
    for it in hasil[:1]:
        r = (((it.get("metadata") or {}).get("oaf:entity") or {}).get("oaf:result") or {})
        ch = r.get("children") or {}
        inst = ch.get("instance") if isinstance(ch, dict) else None
        if isinstance(inst, dict):
            inst = [inst]
        for ins in (inst or []):
            if not isinstance(ins, dict):
                continue
            ar = (ins.get("accessright") or {})
            if isinstance(ar, dict) and ar.get("@classid") == "CLOSED":
                continue
            wr = ins.get("webresource")
            wr = [wr] if isinstance(wr, dict) else list(wr or [])
            for w in wr:
                if isinstance(w, str):
                    u = w
                elif isinstance(w, dict):
                    u = w.get("@url") or w.get("url") or ""
                    if isinstance(u, dict):
                        u = u.get("$") or ""
                else:
                    u = ""
                u = str(u).strip()
                if u.startswith("http") and u not in out:
                    out.append(u)
    return out


def kandidat_tambahan(judul, doi):
    """Cari URL PDF / halaman artikel lewat Unpaywall, Semantic Scholar, arXiv."""
    kunci = (doi or "") + "|" + (judul or "")[:120]
    path = os.path.join(CACHE, "lanjut-%s.json" % _fname(kunci))
    d = _baca(path)
    if isinstance(d, dict):
        return d
    hasil = {"pdf": [], "halaman": [], "teks": []}

    def tambah(jenis, u):
        if u and str(u).startswith("http") and u not in hasil[jenis]:
            hasil[jenis].append(u)

    if doi:
        d = _json("https://api.unpaywall.org/v2/%s?email=%s" % (
            urllib.parse.quote(doi, safe=""), urllib.parse.quote(_email())))
        for loc in [d.get("best_oa_location") or {}] + list(d.get("oa_locations") or []):
            if isinstance(loc, dict):
                tambah("pdf", loc.get("url_for_pdf"))
                tambah("halaman", loc.get("url_for_landing_page"))
        d = _json("https://api.semanticscholar.org/graph/v1/paper/DOI:%s"
                  "?fields=openAccessPdf,externalIds" % urllib.parse.quote(doi, safe=""))
        tambah("pdf", (d.get("openAccessPdf") or {}).get("url"))
        ax = (d.get("externalIds") or {}).get("ArXiv")
        if ax:
            tambah("pdf", "https://arxiv.org/pdf/%s" % ax)
    if "10.48550/arxiv." in (doi or "").lower():
        tambah("pdf", "https://arxiv.org/pdf/%s" % doi.lower().split("arxiv.", 1)[1])
    for u in _openaire_url(doi):
        tambah("pdf" if u.lower().endswith(".pdf") else "halaman", u)
    for t in _core_cari(doi, judul):
        if t.get("isi"):
            if t["url"] not in [x["url"] for x in hasil["teks"]]:
                hasil["teks"].append(t)
        else:
            tambah("pdf" if t["url"].lower().endswith(".pdf") else "halaman", t["url"])
    _tulis(path, hasil)
    return hasil


def _html_ke_teks(h):
    h = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", h)
    h = re.sub(r"(?is)<br\s*/?>|</p>|</div>|</li>|</tr>|</h\d>", "\n", h)
    h = re.sub(r"(?s)<[^>]+>", " ", h)
    h = h.replace("&nbsp;", " ").replace("&amp;", "&").replace("&#39;", "'")
    return re.sub(r"[ \t]+", " ", h)


def teks_dari_halaman(url):
    """Buka halaman artikel: cari tautan PDF-nya + ambil teks HTML-nya."""
    path = os.path.join(CACHE, "hal-%s.json" % _fname(url))
    d = _baca(path)
    if isinstance(d, dict):
        return d
    hasil = {"pdf": "", "teks": ""}
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA,
                                                  "Accept": "text/html,*/*"})
        with urllib.request.urlopen(req, timeout=TIMEOUT, context=CTX) as r:
            raw = r.read(3 * 1024 * 1024)
        h = raw.decode("utf-8", "ignore")
        pola = [r'(?is)<meta[^>]+name=["\']citation_pdf_url["\'][^>]*'
                r'content=["\']([^"\']+)',
                r'(?is)<meta[^>]+content=["\']([^"\']+)["\'][^>]*'
                r'name=["\']citation_pdf_url']
        for p in pola:
            m = re.search(p, h)
            if m:
                hasil["pdf"] = urllib.parse.urljoin(url, m.group(1))
                break
        if not hasil["pdf"]:
            for mm in re.finditer(r'(?is)href=["\']([^"\']+)["\']', h):
                u = urllib.parse.urljoin(url, mm.group(1))
                if re.search(r"\.pdf(\?|$)", u, re.I) or "/pdf/" in u.lower():
                    hasil["pdf"] = u
                    break
        hasil["teks"] = _html_ke_teks(h)
    except Exception:
        pass
    _tulis(path, hasil)
    return hasil


TANDA_ISI = ("metode", "method", "hasil", "result", "kesimpulan", "conclusion",
             "pembahasan", "discussion", "analisis", "analysis")

RE_PUSTAKA = re.compile(
    r"\n\s*(?:daftar\s+pustaka|daftar\s+referensi|referensi|rujukan|references|bibliography)\b",
    re.I)
RE_HASIL = re.compile(
    r"(?:^|\n)\s*(?:\d+(?:\.\d+)*\.?\s*)?"
    r"(?:hasil(?:\s+penelitian)?(?:\s+dan\s+pembahasan)?|pembahasan|diskusi|"
    r"results?(?:\s+and\s+discussions?)?|discussion|conclusions?|kesimpulan|simpulan)\b",
    re.I)


def buang_pustaka(teks):
    m = RE_PUSTAKA.search(teks)
    return teks[:m.start()] if (m and m.start() > 1500) else teks


def ambil_bab_hasil(teks):
    m = RE_HASIL.search(teks)
    if not m:
        return ""
    return teks[m.start():]


# ------------------------------------------------------------------ skor kemiripan
STOP_ID = set(S.STOP) | {
    "serta", "oleh", "sebagai", "adalah", "itu", "ini", "tidak", "apa", "bagaimana",
    "kasus", "implementasi", "penerapan", "upaya", "strategi", "melalui", "berbasis",
    "serta", "secara", "dapat", "akan", "atau", "juga", "telah", "sudah", "lebih",
}
STOP_EN = {
    "the", "of", "and", "in", "on", "for", "a", "an", "to", "with", "using", "study",
    "analysis", "research", "based", "case", "their", "its", "by", "at", "from", "as",
    "is", "are", "be", "toward", "towards", "this", "that", "into", "under", "among",
}


def bobot_hitung(tema_id, tema_en, padanan=""):
    kata, frasa = [], []
    for teks in (tema_id, tema_en):
        bersih = (teks or "").strip().lower()
        if not bersih:
            continue
        frasa.append(bersih)
        for w in re.findall(r"[a-z]+", bersih):
            if len(w) < 3 or w in STOP_ID or w in STOP_EN:
                continue
            kata.append(w)
    for pasangan in (padanan or "").split(";"):
        if ":" not in pasangan:
            continue
        for w in re.findall(r"[a-z]+", pasangan.split(":", 1)[1].lower()):
            if len(w) >= 3 and w not in STOP_ID and w not in STOP_EN:
                kata.append(w)
    return list(dict.fromkeys(kata)), frasa


def nilai_teks(teks, kata, frasa):
    """Skor 0-100: sebaran kata tema di dalam teks + bonus kalau frasa tema muncul utuh."""
    if not teks or not kata:
        return 0
    t = teks.lower()
    jumlah = 0.0
    for w in kata:
        tf = len(re.findall(r"\b" + re.escape(w), t))
        jumlah += (1 - 0.6 ** tf) if tf else 0.0      # 1x muncul = 0.40, 3x = 0.78, 5x = 0.92
    cakupan = jumlah / len(kata)
    kena_frasa = 1.0 if any(f in t for f in frasa) else 0.0
    return int(round(100 * (0.75 * cakupan + 0.25 * kena_frasa)))


def tetapkan(row, kata, frasa, min_isi=2000, dalam=False):
    """Alur berjenjang 4 -> 3 -> 2 -> 1. Kembalikan (skor, dasar, url teks yang dipakai).

    dalam=True (artikel teratas): semua jalur dicoba - OpenAlex, Unpaywall,
    Semantic Scholar, arXiv, lalu halaman artikel (cari tautan PDF / teks HTML).
    """
    daftar = list(row.get("_pdf") or [])
    if dalam:
        for t in (row.get("_teks_langsung") or []):
            isi = buang_pustaka(t.get("isi") or "")
            if len(isi) >= min_isi:
                return nilai_teks(isi, kata, frasa), "Isi Penuh (CORE)", t.get("url") or ""
        daftar += [u for u in (row.get("_pdf2") or []) if u not in daftar]
    for u in (daftar if dalam else daftar[:3]):
        teks = teks_dari_pdf(u)
        if not teks:
            continue
        isi = buang_pustaka(teks)
        if len(isi) >= min_isi:
            return nilai_teks(isi, kata, frasa), "Isi Penuh", u
        bab = ambil_bab_hasil(isi)
        if len(bab) >= 400:
            return nilai_teks(bab, kata, frasa), "Bab Hasil", u
    halaman_dipakai = ""
    cadangan = None           # teks halaman (abstrak + daftar pustaka) untuk cadangan
    if dalam:
        for hal in (row.get("_halaman") or [])[:3]:
            halaman_dipakai = halaman_dipakai or hal
            d = teks_dari_halaman(hal)
            if d.get("pdf"):
                teks = teks_dari_pdf(d["pdf"])
                if teks:
                    isi = buang_pustaka(teks)
                    if len(isi) >= min_isi:
                        return nilai_teks(isi, kata, frasa), "Isi Penuh", d["pdf"]
                    bab = ambil_bab_hasil(isi)
                    if len(bab) >= 400:
                        return nilai_teks(bab, kata, frasa), "Bab Hasil", d["pdf"]
            teks_hal = d.get("teks") or ""
            if len(teks_hal) >= 4000:
                isi = buang_pustaka(teks_hal)
                tanda = sum(1 for k in TANDA_ISI if k in isi.lower())
                # halaman benar-benar memuat isi artikel (bukan cuma abstrak)
                if tanda >= 3 and len(isi) >= 6000:
                    return nilai_teks(isi, kata, frasa), "Isi Penuh (HTML)", hal
                if not cadangan or len(isi) > len(cadangan[0]):
                    cadangan = (isi, hal)
    abstrak = row.get("_abstrak") or ""
    if cadangan and len(cadangan[0]) > len(abstrak):
        return nilai_teks(cadangan[0], kata, frasa), "Abstrak (halaman)", cadangan[1]
    if len(abstrak) >= 100:
        dasar = "Tak Ada Teks Penuh" if dalam else "Abstrak"
        return nilai_teks(abstrak, kata, frasa), dasar, halaman_dipakai
    ringkas = (row.get("Judul") or "") + " " + " ".join(row.get("_istilah") or [])
    dasar = "Tak Ada Teks Penuh" if dalam else "Judul+Topik"
    return nilai_teks(ringkas, kata, frasa), dasar, halaman_dipakai


# ------------------------------------------------------------------ Excel
def cari_tabel(ws):
    for r in range(1, 13):
        for c in range(1, 20):
            if ws.cell(row=r, column=c).value == "No":
                kolom = {}
                for cc in range(1, 26):
                    h = ws.cell(row=r, column=cc).value
                    if h:
                        kolom[str(h).strip()] = cc
                return r, kolom
    return None


def ambil_baris(ws, r0, ncol, baris):
    """Simpan isi + gaya tiap baris supaya bisa diurutkan ulang utuh."""
    out = []
    for r in baris:
        satu = []
        for c in range(1, ncol + 1):
            cell = ws.cell(row=r, column=c)
            warna = None
            try:
                if cell.fill and cell.fill.fill_type == "solid":
                    warna = cell.fill.fgColor.rgb
            except Exception:
                warna = None
            fc = None
            try:
                fc = cell.font.color.rgb if cell.font.color else None
            except Exception:
                fc = None
            satu.append({"v": cell.value, "fill": warna, "fc": fc,
                         "bold": bool(cell.font.bold),
                         "link": cell.hyperlink.target if cell.hyperlink else None,
                         "wrap": bool(cell.alignment.wrap_text),
                         "h": cell.alignment.horizontal})
        out.append(satu)
    return out


def tulis_baris(ws, r0, rows):
    from openpyxl.styles import Alignment, Font, PatternFill
    for i, satu in enumerate(rows):
        r = r0 + 1 + i
        for c, data in enumerate(satu, start=1):
            cell = ws.cell(row=r, column=c, value=data["v"])
            if data.get("fill"):
                cell.fill = PatternFill("solid", fgColor=str(data["fill"])[-6:])
            if data.get("fc") and str(data["fc"])[-6:] != "000000":
                cell.font = Font(color=str(data["fc"])[-6:], bold=data.get("bold", False))
            elif data.get("bold"):
                cell.font = Font(bold=True)
            if data.get("link"):
                cell.hyperlink = data["link"]
            cell.alignment = Alignment(vertical="top", wrap_text=data.get("wrap", False),
                                       horizontal=data.get("h") or "general")


WARNA_DASAR = {"Isi Penuh": "C6EFCE", "Isi Penuh (HTML)": "C6EFCE",
               "Isi Penuh (CORE)": "C6EFCE",
               "Bab Hasil": "D9EAD3", "Abstrak": "FFF2CC",
               "Abstrak (halaman)": "FFF2CC",
               "Judul+Topik": "EDEDED", "Tak Ada Teks Penuh": "F8CBAD"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", required=True, help="file Excel hasil cari-jurnal")
    ap.add_argument("--tema-id", default="", help="tema/judul penelitian (Indonesia)")
    ap.add_argument("--tema-en", default="", help="padanan Inggris tema (opsional)")
    ap.add_argument("--keluaran", default="", help="simpan ke file lain (opsional)")
    ap.add_argument("--maks", type=int, default=100, help="maks baris per lembar")
    ap.add_argument("--urut", action="store_true", help="urut ulang: skor isi tertinggi dulu")
    ap.add_argument("--padanan", default="",
                    help='sinonim, mis. "arsip:record,records; digitalisasi:digitization"')
    ap.add_argument("--tanpa-pdf", action="store_true", help="jangan unduh PDF (hanya abstrak)")
    ap.add_argument("--min-isi", type=int, default=2000,
                    help="panjang teks minimum supaya dianggap 'Isi Penuh' (bawaan 2000)")
    ap.add_argument("--atas", type=int, default=5,
                    help="N artikel teratas tiap lembar dicari teks penuhnya lewat "
                         "semua jalur (Unpaywall/S2/arXiv/halaman). 0 = matikan")
    ap.add_argument("--simpan-pdf", nargs="?", const="AUTO", default="",
                    help="folder tujuan berkas PDF artikel teratas; tanpa nilai = "
                         "folder 'Teks-Penuh' di samping file Excel")
    a = ap.parse_args()
    if not a.tema_id and not a.tema_en:
        ap.error("isi --tema-id atau --tema-en")

    from openpyxl import load_workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    wb = load_workbook(a.file)
    kata, frasa = bobot_hitung(a.tema_id, a.tema_en, a.padanan)
    print("Kata kunci penilaian (%d): %s" % (len(kata), ", ".join(kata)))
    if a.simpan_pdf == "AUTO":
        a.simpan_pdf = os.path.join(
            os.path.dirname(os.path.abspath(a.keluaran or a.file)), "Teks-Penuh")

    for ws in list(wb.worksheets):
        info = cari_tabel(ws)
        if not info or "Judul" not in info[1]:
            continue
        r0, kolom = info
        ncol = max(kolom.values())
        baris = list(range(r0 + 1, min(ws.max_row, r0 + a.maks) + 1))
        data = []
        for r in baris:
            data.append({
                "r": r,
                "Judul": ws.cell(row=r, column=kolom["Judul"]).value or "",
                "DOI": str(ws.cell(row=r, column=kolom["DOI"]).value or "").strip()
                if "DOI" in kolom else "",
                "abstrak_excel": (ws.cell(row=r, column=kolom["Abstrak"]).value or "")
                if "Abstrak" in kolom else "",
                "Tautan": (ws.cell(row=r, column=kolom["Tautan"]).value or "")
                if "Tautan" in kolom else "",
            })
        print("\nLembar '%s': menilai %d artikel ..." % (ws.title, len(data)))
        if a.tanpa_pdf:
            metas = [{"pdf": [], "istilah": [], "abstrak": ""} for _ in data]
        else:
            with cf.ThreadPoolExecutor(max_workers=6) as ex:
                metas = list(ex.map(lambda d: meta_artikel(d["Judul"], d["DOI"]), data))
        for i, (d, m) in enumerate(zip(data, metas)):
            d["_pdf"] = m.get("pdf") or []
            d["_istilah"] = m.get("istilah") or []
            d["_abstrak"] = m.get("abstrak") or d["abstrak_excel"] or ""
            d["_dalam"] = (not a.tanpa_pdf) and i < max(0, a.atas)
        if a.atas and not a.tanpa_pdf:
            teratas = [d for d in data if d["_dalam"]]
            if teratas:
                print("    %d artikel teratas: teks penuh dicari lewat jalur tambahan "
                      "(Unpaywall, Semantic Scholar, arXiv, halaman artikel) ..." % len(teratas))
                with cf.ThreadPoolExecutor(max_workers=4) as ex:
                    tamb = list(ex.map(lambda d: kandidat_tambahan(d["Judul"], d["DOI"]),
                                       teratas))
                for d, t in zip(teratas, tamb):
                    d["_pdf2"] = t.get("pdf") or []
                    d["_halaman"] = t.get("halaman") or []
                    d["_teks_langsung"] = t.get("teks") or []
                if not _kunci_api("kunci-core.txt", "CORE_API_KEY"):
                    print("    (jalur CORE dilewati: kunci API belum ada - "
                          "daftar gratis di https://core.ac.uk/services/api -> "
                          "simpan ke kunci-core.txt)")
        with cf.ThreadPoolExecutor(max_workers=6) as ex:
            hasil = list(ex.map(lambda d: tetapkan(d, kata, frasa, a.min_isi,
                                                   d.get("_dalam", False)), data))

        c_skor = (kolom.get("Skor Isi (%)") or ncol + 1)
        c_dasar = (kolom.get("Dasar Penilaian") or c_skor + 1)
        c_teks = (kolom.get("Link Teks Penuh") or c_dasar + 1)
        for c, nama in ((c_skor, "Skor Isi (%)"), (c_dasar, "Dasar Penilaian"),
                        (c_teks, "Link Teks Penuh")):
            cell = ws.cell(row=r0, column=c, value=nama)
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="1F4E79")
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        hitung = {}
        for d, (skor, dasar, sumber) in zip(data, hasil):
            if not sumber and dasar == "Tak Ada Teks Penuh":
                sumber = d.get("Tautan") or ""
            c1 = ws.cell(row=d["r"], column=c_skor, value=skor)
            c1.alignment = Alignment(horizontal="center", vertical="top")
            c2 = ws.cell(row=d["r"], column=c_dasar, value=dasar)
            c2.alignment = Alignment(horizontal="center", vertical="top")
            c2.fill = PatternFill("solid", fgColor=WARNA_DASAR.get(dasar, "EDEDED"))
            c3 = ws.cell(row=d["r"], column=c_teks, value=sumber or "")
            c3.alignment = Alignment(vertical="top", wrap_text=True)
            if sumber:
                c3.hyperlink = sumber
                c3.font = Font(color="0563C1", underline="single")
            hitung[dasar] = hitung.get(dasar, 0) + 1
        ws.column_dimensions[get_column_letter(c_skor)].width = 12
        ws.column_dimensions[get_column_letter(c_dasar)].width = 18
        ws.column_dimensions[get_column_letter(c_teks)].width = 45

        if a.simpan_pdf and not a.tanpa_pdf:
            folder = os.path.join(a.simpan_pdf, nama_aman(ws.title, 40))
            try:
                os.makedirs(folder, exist_ok=True)
            except Exception as e:
                print("    ! folder PDF gagal dibuat: %s" % e)
                folder = ""
            simpan = 0
            for urut, (d, (skor, dasar, sumber)) in enumerate(zip(data, hasil), start=1):
                if not folder or urut > max(0, a.atas) or not sumber:
                    continue
                blob = blob_dari_url(sumber)
                if not blob:
                    continue
                berkas = os.path.join(
                    folder, "%02d - %s.pdf" % (urut, nama_aman(d["Judul"])))
                try:
                    with open(berkas, "wb") as f:
                        f.write(blob)
                    simpan += 1
                except Exception as e:
                    print("    ! gagal menulis %s: %s" % (berkas, e))
            if folder:
                print("    PDF disimpan: %d berkas -> %s" % (simpan, folder))
        for k, v in sorted(hitung.items()):
            print("    %-12s : %d" % (k, v))

        if a.urut and len(data) > 1:
            ncol2 = max(ncol, c_teks)
            semua = ambil_baris(ws, r0, ncol2, baris)
            pasangan = sorted(zip(semua, hasil), key=lambda x: -x[1][0])
            tulis_baris(ws, r0, [p[0] for p in pasangan])
            if "No" in kolom:
                for i in range(len(baris)):
                    cell = ws.cell(row=r0 + 1 + i, column=kolom["No"], value=i + 1)
                    cell.alignment = Alignment(horizontal="center", vertical="top")
            print("    urutan diubah: Skor Isi tertinggi dulu")

    tujuan = a.keluaran or a.file
    wb.save(tujuan)
    print("\nSelesai. File: %s" % tujuan)
    print("Cara baca 'Dasar Penilaian': Isi Penuh (paling dipercaya) > Bab Hasil >"
          " Abstrak > Judul+Topik (paling lemah).")
    print("'Tak Ada Teks Penuh' = artikel teratas yang tidak punya versi terbuka;"
          " skornya dari abstrak, link halaman ada di kolom 'Link Teks Penuh'.")
    if a.simpan_pdf:
        print("Berkas PDF artikel teratas ada di: %s" % a.simpan_pdf)


if __name__ == "__main__":
    main()
