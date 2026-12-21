"""Analisis pilihan kelas: bentrok, total SKS, dan pasangan mustahil."""
from dataclasses import dataclass, field

from .model import Bentrok


def parse_pilihan(rencana, teks):
    """'IF301=A,IF302=B' -> daftar (MataKuliah, Pilihan) sesuai urutan katalog.

    Kode/kelas tidak peka huruf besar-kecil. Kode yang sama dua kali,
    kode tak dikenal, atau kelas tak dikenal adalah galat.
    """
    terpilih = {}
    for potong in str(teks).split(","):
        potong = potong.strip()
        if not potong:
            continue
        if "=" not in potong:
            raise ValueError("pilihan %r tidak berbentuk KODE=KELAS" % potong)
        kode, kelas = (b.strip() for b in potong.split("=", 1))
        mk = rencana.cari(kode)
        if mk is None:
            raise ValueError("kode mata kuliah %s tidak ada di katalog "
                             "(ada: %s)" % (kode, ", ".join(
                                 m.kode for m in rencana.mata_kuliah)))
        if mk.kode in terpilih:
            raise ValueError("mata kuliah %s dipilih dua kali" % mk.kode)
        pilihan = mk.cari_pilihan(kelas)
        if pilihan is None:
            raise ValueError("%s %s tidak punya kelas %s (ada: %s)"
                             % (mk.kode, mk.nama, kelas,
                                ", ".join(p.kelas for p in mk.pilihan)))
        terpilih[mk.kode] = (mk, pilihan)
    if not terpilih:
        raise ValueError("tidak ada pilihan yang diberikan")
    return [terpilih[mk.kode] for mk in rencana.mata_kuliah
            if mk.kode in terpilih]


@dataclass
class HasilCek:
    terpilih: list = field(default_factory=list)   # [(MataKuliah, Pilihan)]
    bentrok: list = field(default_factory=list)    # [Bentrok]
    batas_sks: int = 24
    wajib_belum: list = field(default_factory=list)  # [MataKuliah]

    @property
    def total_sks(self):
        return sum(mk.sks for mk, _ in self.terpilih)

    @property
    def lewat_batas(self):
        return self.total_sks > self.batas_sks

    @property
    def aman(self):
        return not self.bentrok and not self.lewat_batas

    def ke_dict(self):
        return {
            "aman": self.aman,
            "total_sks": self.total_sks,
            "batas_sks": self.batas_sks,
            "lewat_batas": self.lewat_batas,
            "terpilih": [{"kode": mk.kode, "nama": mk.nama, "sks": mk.sks,
                          "wajib": mk.wajib, **p.ke_dict()}
                         for mk, p in self.terpilih],
            "bentrok": [b.ke_dict() for b in self.bentrok],
            "wajib_belum_dipilih": [{"kode": mk.kode, "nama": mk.nama,
                                     "sks": mk.sks}
                                    for mk in self.wajib_belum],
        }


def cek_pilihan(rencana, terpilih):
    """Periksa bentrok antar pilihan terpilih + total SKS vs batas."""
    bentrok = []
    for i, (mk_a, p_a) in enumerate(terpilih):
        for mk_b, p_b in terpilih[i + 1:]:
            for pa, pb in p_a.bentrok_dengan(p_b):
                bentrok.append(Bentrok(mk_a.kode, mk_a.nama, p_a.kelas,
                                       mk_b.kode, mk_b.nama, p_b.kelas,
                                       pa, pb))
    kode_terpilih = {mk.kode for mk, _ in terpilih}
    wajib_belum = [mk for mk in rencana.mata_kuliah
                   if mk.wajib and mk.kode not in kode_terpilih]
    return HasilCek(list(terpilih), bentrok, rencana.batas_sks, wajib_belum)


def pasangan_mustahil(rencana):
    """Pasangan mata kuliah yang SEMUA kombinasi kelasnya bentrok.

    Dua mata kuliah seperti ini tidak akan pernah bisa diambil bersamaan
    semester ini, apa pun kelas yang dipilih — penting diketahui sebelum
    mulai menyusun, bukan sesudah frustrasi mencoba.
    """
    hasil = []
    daftar = rencana.mata_kuliah
    for i, a in enumerate(daftar):
        for b in daftar[i + 1:]:
            if all(pa.bentrok_dengan(pb)
                   for pa in a.pilihan for pb in b.pilihan):
                hasil.append((a, b))
    return hasil


def tanpa_pasangan(rencana):
    """Mata kuliah wajib yang bentrok dengan semua kelas mata kuliah wajib lain
    tertentu sudah tercakup pasangan_mustahil; fungsi ini mencari mata kuliah
    yang setiap kelasnya bentrok dengan minimal satu kelas dari mata kuliah
    lain yang sama — alias tidak punya kelas yang 'bersih' terhadap katalog.
    """
    hasil = []
    for mk in rencana.mata_kuliah:
        bersih = False
        for p in mk.pilihan:
            if all(not p.bentrok_dengan(pb)
                   for lain in rencana.mata_kuliah if lain is not mk
                   for pb in lain.pilihan):
                bersih = True
                break
        if not bersih:
            hasil.append(mk)
    return hasil
