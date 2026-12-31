# -*- coding: utf-8 -*-
"""sumber.py - pengumpul data dari beberapa basis data ilmiah gratis.

Semua fungsi mengembalikan list of dict dengan kunci:
  judul, penulis, tahun, jurnal, jenis, doi, tautan, sitasi, abstrak,
  bahasa, oa, kunci (id unik), kait (persis/berkaitan/kemiripan), asal (nama database)
"""
import json
import os
import re
import ssl
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

try:  # sertifikat HTTPS yang lengkap (tanpa ini arxiv gagal SSL)
    import certifi
    SSL_CTX = ssl.create_default_context(cafile=certifi.where())
except Exception:
    SSL_CTX = ssl.create_default_context()

# ---------------------------------------------------------------- pilihan bahasa
BAHASA = None   # None = semua | "en" = internasional (Inggris) | "id" = Indonesia


def set_bahasa(kode):
    global BAHASA
    kode = (kode or "").strip().lower()
    BAHASA = None if kode in ("", "semua", "all") else kode


# kata fungsi khas Indonesia -> penanda paling andal (jarang ada di judul Inggris)
KATA_ID = {"dan", "yang", "di", "ke", "dari", "pada", "untuk", "dengan", "dalam", "sebagai",
           "terhadap", "adalah", "serta", "bagi", "oleh", "pada", "ini", "itu", "atau", "tidak",
           "berbasis", "menuju", "upaya", "peran", "pengaruh", "terhadap", "studi", "kasus", "kajian",
           "penelitian", "analisis", "arsip", "kearsipan", "perpustakaan", "pustakawan", "pelayanan",
           "kualitas", "kebijakan", "pemerintah", "pemerintahan", "daerah", "implementasi", "evaluasi",
           "pemanfaatan", "pengelolaan", "pengembangan", "perancangan", "rancang", "bangun", "sistem",
           "informasi", "rekam", "medis", "elektronik", "pegawai", "kantor", "dinas", "kementerian",
           "layanan", "publik", "masyarakat", "sumber", "daya", "manusia", "tata", "usaha", "kegiatan",
           "pelatihan", "penerapan", "pengaruh", "tingkat", "kepuasan", "pengguna", "kearsipan", "dokumen",
           "digitalisasi", "pengarsipan", "naskah", "koleksi", "pengunjung", "pernikahan", "desa"}
KATA_EN = {"the", "of", "and", "for", "with", "in", "on", "a", "an", "to", "is", "are", "from",
           "study", "analysis", "research", "effect", "effects", "impact", "archives", "archive",
           "archival", "records", "recordkeeping", "library", "libraries", "management", "preservation",
           "digital", "digitization", "digitisation", "policy", "evaluation", "implementation", "quality",
           "service", "services", "using", "based", "toward", "towards", "government", "public", "case",
           "role", "review", "systematic", "literature", "model", "framework", "evidence", "practice",
           "practices", "challenges", "opportunities", "development", "design", "towards", "between"}


def deteksi_bahasa(judul, abstrak=""):
    """'id' kalau judul/abstrak banyak kata Indonesia, 'en' kalau banyak kata Inggris.
    Judul diberi bobot 3x supaya judul berbahasa Indonesia yang abstraknya Inggris tetap terdeteksi id."""
    t = set(re.findall(r"[a-z]+", (judul or "").lower()))
    nid, nen = len(t & KATA_ID), len(t & KATA_EN)
    if nid == 0 and nen == 0:          # judul netral -> lihat abstraknya
        a = set(re.findall(r"[a-z]+", (abstrak or "").lower()))
        nid, nen = len(a & KATA_ID), len(a & KATA_EN)
    if nid > nen:
        return "id"
    if nen > nid:
        return "en"
    return ""


UA = "cari-jurnal-skill/1.0 (OpenAlex polite pool)"
MAILTO = "pengguna@example.com"
STOP = {
    "dan", "atau", "yang", "di", "ke", "dari", "pada", "dalam", "untuk", "dengan",
    "the", "of", "and", "in", "on", "for", "a", "an", "to", "studi", "analisis",
    "kajian", "penelitian", "tentang", "terhadap", "pengaruh", "peran",
}


