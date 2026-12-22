"""Model data SusunJadwal.

Satu *mata kuliah* punya satu atau lebih *pilihan kelas*. Satu pilihan kelas
bisa punya beberapa *pertemuan* dalam seminggu (mis. teori Senin + praktikum
Rabu) — pilihan dipilih utuh, tidak bisa diambil separuh.
"""
import unicodedata
from dataclasses import dataclass, field

HARI = ("Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu")

# Batas jumlah mata kuliah dalam satu katalog. Satu semester nyata jauh di
# bawah ini; katalog raksasa (mis. seluruh kurikulum) ditolak dengan pesan
# jelas alih-alih membuat solver kehabisan tumpukan rekursi.
MAKS_MATA_KULIAH = 100

_SINGKATAN_HARI = {
    "sen": 0, "senin": 0,
    "sel": 1, "selasa": 1,
    "rab": 2, "rabu": 2,
    "kam": 3, "kamis": 3,
    "jum": 4, "jumat": 4, "jum'at": 4,
    "sab": 5, "sabtu": 5,
    "min": 6, "minggu": 6, "ahad": 6,
}


def indeks_hari(nama):
    """Nama hari Indonesia (atau singkatannya) -> 0..6, atau None bila tak dikenal."""
    if not isinstance(nama, str):
        return None
    return _SINGKATAN_HARI.get(nama.strip().lower())


def parse_jam(teks):
    """'08:00' / '8.00' / '08.30' -> menit sejak tengah malam, atau None."""
    if isinstance(teks, (int, float)) and not isinstance(teks, bool):
        # Angka bulat dianggap jam penuh, mis. 8 -> 08:00.
        if float(teks).is_integer() and 0 <= teks <= 24:
            return int(teks) * 60
        return None
    if not isinstance(teks, str):
        return None
    bagian = teks.strip().replace(".", ":").split(":")
    if len(bagian) != 2:
        return None
    try:
        jam, menit = int(bagian[0]), int(bagian[1])
    except ValueError:
        return None
    if not (0 <= jam <= 24 and 0 <= menit <= 59):
        return None
    if jam == 24 and menit != 0:
        return None
    return jam * 60 + menit


def format_jam(menit):
    return "%02d:%02d" % (menit // 60, menit % 60)


def bersih_teks(teks):
    """Teks katalog yang aman ditampilkan di terminal sebagai teks biasa.

    Karakter kontrol (ESC, baris baru, tab, DEL, dst.) diganti spasi supaya
    nama mata kuliah/dosen/ruang dari berkas tidak bisa mengacaukan atau
    memalsukan baris keluaran. Nama Bahasa Indonesia yang sah tidak berubah.
    Keluaran JSON tidak memakai fungsi ini (tetap terstruktur apa adanya).
    """
    hasil = []
    for ch in str(teks):
        kategori = unicodedata.category(ch)
        if kategori == "Cf":
            # Karakter format/bidi (U+202E, U+2066, dst.) dibuang: bisa
            # membalik tampilan teks di terminal/ekspor tanpa terlihat.
            continue
        if kategori in ("Cc", "Zl", "Zp") or ch == "\x7f":
            hasil.append(" ")
        else:
            hasil.append(ch)
    return " ".join("".join(hasil).split()) if hasil else ""


@dataclass(frozen=True)
class Pertemuan:
    hari: int          # 0=Senin .. 6=Minggu
    mulai: int         # menit sejak tengah malam
    selesai: int
    ruang: str = ""

    @property
    def nama_hari(self):
        return HARI[self.hari]

    def tumpang_tindih(self, lain):
        """Bentrok bila hari sama dan rentang waktu beririsan.

        Kelas yang selesai tepat saat kelas lain mulai (mis. 10:00 lalu
        10:00) TIDAK bentrok.
        """
        return (self.hari == lain.hari
                and self.mulai < lain.selesai
                and lain.mulai < self.selesai)

    def label(self):
        teks = "%s %s-%s" % (self.nama_hari, format_jam(self.mulai),
                             format_jam(self.selesai))
        if self.ruang:
            teks += " (%s)" % bersih_teks(self.ruang)
        return teks

    def ke_dict(self):
        return {"hari": self.nama_hari, "mulai": format_jam(self.mulai),
                "selesai": format_jam(self.selesai), "ruang": self.ruang}


@dataclass(frozen=True)
class Pilihan:
    kelas: str
    dosen: str = ""
    pertemuan: tuple = ()

    def bentrok_dengan(self, lain):
        """Daftar pasangan (pertemuan_saya, pertemuan_lain) yang bentrok."""
        hasil = []
        for a in self.pertemuan:
            for b in lain.pertemuan:
                if a.tumpang_tindih(b):
                    hasil.append((a, b))
        return hasil

    def bentrok_internal(self):
        """Pertemuan dalam pilihan yang sama saling bentrok (data rusak)."""
        hasil = []
        for i, a in enumerate(self.pertemuan):
            for b in self.pertemuan[i + 1:]:
                if a.tumpang_tindih(b):
                    hasil.append((a, b))
        return hasil

    def label(self):
        return "kelas %s" % bersih_teks(self.kelas)

    def ke_dict(self):
        return {"kelas": self.kelas, "dosen": self.dosen,
                "pertemuan": [p.ke_dict() for p in self.pertemuan]}


@dataclass(frozen=True)
class MataKuliah:
    kode: str
    nama: str
    sks: int
    wajib: bool = True
    pilihan: tuple = ()

    def cari_pilihan(self, kelas):
        for p in self.pilihan:
            if p.kelas.lower() == str(kelas).strip().lower():
                return p
        return None

    def ke_dict(self):
        return {"kode": self.kode, "nama": self.nama, "sks": self.sks,
                "wajib": self.wajib,
                "pilihan": [p.ke_dict() for p in self.pilihan]}


@dataclass(frozen=True)
class Rencana:
    """Katalog mata kuliah yang dipertimbangkan mahasiswa satu semester."""
    mata_kuliah: tuple = ()
    batas_sks: int = 24
    nama: str = ""

    def cari(self, kode):
        for mk in self.mata_kuliah:
            if mk.kode.lower() == str(kode).strip().lower():
                return mk
        return None

    @property
    def total_sks_semua(self):
        return sum(mk.sks for mk in self.mata_kuliah)

    @property
    def total_sks_wajib(self):
        return sum(mk.sks for mk in self.mata_kuliah if mk.wajib)


@dataclass
class Bentrok:
    """Satu bentrok antara dua pilihan mata kuliah yang dipilih."""
    kode_a: str
    nama_a: str
    kelas_a: str
    kode_b: str
    nama_b: str
    kelas_b: str
    pertemuan_a: Pertemuan = None
    pertemuan_b: Pertemuan = None

    def label(self):
        return ("%s %s (kelas %s) bentrok dengan %s %s (kelas %s): %s vs %s"
                % (bersih_teks(self.kode_a), bersih_teks(self.nama_a),
                   bersih_teks(self.kelas_a), bersih_teks(self.kode_b),
                   bersih_teks(self.nama_b), bersih_teks(self.kelas_b),
                   self.pertemuan_a.label(), self.pertemuan_b.label()))

    def ke_dict(self):
        return {"a": {"kode": self.kode_a, "nama": self.nama_a,
                      "kelas": self.kelas_a,
                      "pertemuan": self.pertemuan_a.ke_dict()},
                "b": {"kode": self.kode_b, "nama": self.nama_b,
                      "kelas": self.kelas_b,
                      "pertemuan": self.pertemuan_b.ke_dict()}}
