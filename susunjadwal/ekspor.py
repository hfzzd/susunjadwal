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


# Zona waktu tetap Asia/Jakarta (WIB, UTC+7, tanpa DST). Ditulis
# eksplisit sebagai VTIMEZONE + TZID supaya jam kuliah tidak bergeser
# saat kalender dibuka di zona waktu lain — bukan floating time dan
# bukan UTC diam-diam.
ZONA_WAKTU = "Asia/Jakarta"
_BYDAY = ("MO", "TU", "WE", "TH", "FR", "SA", "SU")
MAKS_MINGGU = 52


def _uid_ics(mk, pilihan, per, pertama):
    """UID deterministik dari kode+kelas+hari+jam+tanggal pertama.

    Ekspor ulang solusi semester yang sama menghasilkan UID yang
    sama, jadi impor ulang ke aplikasi kalender memperbarui acara
    yang ada, bukan menggandakannya. Tanggal kemunculan pertama ikut
    kunci supaya kelas yang sama di semester berbeda (mis. Feb dan
    Agu) tidak bertabrakan UID-nya dan saling menimpa di kalender.
    Kode/kelas dinormalkan huruf kecil: parser memperlakukan
    IF301=if301 dan kelas A=a, jadi UID-nya pun harus sama.
    """
    import hashlib
    kunci = "\x1f".join([mk.kode.strip().lower(),
                         pilihan.kelas.strip().lower(), str(per.hari),
                         str(per.mulai), str(per.selesai),
                         pertama.isoformat()])
    sidik = hashlib.sha256(kunci.encode("utf-8")).hexdigest()[:24]
    return "susunjadwal-%s@susunjadwal" % sidik


def _galat_tanggal_lewat_batas():
    return ValueError(
        "tanggal mulai semester dan jumlah minggu melewati batas "
        "kalender 9999-12-31; mundurkan --mulai atau kurangi --minggu")


def _tanggal_pertama(tanggal_mulai, hari):
    """Tanggal hari kuliah pertama pada/setelah tanggal mulai semester."""
    from datetime import date, timedelta
    selisih = (hari - tanggal_mulai.weekday()) % 7
    if tanggal_mulai.toordinal() + selisih > date.max.toordinal():
        raise _galat_tanggal_lewat_batas()
    return tanggal_mulai + timedelta(days=selisih)


def _format_tanggal(tanggal):
    # Manual %04d: strftime %Y di Linux tidak zero-pad tahun < 1000,
    # jadi --mulai 0001-01-01 akan keluar rusak ('10107T080000').
    return "%04d%02d%02d" % (tanggal.year, tanggal.month, tanggal.day)


def _stempel(tanggal, menit):
    """(date, menit sejak tengah malam) -> 'YYYYMMDDTHHMMSS' lokal.

    Selesai 24:00 sah di katalog; di ICS itu bukan T240000 di tanggal
    yang sama melainkan 00:00 hari berikutnya.
    """
    from datetime import date, timedelta
    hari_extra, menit = divmod(menit, 24 * 60)
    if tanggal.toordinal() + hari_extra > date.max.toordinal():
        raise _galat_tanggal_lewat_batas()
    tanggal = tanggal + timedelta(days=hari_extra)
    return "%sT%02d%02d00" % (_format_tanggal(tanggal),
                               menit // 60, menit % 60)


def ekspor_ics(solusi, tanggal_mulai, minggu=16, dtstamp=None):
    """Satu solusi -> teks ICS, satu VEVENT berulang mingguan per pertemuan.

    ``tanggal_mulai``: date awal semester; kemunculan pertama tiap
    pertemuan adalah hari kuliahnya yang pertama pada/setelah tanggal
    itu. ``minggu``: jumlah kemunculan (COUNT), bawaan 16 minggu
    perkuliahan. ``dtstamp``: datetime untuk DTSTAMP (bawaan
    sekarang); yang ber-zona-waktu dikonversi ke UTC, yang naive
    dianggap sudah UTC. Bisa diisi untuk hasil deterministik di test.
    """
    if isinstance(minggu, bool) or not isinstance(minggu, int) \
            or not 1 <= minggu <= MAKS_MINGGU:
        raise ValueError("--minggu harus bilangan bulat 1-%d, dapat %r"
                         % (MAKS_MINGGU, minggu))
    if dtstamp is None:
        from datetime import datetime, timezone
        dtstamp = datetime.now(timezone.utc)
    if dtstamp.tzinfo is not None and dtstamp.utcoffset() is not None:
        from datetime import timezone
        try:
            dtstamp = dtstamp.astimezone(timezone.utc)
        except OverflowError:
            raise ValueError(
                "DTSTAMP melewati batas kalender saat dikonversi ke UTC")
    cap = "%sT%02d%02d%02dZ" % (_format_tanggal(dtstamp), dtstamp.hour,
                                 dtstamp.minute, dtstamp.second)

    baris = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//SusunJadwal//Jadwal Kuliah//ID",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "X-WR-CALNAME:Jadwal Kuliah",
        "X-WR-TIMEZONE:" + ZONA_WAKTU,
        "BEGIN:VTIMEZONE",
        "TZID:" + ZONA_WAKTU,
        "BEGIN:STANDARD",
        "DTSTART:19700101T000000",
        "TZOFFSETFROM:+0700",
        "TZOFFSETTO:+0700",
        "TZNAME:WIB",
        "END:STANDARD",
        "END:VTIMEZONE",
    ]
    for _, _, _, mk, p, per in _baris(solusi):
        pertama = _tanggal_pertama(tanggal_mulai, per.hari)
        # Kemunculan terakhir (dan DTEND-nya bila selesai 24:00
        # bergeser ke hari berikutnya) tidak boleh melewati
        # 9999-12-31; hitung via ordinal supaya tidak OverflowError.
        from datetime import date
        terakhir = (pertama.toordinal() + (minggu - 1) * 7
                    + per.selesai // (24 * 60))
        if terakhir > date.max.toordinal():
            raise _galat_tanggal_lewat_batas()
        ringkasan = "%s %s (kelas %s)" % (mk.kode, mk.nama, p.kelas)
        rincian = "%s %s, kelas %s, %d SKS, %s" % (
            mk.kode, mk.nama, p.kelas, mk.sks,
            "wajib" if mk.wajib else "pilihan")
        if p.dosen:
            rincian += ", dosen " + p.dosen
        baris += [
            "BEGIN:VEVENT",
            "UID:" + _uid_ics(mk, p, per, pertama),
            "DTSTAMP:" + cap,
            "DTSTART;TZID=%s:%s" % (ZONA_WAKTU,
                                    _stempel(pertama, per.mulai)),
            # DTEND 24:00 digeser _stempel ke 00:00 hari berikutnya;
            # RRULE tetap menempel hari kuliah asli lewat DTSTART.
            "DTEND;TZID=%s:%s" % (ZONA_WAKTU,
                                  _stempel(pertama, per.selesai)),
            "RRULE:FREQ=WEEKLY;COUNT=%d;BYDAY=%s"
            % (minggu, _BYDAY[per.hari]),
            "SUMMARY:" + aman_ics(ringkasan),
        ]
        if per.ruang:
            baris.append("LOCATION:" + aman_ics(per.ruang))
        baris += [
            "DESCRIPTION:" + aman_ics(rincian),
            "END:VEVENT",
        ]
    baris.append("END:VCALENDAR")
    terlipat = []
    for b in baris:
        terlipat.extend(lipat_baris_ics(b))
    return "\r\n".join(terlipat) + "\r\n"