# ---------------------------------------------------------------- kunci API OpenAlex
# OpenAlex memberi jatah kecil untuk tiap IP (dipakai bersama). Dengan kunci API gratis
# (daftar di https://openalex.org/ -> Settings -> API key) jatahnya jadi milik sendiri.
# Kunci dibaca dari: 1) variabel lingkungan OPENALEX_API_KEY, 2) berkas kunci-openalex.txt
# di folder skill (satu baris berisi kunci; baris berawalan # diabaikan).
def file_kunci():
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "kunci-openalex.txt")


def kunci_openalex():
    k = os.environ.get("OPENALEX_API_KEY", "").strip()
    if k:
        return k
    try:
        with open(file_kunci(), encoding="utf-8") as f:
            for baris in f:
                baris = baris.strip()
                if baris and not baris.startswith("#"):
                    return baris
    except Exception:
        pass
    return ""


# ---------------------------------------------------------------- kunci API Semantic Scholar
# Tanpa kunci, semua orang berbagi jatah 1.000 permintaan/detik milik Semantic Scholar
# sehingga sering kena 429. Kunci gratis (daftar di
# https://www.semanticscholar.org/product/api) memberi jatah 1 permintaan/detik milik sendiri.
# Kunci dikirim lewat header x-api-key (huruf kecil semua, wajib persis).
# Dibaca dari: 1) variabel lingkungan SEMANTIC_SCHOLAR_API_KEY, 2) berkas kunci-s2.txt
# di folder skill (satu baris berisi kunci; baris berawalan # diabaikan).
def file_kunci_s2():
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "kunci-s2.txt")


def kunci_s2():
    k = os.environ.get("SEMANTIC_SCHOLAR_API_KEY", "").strip()
    if k:
        return k
    try:
        with open(file_kunci_s2(), encoding="utf-8") as f:
            for baris in f:
                baris = baris.strip()
                if baris and not baris.startswith("#"):
                    return baris
    except Exception:
        pass
    return ""


def _host(url):
    try:
        return urllib.parse.urlsplit(url).netloc.lower()
    except Exception:
        return ""


_HABIS = {}      # host -> waktu (epoch) batas laju berakhir; selama itu host dilewati


