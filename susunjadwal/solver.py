"""Solver constraint: cari kombinasi kelas bebas bentrok secara otomatis.

Backtracking dengan MRV (variabel dengan pilihan layak paling sedikit
dikerjakan dulu) + forward checking (mata kuliah wajib yang belum
ditempatkan harus tetap punya minimal satu kelas yang cocok dengan yang
sudah terpilih, dan total SKS wajib yang tersisa harus muat di batas).

Aturan mainnya:

- Mata kuliah **wajib** harus terambil, tepat satu kelas.
- Mata kuliah **pilihan** boleh tidak diambil — tapi peringkat solusi
  menghargai pilihan yang terambil (SKS pilihan terbanyak di peringkat
  pertama), jadi solver tidak mengembalikan jadwal kosong/melompong
  semua pilihan hanya demi bebas bentrok.
- Total SKS tidak boleh melewati batas.
- Larangan waktu (mis. kerja paruh waktu Jumat 11:00-13:00) berlaku
  untuk semua pertemuan, termasuk kelas multi-pertemuan teori+praktikum.

Peringkat solusi (deterministik): SKS pilihan terambil terbanyak, lalu
jumlah mata kuliah pilihan terambil terbanyak, lalu skor preferensi
tertinggi (preferensi lunak, lihat preferensi.py — tidak pernah
mengalahkan wajib/batas SKS/larangan), lalu hari kuliah terpakai
paling sedikit, lalu urutan kelas menurut katalog. Jumlah solusi yang
dikembalikan dibatasi (``maks``) dan pencarian memakai branch-and-bound
leksikografis (kunci optimistis: SKS pilihan + jumlah pilihan + skor
preferensi maksimum yang masih bisa dicapai *oleh penyelesaian yang
menyamai SKS/jumlah optimistis itu* — termasuk batas bawah penalti
jeda dan hari kosong, bukan nol — + hari terpakai + nama kelas) supaya
katalog besar yang semua kelasnya saling cocok tidak meledak
kombinatorial; bila batas node tercapai, hasil
ditandai ``terpotong`` dengan jujur. Katalog dibatasi
``MAKS_MATA_KULIAH`` mata kuliah.
"""
import re
from dataclasses import dataclass, field

from .model import (HARI, MAKS_MATA_KULIAH, Pertemuan, bersih_teks,
                    format_jam, indeks_hari, parse_jam)
from .preferensi import (PENALTI_HARI_KOSONG, Preferensi, nilai_solusi,
                         penalti_jeda, penalti_pilihan)

_BATAS_NODE_BAWAAN = 200_000


@dataclass(frozen=True)
class Larangan:
    """Rentang waktu yang tidak boleh dipakai kuliah."""
    hari: int
    mulai: int
    selesai: int

    def label(self):
        return "%s %s-%s" % (HARI[self.hari], format_jam(self.mulai),
                             format_jam(self.selesai))

    def kena(self, pertemuan):
        return pertemuan.tumpang_tindih(
            Pertemuan(self.hari, self.mulai, self.selesai))

    def ke_dict(self):
        return {"hari": HARI[self.hari], "mulai": format_jam(self.mulai),
                "selesai": format_jam(self.selesai)}


_POLA_LARANGAN = re.compile(
    r"^\s*([A-Za-z']+)\s*:?\s*(\d{1,2}[:.]\d{2})\s*-\s*(\d{1,2}[:.]\d{2})\s*$")


