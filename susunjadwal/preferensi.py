"""Preferensi waktu lunak: skor solusi 0-100 dari penalti.

Preferensi TIDAK pernah mengalahkan kendala keras (mata kuliah wajib,
batas SKS, larangan waktu). Ia hanya memengaruhi peringkat di antara
solusi yang sama-sama sah: SKS pilihan -> jumlah pilihan -> skor
preferensi -> hari terpakai -> urutan katalog.

Definisi penalti (per pertemuan yang kena, kecuali disebut lain):

- hindari pagi: pertemuan mulai sebelum 09:00, penalti 10.
- hindari Jumat siang: pertemuan Jumat yang beririsan 11:00-13:00,
  penalti 15.
- hindari hari tertentu: pertemuan pada hari itu, penalti 20.
- jeda antarkelas: untuk dua pertemuan berurutan pada hari yang sama
  (termasuk pertemuan kedua kelas multi-pertemuan dan dua pertemuan
  kelas yang sama), jeda = mulai berikutnya - selesai sebelumnya.
  Bila jeda melebihi ``jeda_maks`` menit, penalti 5 per jam kelebihan
  (dibulatkan ke atas), per jeda.
- hari kosong: target minimal hari Senin-Jumat tanpa kuliah; penalti
  25 per hari kosong yang kurang dari target.

Skor = maks(0, 100 - total penalti). Tanpa preferensi aktif, skor
selalu 100 dan peringkat sama seperti sebelum fitur ini ada.
"""
import math
from dataclasses import dataclass

from .model import HARI, bersih_teks, format_jam, indeks_hari

BATAS_PAGI = 9 * 60
JUMAT_SIANG = (11 * 60, 13 * 60)
PENALTI_PAGI = 10
PENALTI_JUMAT_SIANG = 15
PENALTI_HARI = 20
PENALTI_JEDA_PER_JAM = 5
PENALTI_HARI_KOSONG = 25


@dataclass(frozen=True)
class Preferensi:
    hindari_pagi: bool = False
    hindari_jumat_siang: bool = False
    hindari_hari: tuple = ()          # indeks hari 0..6
    jeda_maks: int = None             # menit, None = tidak peduli
    hari_kosong_min: int = 0          # target hari kosong Senin-Jumat

    def __post_init__(self):
        for h in self.hindari_hari:
            if not isinstance(h, int) or isinstance(h, bool) \
                    or not 0 <= h <= 6:
                raise ValueError("hari yang dihindari tidak valid: %r" % (h,))
        if self.jeda_maks is not None and (
                isinstance(self.jeda_maks, bool)
                or not isinstance(self.jeda_maks, int)
                or not 0 <= self.jeda_maks <= 12 * 60):
            raise ValueError("jeda maks harus bilangan bulat 0-720 menit, "
                             "dapat %r" % (self.jeda_maks,))
        if isinstance(self.hari_kosong_min, bool) \
                or not isinstance(self.hari_kosong_min, int) \
                or not 0 <= self.hari_kosong_min <= 5:
            raise ValueError("target hari kosong harus bilangan bulat "
                             "0-5, dapat %r" % (self.hari_kosong_min,))

    @property
    def aktif(self):
        return bool(self.hindari_pagi or self.hindari_jumat_siang
                    or self.hindari_hari or self.jeda_maks is not None
                    or self.hari_kosong_min)

    def ke_dict(self):
        return {"hindari_pagi": self.hindari_pagi,
                "hindari_jumat_siang": self.hindari_jumat_siang,
                "hindari_hari": [HARI[h] for h in self.hindari_hari],
                "jeda_maks_menit": self.jeda_maks,
                "hari_kosong_min": self.hari_kosong_min}


def parse_hindari_hari(teks):
    """'Sabtu, Minggu' -> (5, 6). Kosong -> (). Salah -> ValueError."""
    if teks is None or not str(teks).strip():
        return ()
    hasil = []
    for potong in str(teks).split(","):
        potong = potong.strip()
        if not potong:
            raise ValueError("hari yang dihindari ada potongan kosong "
                             "(periksa koma berlebih)")
        hari = indeks_hari(potong)
        if hari is None:
            raise ValueError("hari %r tidak dikenal (Senin..Minggu)"
                             % potong)
        if hari not in hasil:
            hasil.append(hari)
    return tuple(sorted(hasil))