# ---------------------------------------------------------------- utilitas
def get(url, tries=3, sleep=2):
    """Ambil isi URL. Kalau kena 429 (batas laju): tunggu sebentar lalu coba lagi; kalau
    waktu tunggunya lama (> 60 detik) host itu langsung dilewati supaya tidak menggantung."""
    host = _host(url)
    if host in _HABIS and time.time() < _HABIS[host]:
        return None                              # masih kena batas laju -> jangan buang waktu
    if host.endswith("api.openalex.org"):
        k = kunci_openalex()
        if k:
            url = url + ("&" if "?" in url else "?") + "api_key=" + urllib.parse.quote(k)
    for i in range(tries):
        try:
            kepala = {"User-Agent": UA, "Accept": "*/*"}
            if host.endswith("api.semanticscholar.org"):
                k2 = kunci_s2()
                if k2:
                    kepala["x-api-key"] = k2
            req = urllib.request.Request(url, headers=kepala)
            with urllib.request.urlopen(req, timeout=45, context=SSL_CTX) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:  # noqa
            kode = getattr(e, "code", None)
            if kode == 429:
                try:
                    tunggu = int(float((getattr(e, "headers", None) or {}).get("Retry-After") or 0))
                except Exception:
                    tunggu = 0
                if tunggu == 0:
                    tunggu = 600                   # tidak disebut: anggap kena batas panjang
                if tunggu > 60:
                    _HABIS[host] = time.time() + tunggu
                    print("   ! %s kena batas laju, tunggu %d menit -> dilewati" % (host, tunggu // 60))
                    if host.endswith("api.openalex.org") and not kunci_openalex():
                        print("     cara atasi: pasang kunci API OpenAlex gratis di berkas %s"
                              % file_kunci())
                    if host.endswith("api.semanticscholar.org") and not kunci_s2():
                        print("     cara atasi: pasang kunci API Semantic Scholar gratis di berkas %s"
                              % file_kunci_s2())
                    return None
                if i == tries - 1:
                    print("   ! gagal %s" % str(e)[:70])
                    return None
                time.sleep(12 * (i + 1))          # batas laju singkat: tunggu lalu coba lagi
                continue
            if kode == 403 and host.endswith("api.openalex.org"):
                _HABIS[host] = time.time() + 600
                print("   ! kunci OpenAlex ditolak (403) - kemungkinan belum aktif.")
                print("     buka email dari OpenAlex, klik tombol 'Activate your OpenAlex API key',")
                print("     lalu jalankan lagi. Sementara itu sumber lain tetap dipakai.")
                return None
            if i == tries - 1:
                print("   ! gagal %s" % str(e)[:70])
                return None
            time.sleep(sleep * (i + 1))
    return None


def get_json(url, tries=3):
    t = get(url, tries)
    if not t:
        return None
    try:
        return json.loads(t)
    except Exception:
        return None


def abstract_dari_inverted(inv):
    if not inv:
        return ""
    pos = []
    for word, idxs in inv.items():
        for i in idxs:
            pos.append((i, word))
    pos.sort()
    return " ".join(w for _, w in pos)


def kata_kunci(text):
    words = re.findall(r"[0-9A-Za-z\u00c0-\u024f]+", text.lower())
    return [w for w in words if len(w) > 2 and w not in STOP]


def judul_persis(judul, kws):
    if not judul or not kws:
        return False
    t = judul.lower()
    hit = sum(1 for w in kws if w in t)
    return hit >= max(1, -(-len(kws) * 3 // 4))


# ---------------------------------------------------------------- jenis dokumen
# Jenis yang dianggap "bahan penelitian": artikel jurnal, disertasi/tesis, prosiding,
# preprint, laporan penelitian, bab buku, buku.
JENIS_JURNAL = {"article", "review", "journal-article", "artikel", "artikel jurnal"}
JENIS_LAIN = {"dissertation", "thesis", "doctoral thesis", "master thesis", "disertasi", "tesis",
              "conference-paper", "proceedings-article", "prosiding", "preprint", "posted-content",
              "report", "laporan", "book-chapter", "book", "buku", "bab buku"}
JENIS_BUANG = {"paratext", "peer-review", "editorial", "erratum", "libguides",
               "supplementary-materials", "dataset", "standard", "other", "letter", "",
               "journal-issue", "journal", "component", "reference-entry", "book-part",
               "peer review"}

LABEL_JENIS = {
    "article": "Artikel Jurnal", "journal-article": "Artikel Jurnal", "review": "Artikel Review",
    "dissertation": "Disertasi/Tesis", "thesis": "Disertasi/Tesis",
    "doctoral thesis": "Disertasi", "master thesis": "Tesis",
    "conference-paper": "Prosiding", "proceedings-article": "Prosiding",
    "journal-article": "Artikel Jurnal", "book-chapter": "Bab Buku",
    "dissertation": "Disertasi/Tesis", "monograph": "Buku",
    "report": "Laporan Penelitian", "peer-review": "", "posted-content": "Preprint",
    "journal-issue": "", "journal": "", "component": "",
    "proceedings": "Prosiding", "reference-entry": "", "book-part": "Bab Buku",
    "preprint": "Preprint", "posted-content": "Preprint",
    "report": "Laporan Penelitian", "book-chapter": "Bab Buku", "book": "Buku",
    "artikel": "Artikel Jurnal", "artikel jurnal": "Artikel Jurnal", "prosiding": "Prosiding",
    "laporan": "Laporan Penelitian", "buku": "Buku", "bab buku": "Bab Buku",
    "disertasi": "Disertasi", "tesis": "Tesis",
}


def label_jenis(j):
    j = (j or "").strip().lower()
    return LABEL_JENIS.get(j, (j.title() or "Lainnya"))


def kosong(asal, **kw):
    d = {"judul": "", "penulis": "", "tahun": None, "jurnal": "", "jenis": "", "doi": "",
         "tautan": "", "sitasi": 0, "abstrak": "", "bahasa": "", "oa": False,
         "kunci": "", "kait": "berkaitan", "asal": asal, "negara": ""}
    d.update(kw)
    return d


# ---------------------------------------------------------------- OpenAlex
def dari_openalex(tema, dari, sampai, jumlah):
    out, seen = [], set()
    dasar = "https://api.openalex.org/works"
    f_tahun = "publication_year:%s-%s" % (dari, sampai)   # saringan bahasa pakai deteksi sendiri

    q = urllib.parse.urlencode({"search": tema, "filter": f_tahun,
                                "per_page": min(50, max(jumlah, 25)), "mailto": MAILTO})
    time.sleep(1.2)                        # sopan: beri jeda antar panggilan
    d = get_json("%s?%s" % (dasar, q), tries=4)
    for w in (d or {}).get("results", []):
        n = norm_openalex(w)
        if n["judul"] and n["kunci"] not in seen:
            seen.add(n["kunci"])
            out.append(n)

    # bukaan khusus: disertasi/tesis, prosiding, preprint, laporan, buku
    f_lain = "%s,type:dissertation|conference-paper|preprint|report|book-chapter|book" % f_tahun
    q = urllib.parse.urlencode({"search": tema, "filter": f_lain, "per_page": "40", "mailto": MAILTO})
    time.sleep(1.2)
    d = get_json("%s?%s" % (dasar, q), tries=4)
    for w in (d or {}).get("results", []):
        n = norm_openalex(w)
        if n["judul"] and n["kunci"] not in seen:
            seen.add(n["kunci"])
            out.append(n)
    # perluasan "related works" -> memunculkan artikel yang berkaitan
    rel = []
    for n in out[:3]:
        wid = n["kunci"].split("/")[-1]
        time.sleep(0.8)
        d = get_json("%s/%s?mailto=%s" % (dasar, wid, MAILTO), tries=3)
        rel += [r.split("/")[-1] for r in (d or {}).get("related_works", [])[:20]]
    if rel:
        f = "openalex:" + "|".join(dict.fromkeys(rel[:40]))
        q = urllib.parse.urlencode({"filter": "%s,%s" % (f, f_tahun), "per_page": "50", "mailto": MAILTO})
        time.sleep(1.2)
        d = get_json("%s?%s" % (dasar, q), tries=4)
        for w in (d or {}).get("results", []):
            n = norm_openalex(w)
            if n["judul"] and n["kunci"] not in seen:
                seen.add(n["kunci"])
                n["kait"] = "kemiripan"
                out.append(n)
    return out


def norm_openalex(w):
    pl = w.get("primary_location") or {}
    src = pl.get("source") or {}
    auth = [a.get("author", {}).get("display_name") for a in (w.get("authorships") or [])]
    auth = [a for a in auth if a]
    doi = (w.get("doi") or "").replace("https://doi.org/", "")

    # penting: cari URL halaman/PDF kalau DOI tidak ada (banyak artikel Indonesia tanpa DOI)
    oa = w.get("best_oa_location") or {}
    cadangan = (oa.get("pdf_url") or oa.get("landing_page_url") or pl.get("landing_page_url")
                or next(((l.get("pdf_url") or l.get("landing_page_url"))
                         for l in (w.get("locations") or []) if l), ""))
    tautan = ("https://doi.org/" + doi) if doi else (cadangan or (w.get("id") or ""))
    return kosong(
        "OpenAlex",
        negara=(src.get("country_code") or "").upper(),
        judul=(w.get("title") or w.get("display_name") or "").strip(),
        penulis="; ".join(auth[:6]) + (" dll." if len(auth) > 6 else ""),
        tahun=w.get("publication_year"),
        jurnal=src.get("display_name") or "",
        jenis=w.get("type") or "",
        doi=doi, tautan=tautan,
        sitasi=w.get("cited_by_count") or 0,
        abstrak=abstract_dari_inverted(w.get("abstract_inverted_index"))[:700],
        bahasa=w.get("language") or "",
        oa=bool((w.get("open_access") or {}).get("is_oa")),
        kunci=w.get("id") or "",
    )


# ---------------------------------------------------------------- Crossref
def dari_crossref(tema, dari, sampai, jumlah):
    out = []
    q = urllib.parse.urlencode({"query.bibliographic": tema, "rows": min(jumlah, 30),
                                "filter": "from-pub-date:%s,until-pub-date:%s" % (dari, sampai)})
    d = get_json("https://api.crossref.org/works?" + q)
    for it in (d or {}).get("message", {}).get("items", []):
        th = (it.get("issued", {}) or {}).get("date-parts", [[None]])[0][0]
        judul = (it.get("title") or [""])[0]
        if not judul:
            continue
        doi = it.get("DOI", "")
        out.append(kosong(
            "Crossref", judul=judul,
            penulis="; ".join(("%s %s" % (a.get("given", ""), a.get("family", ""))).strip()
                              for a in (it.get("author") or [])[:6]),
            tahun=th, jurnal=(it.get("container-title") or [""])[0],
            jenis=it.get("type") or "",
            doi=doi, tautan="https://doi.org/" + doi,
            sitasi=it.get("is-referenced-by-count", 0),
            kunci="doi:" + doi))
    return out


# ---------------------------------------------------------------- DOAJ
def dari_doaj(tema, dari, sampai, jumlah):
    out = []
    q = urllib.parse.quote(tema)
    d = get_json("https://doaj.org/api/search/articles/%s?pageSize=%d" % (q, min(jumlah, 50)))
    for it in (d or {}).get("results", []):
        b = it.get("bibjson") or {}
        th = b.get("year")
        doi, tautan = "", ""
        for ident in b.get("identifier") or []:
            if ident.get("type") == "doi":
                doi = ident.get("id")
        for lk in b.get("link") or []:
            if lk.get("url"):
                tautan = lk["url"]
                break
        out.append(kosong(
            "DOAJ", negara=str((b.get("journal") or {}).get("country") or "").upper(),
            judul=(b.get("title") or "").strip(),
            penulis="; ".join(a.get("name", "") for a in (b.get("author") or [])[:6]),
            tahun=int(th) if th else None,
            jurnal=(b.get("journal") or {}).get("title") or "",
            jenis=(b.get("journal") or {}).get("type") or "artikel",
            doi=doi, tautan=tautan or ("https://doi.org/" + doi if doi else ""),
            abstrak=(b.get("abstract") or "")[:700], oa=True,
            kunci="doaj:" + str(it.get("id") or b.get("title")),
        ))
    return out


# ---------------------------------------------------------------- OpenAIRE
def _teks(x):
    if isinstance(x, dict):
        return str(x.get("$") or "")
    if isinstance(x, list):
        return "; ".join(_teks(i) for i in x if i)
    return str(x or "")


def dari_openaire(tema, dari, sampai, jumlah):
    out = []
    url = ("https://api.openaire.eu/search/publications?keywords=%s&size=%d&format=json"
           % (urllib.parse.quote(tema), min(jumlah, 30)))
    d = get_json(url)
    res = (((d or {}).get("response") or {}).get("results") or {}).get("result") or []
    if isinstance(res, dict):
        res = [res]
    for it in res:
        r = (((it.get("metadata") or {}).get("oaf:entity") or {}).get("oaf:result") or {})
        if not r:
            continue
        pid = r.get("pid")
        pids = pid if isinstance(pid, list) else ([pid] if pid else [])
        doi = ""
        for p in pids:
            if isinstance(p, dict) and p.get("@classid") == "doi":
                doi = str(p.get("$") or "")
        out.append(kosong(
            "OpenAIRE", judul=_teks(r.get("title")).strip(),
            penulis=_teks(r.get("creator"))[:300],
            tahun=int(_teks(r.get("dateofacceptance"))[:4] or 0) or None,
            jurnal=_teks(r.get("publisher")),
            jenis=_teks(r.get("resourcetype")) or "artikel",
            doi=doi, tautan="https://doi.org/" + doi if doi else _teks(r.get("url")),
            abstrak=_teks(r.get("description"))[:700],
            kunci="oaire:" + (doi or _teks(r.get("title"))),
        ))
    return out


# ---------------------------------------------------------------- arXiv
def dari_arxiv(tema, dari, sampai, jumlah):
    out = []
    # arXiv tidak suka frasa panjang dalam satu tanda kutip -> pakai AND per kata kunci
    kws = kata_kunci(tema)[:5] or [tema]
    q = " AND ".join("all:%s" % w for w in kws)
    url = "https://export.arxiv.org/api/query?search_query=%s&max_results=%d&sortBy=relevance" % (
        urllib.parse.quote(q), min(jumlah, 30))
    t = get(url, tries=2)
    if not t:
        return out
    ns = {"a": "http://www.w3.org/2005/Atom"}
    try:
        root = ET.fromstring(t)
    except Exception:
        return out
    for e in root.findall("a:entry", ns):
        judul = " ".join((e.findtext("a:title", "", ns) or "").split())
        th = (e.findtext("a:published", "", ns) or "")[:4]
        link = e.findtext("a:id", "", ns)
        out.append(kosong(
            "arXiv", judul=judul,
            penulis="; ".join(a.findtext("a:name", "", ns) for a in e.findall("a:author", ns)[:6]),
            tahun=int(th) if th.isdigit() else None, jurnal="arXiv (preprint)", jenis="preprint",
            doi="", tautan=link, abstrak=" ".join((e.findtext("a:summary", "", ns) or "").split())[:700],
            oa=True, kunci="arxiv:" + (link or judul)))
    return out


# ---------------------------------------------------------------- Semantic Scholar
def dari_semanticscholar(tema, dari, sampai, jumlah):
    out = []
    fields = "title,year,authors,venue,externalIds,citationCount,abstract,openAccessPdf,url"
    url = ("https://api.semanticscholar.org/graph/v1/paper/search?query=%s&limit=%d&fields=%s"
           % (urllib.parse.quote(tema), min(jumlah, 30), fields))
    d = get_json(url, tries=2)     # batas laju ditangani di get()
    time.sleep(1.0)
    for it in (d or {}).get("data", []):
        doi = ((it.get("externalIds") or {}).get("DOI")) or ""
        oap = (it.get("openAccessPdf") or {}).get("url") or ""
        out.append(kosong(
            "Semantic Scholar", judul=(it.get("title") or "").strip(),
            penulis="; ".join(a.get("name", "") for a in (it.get("authors") or [])[:6]),
            tahun=it.get("year"), jurnal=it.get("venue") or "", jenis="artikel",
            doi=doi, tautan=oap or (("https://doi.org/" + doi) if doi else it.get("url") or ""),
            sitasi=it.get("citationCount") or 0, abstrak=(it.get("abstract") or "")[:700],
            oa=bool(oap), kunci="s2:" + str(it.get("paperId") or it.get("title"))))
    return out


def dari_teori(tema, dari, sampai, jumlah):
    """Cari TEORI yang berkaitan: buku/bab buku/artikel review, plus artikel klasik
    (paling banyak dikutip) untuk tema itu. Boleh lebih tua dari batas tahun."""
    out, seen = [], set()
    dasar = "https://api.openalex.org/works"
    kws = kata_kunci(tema)[:3]

    # 1) ambil TOPIK OpenAlex dari 3 hasil teratas -> ini kunci supaya teorinya nyambung
    d = get_json("%s?%s" % (dasar, urllib.parse.urlencode(
        {"search": tema, "per_page": 3, "mailto": MAILTO})))
    topik = []
    for w in (d or {}).get("results", []):
        for t in (w.get("topics") or [])[:2]:
            tid = (t.get("id") or "").split("/")[-1]
            if tid and (t.get("score") or 0) >= 0.05:
                topik.append(tid)
    topik = list(dict.fromkeys(topik))[:2]

    daftar = []
    for tid in topik:
        # buku / bab buku / review di topik yang sama, diurut dari paling banyak dikutip
        daftar.append({"filter": "topics.id:%s,type:book|book-chapter|review" % tid})
    daftar.append({"search": "%s teori" % tema, "filter": "type:book|book-chapter|review"})
    daftar.append({"search": "%s theory" % tema, "filter": "type:book|book-chapter|review"})

    for param in daftar:
        param.update({"sort": "cited_by_count:desc", "per_page": 15, "mailto": MAILTO})
        url = "%s?%s" % (dasar, urllib.parse.urlencode(param))
        time.sleep(1.2)
        d = get_json(url, tries=4)
        for w in (d or {}).get("results", []):
            n = norm_openalex(w)
            if not n["judul"] or n["kunci"] in seen:
                continue
            seen.add(n["kunci"])
            n["kait"] = "teori"
            n["bebas_tahun"] = True   # teori klasik boleh lebih tua dari --dari
            n["asal"] = "OpenAlex (teori)"
            out.append(n)
    return out


SUMBER = {
    "openalex": dari_openalex,
    "crossref": dari_crossref,
    "doaj": dari_doaj,
    "openaire": dari_openaire,
    "arxiv": dari_arxiv,
    "s2": dari_semanticscholar,
    "teori": dari_teori,
}
