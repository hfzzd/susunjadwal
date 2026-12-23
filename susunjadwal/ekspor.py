"""Ekspor satu solusi ke CSV dan Markdown.

Teks katalog adalah data tak tepercaya: nama/dosen/ruang bisa diawali
``= + - @ | %`` (formula injection di spreadsheet) atau mengandung
pipa/tautan Markdown. CSV: sel seperti itu diberi awalan apostrof
(termasuk bila diawali whitespace/NBSP/tab) dan quoting modul ``csv``.
Markdown: teks dibersihkan ``bersih_teks``, ``& < >`` di-escape jadi
entitas HTML (nama/dosen berisi ``<a href=...>`` atau ``<script>``
tidak boleh jadi tautan/elemen aktif saat Markdown dirender), lalu
``\\ | [ ] ``` `` di-escape supaya tabel tidak pecah dan tidak ada
tautan aktif.
"""
import csv
import io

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