def parse_larangan(teks):
    """'Jumat 11:00-13:00, Senin 08:00-10:00' -> daftar Larangan.

    Teks kosong menghasilkan daftar kosong. Format yang salah adalah
    galat yang menyebut potongannya, bukan diabaikan diam-diam.
    """
    hasil = []
    if teks is None or not str(teks).strip():
        return hasil
    for potong in str(teks).split(","):
        potong = potong.strip()
        if not potong:
            raise ValueError("larangan waktu ada potongan kosong "
                             "(periksa koma berlebih)")
        cocok = _POLA_LARANGAN.match(potong)
        if not cocok:
            raise ValueError(
                "larangan waktu %r tidak berbentuk 'Hari JJ:MM-JJ:MM' "
                "(contoh: Jumat 11:00-13:00)" % potong)
        hari = indeks_hari(cocok.group(1))
        mulai = parse_jam(cocok.group(2))
        selesai = parse_jam(cocok.group(3))
        if hari is None:
            raise ValueError("larangan waktu %r: hari %r tidak dikenal "
                             "(Senin..Minggu)" % (potong, cocok.group(1)))
        if mulai is None or selesai is None:
            raise ValueError("larangan waktu %r: jam tidak valid "
                             "(jam 0-24, menit 0-59)" % potong)
        if selesai <= mulai:
            raise ValueError("larangan waktu %r: jam selesai harus "
                             "setelah jam mulai" % potong)
        hasil.append(Larangan(hari, mulai, selesai))
    return hasil


@dataclass
class Solusi:
    terpilih: list = field(default_factory=list)      # [(MataKuliah, Pilihan)]
    tidak_diambil: list = field(default_factory=list)  # [(MataKuliah, alasan)]
    skor: int = 100
    rincian_penalti: list = field(default_factory=list)

    @property
    def total_sks(self):
        return sum(mk.sks for mk, _ in self.terpilih)

    @property
    def sks_pilihan(self):
        return sum(mk.sks for mk, _ in self.terpilih if not mk.wajib)

    @property
    def jumlah_pilihan(self):
        return sum(1 for mk, _ in self.terpilih if not mk.wajib)

    @property
    def hari_terpakai(self):
        return len({per.hari for _, p in self.terpilih
                    for per in p.pertemuan})

    def kunci_peringkat(self, urutan_katalog):
        kelas = {mk.kode: p.kelas for mk, p in self.terpilih}
        return (-self.sks_pilihan, -self.jumlah_pilihan, -self.skor,
                self.hari_terpakai,
                tuple(kelas.get(kode, "~") for kode in urutan_katalog))

    def ke_dict(self, batas_sks):
        return {
            "total_sks": self.total_sks,
            "batas_sks": batas_sks,
            "sks_pilihan_terambil": self.sks_pilihan,
            "hari_terpakai": self.hari_terpakai,
            "skor": self.skor,
            "rincian_penalti": list(self.rincian_penalti),
            "terpilih": [{"kode": mk.kode, "nama": mk.nama, "sks": mk.sks,
                          "wajib": mk.wajib, **p.ke_dict()}
                         for mk, p in self.terpilih],
            "tidak_diambil": [{"kode": mk.kode, "nama": mk.nama,
                               "sks": mk.sks, "alasan": alasan}
                              for mk, alasan in self.tidak_diambil],
        }


@dataclass
class HasilCari:
    solusi: list = field(default_factory=list)       # [Solusi] terurut peringkat
    alasan_gagal: list = field(default_factory=list)  # [str] bila tidak ada solusi
    terpotong: bool = False
    batas_sks: int = 24
    larangan: list = field(default_factory=list)
    preferensi: object = None

    @property
    def ada(self):
        return bool(self.solusi)

    def ke_dict(self):
        return {
            "ada_solusi": self.ada,
            "batas_sks": self.batas_sks,
            "larangan": [l.ke_dict() for l in self.larangan],
            "preferensi": (self.preferensi.ke_dict()
                           if self.preferensi is not None else None),
            "terpotong": self.terpotong,
            "solusi": [s.ke_dict(self.batas_sks) for s in self.solusi],
            "alasan_gagal": list(self.alasan_gagal),
        }


def _domain(mk, larangan):
    """Kelas mk yang tidak menabrak larangan waktu mana pun."""
    return [p for p in mk.pilihan
            if not any(l.kena(per) for l in larangan for per in p.pertemuan)]


