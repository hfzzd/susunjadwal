"""Ekspor satu solusi ke CSV, Markdown, dan ICS (kalender).

Teks katalog adalah data tak tepercaya: nama/dosen/ruang bisa diawali
``= + - @ | %`` (formula injection di spreadsheet) atau mengandung
pipa/tautan Markdown. CSV: sel seperti itu diberi awalan apostrof
(termasuk bila diawali whitespace/NBSP/tab) dan quoting modul ``csv``.
Markdown: teks dibersihkan ``bersih_teks``, ``& < >`` di-escape jadi
entitas HTML (nama/dosen berisi ``<a href=...>`` atau ``<script>``
tidak boleh jadi tautan/elemen aktif saat Markdown dirender), lalu
``\\ | [ ] ``` `` di-escape supaya tabel tidak pecah dan tidak ada
tautan aktif. ICS: teks di-escape menurut RFC 5545 (backslash, koma,
titik-koma, baris baru) dan baris dilipat maks 75 oktet tanpa memotong
karakter UTF-8 multibyte di tengah.
"""
import csv
import io
import re
from datetime import date

from .model import bersih_teks, format_jam

_AWALAN_FORMULA = ("=", "+", "-", "@", "|", "%")
_WHITESPACE = " \t\r\n\v\f\u00a0\u2000\u2001\u2002\u2003\u2004\u2005" \
              "\u2006\u2007\u2008\u2009\u200a\u202f\u205f\u3000"


def aman_csv(teks):
    teks = bersih_teks(teks)
    if teks.lstrip(_WHITESPACE)[:1] in _AWALAN_FORMULA:
        return "'" + teks
    return teks


def aman_markdown(teks):
    teks = bersih_teks(teks)
    # & dulu supaya entitas yang baru dibuat tidak ikut ter-escape dan
    # teks "&lt;" dari katalog tetap tampil apa adanya, bukan jadi "<".
    teks = teks.replace("&", "&amp;").replace("<", "&lt;") \
               .replace(">", "&gt;")
    for ch in ("\\", "|", "[", "]", "`"):
        teks = teks.replace(ch, "\\" + ch)
    return teks


def aman_ics(teks):
    """Escape teks ICS menurut RFC 5545.

    Urutan penting: backslash dulu, supaya backslash yang baru
    ditambahkan untuk koma/titik-koma tidak ikut ter-escape dobel.
    Teks dibersihkan ``bersih_teks`` dulu (karakter kontrol/bidi
    hilang, baris baru jadi spasi), jadi tidak ada baris ICS palsu
    yang bisa disuntikkan lewat nama/dosen/ruang.
    """
    teks = bersih_teks(teks)
    return (teks.replace("\\", "\\\\")
                .replace(";", "\\;")
                .replace(",", "\\,"))


def lipat_baris_ics(baris):
    """Lipat satu baris logis ICS maks 75 oktet (RFC 5545 §3.1).

    Baris lanjutan diawali satu spasi (spasi itu ikut hitungan 75
    oktet). Pemotongan per karakter dengan menghitung panjang UTF-8,
    jadi karakter multibyte (huruf beraksen, emoji) tidak pernah
    terpotong di tengah.
    """
    potongan = []
    kini = ""
    kini_oktet = 0
    batas = 75
    for ch in baris:
        n = len(ch.encode("utf-8"))
        if kini_oktet + n > batas:
            potongan.append(kini)
            kini = " " + ch
            kini_oktet = 1 + n
            batas = 75
        else:
            kini += ch
            kini_oktet += n
    potongan.append(kini)
    return potongan


_FORMAT_TANGGAL = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")


def parse_tanggal_mulai(teks):
    """'2026-02-09' -> date; format lain/tanggal mustahil = ValueError."""
    cocok = _FORMAT_TANGGAL.match(str(teks).strip())
    if not cocok:
        raise ValueError(
            "tanggal mulai %r tidak berbentuk YYYY-MM-DD, "
            "mis. 2026-02-09" % str(teks).strip())
    try:
        return date(int(cocok.group(1)), int(cocok.group(2)),
                    int(cocok.group(3)))
    except ValueError:
        raise ValueError(
            "tanggal mulai %s tidak ada di kalender" % str(teks).strip())


def _baris(solusi):
    baris = []
    for mk, p in solusi.terpilih:
        for per in p.pertemuan:
            baris.append((per.hari, per.mulai, per.selesai, mk, p, per))
    baris.sort(key=lambda x: (x[0], x[1], x[2], x[3].kode, x[4].kelas))
    return baris


def ekspor_csv(solusi):
    keluar = io.StringIO()
    penulis = csv.writer(keluar, lineterminator="\n")
    penulis.writerow(["kode", "nama", "sks", "wajib", "kelas", "dosen",
                      "hari", "mulai", "selesai", "ruang"])
    for _, _, _, mk, p, per in _baris(solusi):
        penulis.writerow([aman_csv(mk.kode), aman_csv(mk.nama), mk.sks,
                          "ya" if mk.wajib else "tidak",
                          aman_csv(p.kelas), aman_csv(p.dosen),
                          per.nama_hari, format_jam(per.mulai),
                          format_jam(per.selesai), aman_csv(per.ruang)])
    return keluar.getvalue()


def ekspor_markdown(solusi, batas_sks=None):
    judul = "Jadwal kuliah — %d SKS" % solusi.total_sks
    if batas_sks is not None:
        judul += " dari batas %d" % batas_sks
    judul += ", skor preferensi %d/100" % solusi.skor
    baris = ["# " + judul, "",
             "| Hari | Jam | Kode | Mata kuliah | SKS | Kelas | Dosen | Ruang |",
             "| --- | --- | --- | --- | ---: | --- | --- | --- |"]
    for _, _, _, mk, p, per in _baris(solusi):
        baris.append("| %s | %s-%s | %s | %s | %d | %s | %s | %s |" % (
            per.nama_hari, format_jam(per.mulai), format_jam(per.selesai),
            aman_markdown(mk.kode), aman_markdown(mk.nama), mk.sks,
            aman_markdown(p.kelas), aman_markdown(p.dosen),
            aman_markdown(per.ruang)))
    if solusi.tidak_diambil:
        baris += ["", "Tidak diambil:"]
        for mk, alasan in solusi.tidak_diambil:
            baris.append("- %s %s (%d SKS) — %s" % (
                aman_markdown(mk.kode), aman_markdown(mk.nama), mk.sks,
                aman_markdown(alasan)))
    return "\n".join(baris) + "\n"