def penalti_pertemuan(pertemuan, preferensi):
    """Penalti per-pertemuan (pagi/Jumat siang/hari) untuk satu pertemuan."""
    total = 0
    if preferensi.hindari_pagi and pertemuan.mulai < BATAS_PAGI:
        total += PENALTI_PAGI
    if preferensi.hindari_jumat_siang and pertemuan.hari == 4 \
            and pertemuan.mulai < JUMAT_SIANG[1] \
            and JUMAT_SIANG[0] < pertemuan.selesai:
        total += PENALTI_JUMAT_SIANG
    if pertemuan.hari in preferensi.hindari_hari:
        total += PENALTI_HARI
    return total


def penalti_pilihan(pilihan, preferensi):
    return sum(penalti_pertemuan(per, preferensi)
               for per in pilihan.pertemuan)


def penalti_jeda(jeda, jeda_maks):
    """Penalti satu jeda antarkelas (menit) terhadap batas jeda_maks."""
    if jeda <= jeda_maks:
        return 0
    return PENALTI_JEDA_PER_JAM * math.ceil((jeda - jeda_maks) / 60)


def nilai_solusi(terpilih, preferensi):
    """(skor, rincian) untuk daftar [(MataKuliah, Pilihan)].

    Rincian: [{"jenis", "penalti", "keterangan"}] hanya yang kena,
    supaya skor bisa diaudit pengguna.
    """
    if preferensi is None or not preferensi.aktif:
        return 100, []
    rincian = []

    def tambah(jenis, penalti, keterangan):
        if penalti:
            rincian.append({"jenis": jenis, "penalti": penalti,
                            "keterangan": keterangan})

    for mk, p in terpilih:
        for per in p.pertemuan:
            label = "%s kelas %s %s %s-%s" % (
                bersih_teks(mk.kode), bersih_teks(p.kelas),
                HARI[per.hari], format_jam(per.mulai),
                format_jam(per.selesai))
            if preferensi.hindari_pagi and per.mulai < BATAS_PAGI:
                tambah("pagi", PENALTI_PAGI,
                       "%s mulai sebelum 09:00" % label)
            if preferensi.hindari_jumat_siang and per.hari == 4 \
                    and per.mulai < JUMAT_SIANG[1] \
                    and JUMAT_SIANG[0] < per.selesai:
                tambah("jumat_siang", PENALTI_JUMAT_SIANG,
                       "%s beririsan Jumat 11:00-13:00" % label)
            if per.hari in preferensi.hindari_hari:
                tambah("hari_dihindari", PENALTI_HARI,
                       "%s pada hari yang dihindari" % label)
    if preferensi.jeda_maks is not None:
        per_hari = {}
        for mk, p in terpilih:
            for per in p.pertemuan:
                per_hari.setdefault(per.hari, []).append((per, mk, p))
        for hari in sorted(per_hari):
            isi = sorted(per_hari[hari],
                         key=lambda x: (x[0].mulai, x[0].selesai,
                                        x[1].kode, x[2].kelas))
            for (a, mka, _), (b, mkb, _) in zip(isi, isi[1:]):
                jeda = b.mulai - a.selesai
                if jeda > preferensi.jeda_maks:
                    penalti = penalti_jeda(jeda, preferensi.jeda_maks)
                    tambah("jeda", penalti,
                           "jeda %s %s-%s antara %s dan %s melebihi "
                           "%d menit" % (HARI[hari], format_jam(a.selesai),
                                         format_jam(b.mulai),
                                         bersih_teks(mka.kode),
                                         bersih_teks(mkb.kode),
                                         preferensi.jeda_maks))
    if preferensi.hari_kosong_min:
        terpakai = {per.hari for _, p in terpilih for per in p.pertemuan}
        kosong = [h for h in range(5) if h not in terpakai]
        kurang = preferensi.hari_kosong_min - len(kosong)
        if kurang > 0:
            tambah("hari_kosong", PENALTI_HARI_KOSONG * kurang,
                   "hari kosong Senin-Jumat hanya %d (%s), target %d"
                   % (len(kosong),
                      ", ".join(HARI[h] for h in kosong) or "tidak ada",
                      preferensi.hari_kosong_min))
    total = sum(r["penalti"] for r in rincian)
    return max(0, 100 - total), rincian