def _alasan_tidak_diambil(mk, terpilih, batas_sks, larangan):
    domain = _domain(mk, larangan)
    if not domain:
        return "semua kelasnya menabrak larangan waktu"
    total = sum(m.sks for m, _ in terpilih)
    bebas = [p for p in domain
             if not any(p.bentrok_dengan(q) for _, q in terpilih)]
    if bebas and total + mk.sks > batas_sks:
        return ("jadwalnya muat, tapi SKS-nya lewat batas "
                "(%d + %d > %d)" % (total, mk.sks, batas_sks))
    if bebas:
        return "tidak terambil pada kombinasi peringkat ini"
    penabrak = sorted({bersih_teks(m.kode) for p in domain
                       for m, q in terpilih if p.bentrok_dengan(q)})
    return "semua kelasnya bentrok dengan %s" % ", ".join(penabrak)


def cari_solusi(rencana, maks=5, larangan=(), preferensi=None,
                batas_node=_BATAS_NODE_BAWAAN):
    """Cari sampai ``maks`` solusi terbaik menurut peringkat di docstring."""
    if isinstance(maks, bool) or not isinstance(maks, int) or not 1 <= maks <= 50:
        raise ValueError("maks harus bilangan bulat antara 1 dan 50, "
                         "dapat %r" % (maks,))
    larangan = list(larangan or ())
    if preferensi is None:
        preferensi = Preferensi()
    batas = rencana.batas_sks
    daftar = list(rencana.mata_kuliah)
    if len(daftar) > MAKS_MATA_KULIAH:
        raise ValueError(
            "katalog berisi %d mata kuliah, melebihi batas %d — "
            "satu katalog untuk satu semester; pecah katalognya"
            % (len(daftar), MAKS_MATA_KULIAH))
    domain = {mk.kode: _domain(mk, larangan) for mk in daftar}
    wajib = [mk for mk in daftar if mk.wajib]

    # --- Penjelasan kegagalan yang bisa dipastikan di muka -------------
    alasan = []
    if rencana.total_sks_wajib > batas:
        alasan.append(
            "SKS mata kuliah wajib saja sudah %d, melewati batas %d — "
            "naikkan batas SKS atau kurangi mata kuliah wajib"
            % (rencana.total_sks_wajib, batas))
    for mk in wajib:
        if not domain[mk.kode]:
            alasan.append(
                "%s %s: semua kelasnya menabrak larangan waktu (%s)"
                % (bersih_teks(mk.kode), bersih_teks(mk.nama),
                   ", ".join(l.label() for l in larangan) or "-"))
    mustahil = []
    for i, a in enumerate(wajib):
        for b in wajib[i + 1:]:
            if domain[a.kode] and domain[b.kode] and all(
                    pa.bentrok_dengan(pb)
                    for pa in domain[a.kode] for pb in domain[b.kode]):
                mustahil.append((a, b))
                alasan.append(
                    "%s %s dan %s %s sama-sama wajib, tapi semua kombinasi "
                    "kelasnya bentrok — keduanya tidak bisa diambil "
                    "bersamaan semester ini"
                    % (bersih_teks(a.kode), bersih_teks(a.nama),
                       bersih_teks(b.kode), bersih_teks(b.nama)))
    if alasan:
        return HasilCari([], alasan, False, batas, larangan, preferensi)

    urutan_katalog = [mk.kode for mk in daftar]
    solusi = []          # [(kunci_peringkat, Solusi)] terurut menaik
    penempatan = {}      # kode -> Pilihan atau None (pilihan tidak diambil)
    node = [0]
    terpotong = [False]

    # Penalti jeda terkecil yang mungkin untuk satu celah antarkelas di
    # katalog ini (pasangan pertemuan sehari yang tidak tumpang tindih,
    # dari mata kuliah berbeda atau kelas yang sama). Celah mana pun di
    # solusi akhir adalah pasangan seperti itu, jadi penaltinya tidak
    # pernah di bawah nilai ini. Dihitung sekali; 0 bila tidak ada
    # pasangan / preferensi jeda tidak aktif.
    penalti_jeda_terkecil = 0
    if preferensi.jeda_maks is not None:
        pertemuan_semua = [(mk.kode, id(p), per)
                           for mk in daftar for p in domain[mk.kode]
                           for per in p.pertemuan]
        penalti_jeda_terkecil = None
        for kode_a, id_a, a in pertemuan_semua:
            for kode_b, id_b, b in pertemuan_semua:
                if a is b or a.hari != b.hari or a.selesai > b.mulai:
                    continue
                if kode_a == kode_b and id_a != id_b:
                    continue  # dua kelas mata kuliah yang sama
                nilai = penalti_jeda(b.mulai - a.selesai,
                                     preferensi.jeda_maks)
                if penalti_jeda_terkecil is None \
                        or nilai < penalti_jeda_terkecil:
                    penalti_jeda_terkecil = nilai
                    if nilai == 0:
                        break
            if penalti_jeda_terkecil == 0:
                break
        if penalti_jeda_terkecil is None:
            penalti_jeda_terkecil = 0

    def layak(mk, pilihan, total_sks):
        if pilihan is None:
            return True
        if total_sks + mk.sks > batas:
            return False
        return not any(pilihan.bentrok_dengan(q)
                       for q in penempatan.values() if q is not None)

    def opsi_layak(mk, total_sks):
        hasil = [p for p in domain[mk.kode] if layak(mk, p, total_sks)]
        if not mk.wajib:
            hasil.append(None)  # pilihan boleh tidak diambil, dicoba terakhir
        return hasil

    def catat_solusi():
        terpilih = [(mk, penempatan[mk.kode]) for mk in daftar
                    if penempatan.get(mk.kode) is not None]
        tidak = [(mk, _alasan_tidak_diambil(mk, terpilih, batas, larangan))
                 for mk in daftar
                 if not mk.wajib and penempatan.get(mk.kode) is None]
        skor, rincian = nilai_solusi(terpilih, preferensi)
        sol = Solusi(terpilih, tidak, skor, rincian)
        solusi.append((sol.kunci_peringkat(urutan_katalog), sol))
        solusi.sort(key=lambda x: x[0])
        del solusi[maks:]

    def kunci_optimistis(belum, total_sks, sks_pilihan, jumlah_pilihan):
        """Batas bawah kunci peringkat untuk semua penyelesaian cabang ini.

        Kunci penyelesaian mana pun >= kunci ini secara leksikografis.
        SKS/jumlah pilihan dihitung seoptimistis mungkin; komponen
        berikutnya (skor, hari, nama kelas) hanya perlu sah untuk
        penyelesaian yang *menyamai* SKS/jumlah optimistis itu —
        penyelesaian yang kalah di SKS/jumlah sudah kalah sebelum skor
        dibandingkan. Itu penting: mata kuliah pilihan yang harus
        terambil demi menyamai SKS/jumlah optimistis tidak boleh
        dianggap bebas penalti seolah-olah boleh ditinggalkan (bound
        lama mengabaikan penalti jeda/hari-kosong sama sekali, sehingga
        katalog yang semua kelasnya cocok tidak pernah terpotong bila
        preferensi jeda/hari-kosong aktif). Batas bawah penalti untuk
        penyelesaian penyamai itu:

        - per-pertemuan: yang sudah terpasang + penalti terkecil kelas
          cocok tiap wajib tersisa dan tiap pilihan yang wajib terambil
          demi seri (tanpanya SKS/jumlah optimistis tak tercapai);
        - hari kosong: hari Senin-Jumat yang sudah terpakai tidak bisa
          kosong lagi, ditambah hari kerja baru yang pasti dibuka mata
          kuliah yang wajib terambil (kemasan rakus atas semesta hari
          yang saling lepas);
        - jeda: maksimum dari (a) celah antarpertemuan terpasang yang
          tidak bisa diisi pertemuan tersisa mana pun yang masih cocok
          (celah itu pasti tetap berurutan di solusi akhir) dan
          (b) hitungan celah: pertemuan akhir >= pertemuan terpasang +
          pertemuan minimum mata kuliah wajib terambil, celah =
          pertemuan - hari terpakai, dan tiap celah penaltinya >=
          penalti jeda terkecil katalog.

        Skor dan hari ditukar lewat skenario hari terpakai d: untuk tiap
        d yang mungkin, kunci skenario memakai batas penalti jeda dan
        hari kosong pada d itu (hari sedikit = celah banyak = penalti
        jeda besar; hari banyak = hari kerja terpakai banyak = penalti
        hari kosong besar), lalu diambil kunci skenario terkecil.
        Penyelesaian penyamai jatuh di satu skenario dan kuncinya >=
        kunci skenario itu >= minimumnya.
        Mengembalikan None bila cabang ini sudah mustahil (wajib
        tersisa tidak punya kelas yang cocok / tidak muat).
        """
        terpasang = [q for q in penempatan.values() if q is not None]
        hari_ini = {per.hari for q in terpasang for per in q.pertemuan}
        kapasitas = batas - total_sks - sum(mk.sks for mk in belum
                                            if mk.wajib)
        if kapasitas < 0:
            return None
        cocok_map = {}
        layak_pilihan = []
        for mk in belum:
            cocok = [p for p in domain[mk.kode]
                     if not any(p.bentrok_dengan(q) for q in terpasang)]
            cocok_map[mk.kode] = cocok
            if mk.wajib:
                if not cocok:
                    return None
            elif cocok and mk.sks <= kapasitas:
                layak_pilihan.append(mk)
        sks_maks = sks_pilihan + min(
            kapasitas, sum(mk.sks for mk in layak_pilihan))
        jumlah_maks = jumlah_pilihan
        sisa = kapasitas
        for sks in sorted(mk.sks for mk in layak_pilihan):
            if sks <= sisa:
                sisa -= sks
                jumlah_maks += 1
        # Pilihan yang wajib terambil demi menyamai sks_maks/jumlah_maks:
        # tanpanya, SKS tambahan terbanyak (dibatasi kapasitas) atau
        # jumlah tambahan terbanyak dari pilihan layak lain saja sudah
        # kurang dari yang dibutuhkan untuk seri.
        perlu_sks = sks_maks - sks_pilihan
        perlu_jumlah = jumlah_maks - jumlah_pilihan
        total_layak_sks = sum(mk.sks for mk in layak_pilihan)
        harus = [mk for mk in belum if mk.wajib]
        for mk in layak_pilihan:
            if min(kapasitas, total_layak_sks - mk.sks) < perlu_sks \
                    or len(layak_pilihan) - 1 < perlu_jumlah:
                harus.append(mk)
        kode_harus = {mk.kode for mk in harus}
        kode_layak = {mk.kode for mk in layak_pilihan}

        penalti_pertemuan_min = sum(penalti_pilihan(q, preferensi)
                                    for q in terpasang)
        for mk in harus:
            penalti_pertemuan_min += min(
                penalti_pilihan(p, preferensi) for p in cocok_map[mk.kode])

        def hari_baru_pasti(batas_hari):
            """Batas bawah hari baru (< batas_hari) yang pasti dibuka.

            Tiap mata kuliah wajib terambil membuka minimal
            ``min_baru`` hari baru dari semestanya (gabungan hari kelas
            cocoknya di luar hari terpasang); mata kuliah yang semestanya
            saling lepas membuka hari yang saling lepas pula, jadi
            min_baru mereka boleh dijumlahkan (kemasan rakus).
            """
            calon = []
            for mk in harus:
                semesta = set()
                min_baru = None
                for p in cocok_map[mk.kode]:
                    baru = {per.hari for per in p.pertemuan
                            if per.hari < batas_hari} - hari_ini
                    semesta |= baru
                    min_baru = len(baru) if min_baru is None \
                        else min(min_baru, len(baru))
                if min_baru:
                    calon.append((len(semesta), mk.kode, semesta, min_baru))
            calon.sort()
            terpakai = set()
            total = 0
            for _, _, semesta, min_baru in calon:
                if not semesta & terpakai:
                    terpakai |= semesta
                    total += min_baru
            return total

        hari_bawah = len(hari_ini) + hari_baru_pasti(7)
        # Hari kerja terpakai paling sedikit (dasar untuk penalti hari
        # kosong; per skenario hari di bawah bisa lebih besar).
        hari_kerja_ini = len({h for h in hari_ini if h < 5})
        hari_kerja_min_dasar = hari_kerja_ini + hari_baru_pasti(5)

        # Batas bawah penalti jeda: celah terpasang yang tak terisi.
        jeda_tetap = 0
        pertemuan_min = sum(len(q.pertemuan) for q in terpasang)
        hari_maks = set(hari_ini)
        if preferensi.jeda_maks is not None:
            pertemuan_sisa = [per for mk in belum
                              if mk.wajib or mk.kode in kode_layak
                              for p in cocok_map[mk.kode]
                              for per in p.pertemuan]
            per_hari = {}
            for q in terpasang:
                for per in q.pertemuan:
                    per_hari.setdefault(per.hari, []).append(per)
            for hari, isi in per_hari.items():
                isi.sort(key=lambda per: (per.mulai, per.selesai))
                for a, b in zip(isi, isi[1:]):
                    if b.mulai - a.selesai <= preferensi.jeda_maks:
                        continue
                    if not any(per.hari == hari
                               and a.selesai <= per.mulai
                               and per.selesai <= b.mulai
                               for per in pertemuan_sisa):
                        jeda_tetap += penalti_jeda(
                            b.mulai - a.selesai, preferensi.jeda_maks)
        for mk in harus:
            pertemuan_min += min(len(p.pertemuan)
                                 for p in cocok_map[mk.kode])
        for mk in belum:
            if mk.wajib or mk.kode in kode_layak:
                for p in cocok_map[mk.kode]:
                    hari_maks |= {per.hari for per in p.pertemuan}

        kelas_optimistis = {}
        for mk in belum:
            cocok = cocok_map[mk.kode]
            if mk.kode in kode_harus:
                kelas_optimistis[mk.kode] = min(p.kelas for p in cocok)
            elif mk.kode in kode_layak:
                kelas_optimistis[mk.kode] = min(
                    min(p.kelas for p in cocok), "~")
            else:
                kelas_optimistis[mk.kode] = "~"
        tuple_kelas = tuple(
            penempatan[kode].kelas if penempatan.get(kode) is not None
            else "~" if kode in penempatan
            else kelas_optimistis[kode]
            for kode in urutan_katalog)

        # Hari akhir pekan yang masih bisa dibuka tanpa memakai hari
        # kerja baru; selebihnya, skenario dengan hari terpakai banyak
        # pasti memakai hari kerja sebanyak selisihnya.
        akhir_pekan_tersedia = len({5, 6} & hari_maks - hari_ini)
        kunci_skenario = []
        for hari in range(hari_bawah, max(hari_bawah, len(hari_maks)) + 1):
            jeda_min = jeda_tetap
            if preferensi.jeda_maks is not None:
                jeda_min = max(
                    jeda_min,
                    max(0, pertemuan_min - hari) * penalti_jeda_terkecil)
            penalti_kosong_min = 0
            if preferensi.hari_kosong_min:
                hari_kerja_min = max(
                    hari_kerja_min_dasar,
                    hari_kerja_ini + max(
                        0, hari - len(hari_ini) - akhir_pekan_tersedia))
                kosong_maks = max(0, 5 - hari_kerja_min)
                penalti_kosong_min = PENALTI_HARI_KOSONG * max(
                    0, preferensi.hari_kosong_min - kosong_maks)
            penalti_min = (penalti_pertemuan_min + penalti_kosong_min
                           + jeda_min)
            skor_maks = max(0, 100 - penalti_min)
            kunci_skenario.append((-sks_maks, -jumlah_maks, -skor_maks,
                                   hari, tuple_kelas))
        return min(kunci_skenario)

    def cari(total_sks, sks_pilihan_terambil, jumlah_pilihan_terambil):
        if terpotong[0]:
            return
        node[0] += 1
        if node[0] > batas_node:
            terpotong[0] = True
            return
        belum = [mk for mk in daftar if mk.kode not in penempatan]
        if not belum:
            catat_solusi()
            return
        # Branch-and-bound leksikografis: bila daftar solusi sudah penuh
        # dan kunci optimistis cabang ini tidak bisa mengalahkan solusi
        # terburuk yang tersimpan, cabang ini tidak perlu diteruskan.
        # (Bound SKS saja tidak cukup: katalog yang semua kelasnya saling
        # cocok punya banyak kombinasi tukar-kelas ber-SKS sama.)
        if len(solusi) >= maks:
            optimistis = kunci_optimistis(belum, total_sks,
                                          sks_pilihan_terambil,
                                          jumlah_pilihan_terambil)
            if optimistis is None or optimistis >= solusi[-1][0]:
                return
        # Forward checking SKS: wajib yang tersisa harus tetap muat.
        if total_sks + sum(mk.sks for mk in belum if mk.wajib) > batas:
            return
        # MRV: variabel dengan opsi layak paling sedikit; wajib didahulukan
        # saat seri, lalu urutan katalog supaya deterministik.
        kandidat = []
        for idx, mk in enumerate(belum):
            opsi = opsi_layak(mk, total_sks)
            if mk.wajib and not opsi:
                return  # forward checking: wajib ini sudah mustahil
            kandidat.append((len(opsi), 0 if mk.wajib else 1, idx, mk, opsi))
        kandidat.sort(key=lambda x: (x[0], x[1], x[2]))
        _, _, _, mk, opsi = kandidat[0]
        # Coba kelas yang membuka hari baru paling sedikit dulu (lalu nama
        # kelas) supaya solusi peringkat atas ditemukan lebih awal dan
        # bound di atas memangkas lebih banyak; "tidak diambil" terakhir.
        hari_ini = {per.hari for q in penempatan.values() if q is not None
                    for per in q.pertemuan}
        opsi.sort(key=lambda p: (p is None,
                                 penalti_pilihan(p, preferensi)
                                 if p is not None else 0,
                                 len({per.hari for per in p.pertemuan}
                                     - hari_ini) if p is not None else 0,
                                 p.kelas if p is not None else ""))
        for pilihan in opsi:
            penempatan[mk.kode] = pilihan
            tambah = mk.sks if pilihan is not None else 0
            diambil_pilihan = pilihan is not None and not mk.wajib
            cari(total_sks + tambah,
                 sks_pilihan_terambil + (tambah if diambil_pilihan else 0),
                 jumlah_pilihan_terambil + (1 if diambil_pilihan else 0))
            del penempatan[mk.kode]
            if terpotong[0]:
                return

    cari(0, 0, 0)
    hasil = [sol for _, sol in solusi]
    if not hasil:
        if terpotong[0]:
            alasan = ["pencarian dihentikan sebelum tuntas (katalog "
                      "terlalu besar) dan belum ada solusi yang ditemukan; "
                      "persempit katalog atau longgarkan larangan waktu"]
        else:
            alasan = [
                "tidak ada kombinasi kelas mata kuliah wajib (%s) yang "
                "bebas bentrok sekaligus muat dalam batas %d SKS%s — coba "
                "longgarkan larangan waktu, naikkan batas SKS, atau "
                "tunda salah satu mata kuliah wajib ke semester berikutnya"
                % (", ".join(bersih_teks(mk.kode) for mk in wajib), batas,
                   " dan larangan waktu %s"
                   % ", ".join(l.label() for l in larangan)
                   if larangan else "")]
    return HasilCari(hasil, alasan, terpotong[0], batas, larangan,
                     preferensi)
