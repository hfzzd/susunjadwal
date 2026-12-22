import contextlib
import io
import itertools
import json
import os
import random
import tempfile
import unittest

from susunjadwal.cli import main
from susunjadwal.model import (MAKS_MATA_KULIAH, MataKuliah, Pertemuan,
                               Pilihan, Rencana, bersih_teks)
from susunjadwal.parser import baca_csv, baca_json
from susunjadwal.solver import Larangan, cari_solusi, parse_larangan


def mk(kode, sks=3, wajib=True, kelas=(("A", 0, 480, 600),)):
    """kelas: tuple (nama, hari, mulai, selesai) atau (nama, ((hari, m, s), ...))."""
    pilihan = []
    for item in kelas:
        if isinstance(item[1], tuple):
            pertemuan = tuple(Pertemuan(h, m, s) for h, m, s in item[1])
        else:
            pertemuan = (Pertemuan(item[1], item[2], item[3]),)
        pilihan.append(Pilihan(item[0], "", pertemuan))
    return MataKuliah(kode, "MK " + kode, sks, wajib, tuple(pilihan))


def terpilih(solusi):
    return [(m.kode, p.kelas) for m, p in solusi.terpilih]


class TestSolver(unittest.TestCase):
    def test_wajib_terambil_pilihan_dibuang_bila_bentrok(self):
        r = Rencana((mk("W1"), mk("E1", wajib=False)), 24)
        hasil = cari_solusi(r)
        self.assertTrue(hasil.ada)
        self.assertEqual(terpilih(hasil.solusi[0]), [("W1", "A")])
        kode, alasan = hasil.solusi[0].tidak_diambil[0]
        self.assertEqual(kode.kode, "E1")
        self.assertIn("bentrok dengan W1", alasan)

    def test_semua_pilihan_tanpa_wajib(self):
        r = Rencana((mk("E1", wajib=False), mk("E2", wajib=False)), 24)
        hasil = cari_solusi(r, maks=3)
        self.assertEqual([s.total_sks for s in hasil.solusi], [3, 3, 0])
        self.assertEqual(terpilih(hasil.solusi[0]), [("E1", "A")])
        self.assertEqual(terpilih(hasil.solusi[1]), [("E2", "A")])

    def test_peringkat_besar_vs_dua_kecil(self):
        besar = mk("BIG", sks=6, wajib=False, kelas=(("A", 0, 480, 600),))
        kecil1 = mk("S1", sks=3, wajib=False, kelas=(("A", 0, 480, 540),))
        kecil2 = mk("S2", sks=3, wajib=False, kelas=(("A", 0, 540, 600),))
        hasil = cari_solusi(Rencana((besar, kecil1, kecil2), 24), maks=3)
        # SKS seri 6=3+3, jumlah pilihan lebih banyak menang.
        self.assertEqual([m.kode for m, _ in hasil.solusi[0].terpilih],
                         ["S1", "S2"])
        self.assertEqual([m.kode for m, _ in hasil.solusi[1].terpilih],
                         ["BIG"])
        kecil2b = mk("S2", sks=2, wajib=False, kelas=(("A", 0, 540, 600),))
        hasil = cari_solusi(Rencana((besar, kecil1, kecil2b), 24), maks=3)
        self.assertEqual([m.kode for m, _ in hasil.solusi[0].terpilih],
                         ["BIG"])

    def test_peringkat_hari_paling_sedikit(self):
        w1 = mk("W1", kelas=(("A", 0, 480, 600), ("B", 1, 480, 600)))
        w2 = mk("W2", kelas=(("A", 0, 600, 720), ("B", 2, 480, 600)))
        hasil = cari_solusi(Rencana((w1, w2), 24), maks=4)
        self.assertEqual(hasil.solusi[0].hari_terpakai, 1)
        self.assertEqual(terpilih(hasil.solusi[0]),
                         [("W1", "A"), ("W2", "A")])

    def test_deterministik(self):
        r = Rencana(tuple(
            mk("MK%d" % i, wajib=i % 2 == 0,
               kelas=(("A", i % 5, 480, 540), ("B", (i + 1) % 5, 600, 660)))
            for i in range(8)), 24)
        kunci = [s.kunci_peringkat([m.kode for m in r.mata_kuliah])
                 for s in cari_solusi(r).solusi]
        for _ in range(3):
            self.assertEqual(kunci, [s.kunci_peringkat(
                [m.kode for m in r.mata_kuliah])
                for s in cari_solusi(r).solusi])

    def test_larangan_menabrak_pertemuan_kedua(self):
        w = mk("W1", kelas=(("A", ((0, 480, 600), (4, 660, 780))),
                            ("B", ((1, 480, 600), (2, 480, 600)))))
        hasil = cari_solusi(Rencana((w,), 24),
                            larangan=parse_larangan("Jumat 11:00-13:00"))
        self.assertEqual(terpilih(hasil.solusi[0]), [("W1", "B")])

    def test_parse_larangan_format_salah(self):
        for teks in ("Jumat 11-13", "Jumat 11:00-13:00,",
                     "Senin 08:00-10:00,,Selasa 08:00-10:00",
                     "Funday 08:00-10:00", "Jumat 13:00-11:00",
                     "Jumat 25:00-26:00", "11:00-13:00"):
            with self.assertRaises(ValueError, msg=teks):
                parse_larangan(teks)
        self.assertEqual(parse_larangan(""), [])
        self.assertEqual(parse_larangan(None), [])
        lar = parse_larangan("jum'at 11.00-13.00, Senin 08:00-10:00")
        self.assertEqual([l.hari for l in lar], [4, 0])

    def test_wajib_lewat_batas_dijelaskan(self):
        r = Rencana((mk("W1", sks=10), mk("W2", sks=10, kelas=(("A", 1, 480, 600),))), 15)
        hasil = cari_solusi(r)
        self.assertFalse(hasil.ada)
        self.assertIn("melewati batas 15", hasil.alasan_gagal[0])

    def test_pasangan_wajib_mustahil_dijelaskan(self):
        r = Rencana((mk("W1"), mk("W2")), 24)
        hasil = cari_solusi(r)
        self.assertFalse(hasil.ada)
        self.assertIn("W1", hasil.alasan_gagal[0])
        self.assertIn("W2", hasil.alasan_gagal[0])

    def test_semua_kelas_wajib_kena_larangan(self):
        hasil = cari_solusi(Rencana((mk("W1", kelas=(("A", 4, 660, 780),)),), 24),
                            larangan=parse_larangan("Jumat 11:00-13:00"))
        self.assertFalse(hasil.ada)
        self.assertIn("larangan waktu", hasil.alasan_gagal[0])

    def test_alasan_tidak_diambil_sks_dan_larangan(self):
        w = mk("W1", sks=10)
        e_sks = mk("E1", sks=3, wajib=False, kelas=(("A", 1, 480, 600),))
        hasil = cari_solusi(Rencana((w, e_sks), 12))
        self.assertIn("lewat batas", hasil.solusi[0].tidak_diambil[0][1])
        e_lar = mk("E2", wajib=False, kelas=(("A", 4, 660, 780),))
        hasil = cari_solusi(Rencana((w, e_lar), 24),
                            larangan=parse_larangan("Jumat 11:00-13:00"))
        self.assertIn("larangan waktu",
                      hasil.solusi[0].tidak_diambil[0][1])

    def test_maks_tidak_valid(self):
        r = Rencana((mk("W1"),), 24)
        for maks in (0, 51, -1, True, "5"):
            with self.assertRaises(ValueError, msg=repr(maks)):
                cari_solusi(r, maks=maks)
        self.assertTrue(cari_solusi(r, maks=50).ada)

    def test_batas_node_terpotong_jujur(self):
        r = Rencana(tuple(mk("MK%d" % i, wajib=False,
                             kelas=(("A", i % 5, 480, 540),
                                    ("B", (i + 2) % 5, 600, 660)))
                          for i in range(10)), 24)
        hasil = cari_solusi(r, maks=5, batas_node=3)
        self.assertTrue(hasil.terpotong)

    def test_alasan_bebas_bidi(self):
        jahat = MataKuliah("EV\u202eIL", "Nama\u2066Jahat", 3, True,
                           (Pilihan("A", "", (Pertemuan(0, 480, 600),)),))
        e = mk("E1", wajib=False)
        hasil = cari_solusi(Rencana((jahat, e), 24))
        self.assertNotIn("\u202e", hasil.solusi[0].tidak_diambil[0][1])
        hasil = cari_solusi(Rencana((jahat, mk("W2")), 24))
        self.assertNotIn("\u202e", hasil.alasan_gagal[0])
        self.assertNotIn("\u2066", hasil.alasan_gagal[0])


class TestRegresiAuditPagi22Des(unittest.TestCase):
    def katalog_semua_cocok(self, n, nkelas, hari_beda):
        daftar = []
        for i in range(n):
            kelas = []
            for j in range(nkelas):
                hari = j if hari_beda else 0
                kelas.append(("ABCD"[j], hari, 480 + i * 30, 505 + i * 30))
            daftar.append(mk("MK%02d" % i, wajib=False, kelas=tuple(kelas)))
        return Rencana(tuple(daftar), 60)

    def test_katalog_semua_cocok_tidak_meledak(self):
        # Regresi: bound SKS saja menjelajahi semua tukar-kelas ber-SKS
        # sama (12x4 ~3 dtk lalu terpotong). Bukti memakai batas node
        # longgar, bukan timing: selesai tuntas jauh di bawah 5.000 node.
        for hari_beda in (False, True):
            r = self.katalog_semua_cocok(12, 4, hari_beda)
            hasil = cari_solusi(r, maks=5, batas_node=5000)
            self.assertFalse(hasil.terpotong, hari_beda)
            self.assertEqual(len(hasil.solusi), 5)
            self.assertTrue(all(s.sks_pilihan == 36 and s.jumlah_pilihan == 12
                                for s in hasil.solusi))
            self.assertEqual([p.kelas for _, p in hasil.solusi[0].terpilih],
                             ["A"] * 12)
        hasil = cari_solusi(self.katalog_semua_cocok(12, 4, False),
                            maks=5, batas_node=5000)
        self.assertEqual([[p.kelas for _, p in s.terpilih]
                          for s in hasil.solusi],
                         [["A"] * 12, ["A"] * 11 + ["B"],
                          ["A"] * 11 + ["C"], ["A"] * 11 + ["D"],
                          ["A"] * 10 + ["B", "A"]])

    def test_katalog_raksasa_ditolak_rapi(self):
        data = {"mata_kuliah": [
            {"kode": "MK%04d" % i, "nama": "X", "sks": 3, "wajib": False,
             "pilihan": [{"kelas": "A", "hari": "Senin", "mulai": "08:00",
                          "selesai": "09:00"}]}
            for i in range(MAKS_MATA_KULIAH + 1)]}
        with self.assertRaises(ValueError) as ctx:
            baca_json(json.dumps(data))
        self.assertIn("melebihi batas", str(ctx.exception))
        r = Rencana(tuple(mk("MK%04d" % i, wajib=False)
                          for i in range(MAKS_MATA_KULIAH + 1)), 24)
        with self.assertRaises(ValueError):
            cari_solusi(r)

    def test_top5_cocok_brute_force_seed_tetap(self):
        rng = random.Random(20261222)
        for _ in range(120):
            daftar = []
            for i in range(rng.randint(1, 6)):
                kelas = []
                for j in range(rng.randint(1, 3)):
                    pertemuan = []
                    for _ in range(rng.randint(1, 2)):
                        mulai = rng.choice([480, 540, 600, 660, 780])
                        pertemuan.append((rng.randint(0, 4), mulai,
                                          mulai + rng.choice([50, 100])))
                    if len(pertemuan) == 2 and Pertemuan(
                            *pertemuan[0]).tumpang_tindih(
                            Pertemuan(*pertemuan[1])):
                        pertemuan = pertemuan[:1]
                    kelas.append(("ABC"[j], tuple(pertemuan)))
                daftar.append(mk("MK%d" % i,
                                 sks=rng.choice([2, 3, 3, 4, 6]),
                                 wajib=rng.random() < 0.5,
                                 kelas=tuple(kelas)))
            r = Rencana(tuple(daftar), rng.choice([9, 12, 15, 24, 60]))
            larangan = [Larangan(4, 660, 780)] if rng.random() < 0.3 else []
            maks = rng.choice([1, 3, 5])
            hasil = cari_solusi(r, maks=maks, larangan=larangan)
            self.assertFalse(hasil.terpotong)
            urutan = [m.kode for m in daftar]
            dapat = [(s.kunci_peringkat(urutan), tuple(terpilih(s)))
                     for s in hasil.solusi]
            opsi = []
            for m in daftar:
                domain = [p for p in m.pilihan if not any(
                    l.kena(per) for l in larangan for per in p.pertemuan)]
                opsi.append(domain if m.wajib else domain + [None])
            semua = []
            for combo in itertools.product(*opsi):
                ter = [(m, p) for m, p in zip(daftar, combo)
                       if p is not None]
                if sum(m.sks for m, _ in ter) > r.batas_sks:
                    continue
                if any(a.bentrok_dengan(b) for (_, a), (_, b)
                       in itertools.combinations(ter, 2)):
                    continue
                kelas_map = {m.kode: p.kelas for m, p in ter}
                kunci = (-sum(m.sks for m, _ in ter if not m.wajib),
                         -sum(1 for m, _ in ter if not m.wajib),
                         -100,  # tanpa preferensi skor selalu 100
                         len({per.hari for _, p in ter
                              for per in p.pertemuan}),
                         tuple(kelas_map.get(k, "~") for k in urutan))
                semua.append((kunci, tuple((m.kode, p.kelas)
                                            for m, p in ter)))
            semua.sort()
            self.assertEqual(dapat, semua[:maks])


class TestRegresiAuditSore21Des(unittest.TestCase):
    def katalog(self, **timpa):
        data = {"mata_kuliah": [
            {"kode": "IF301", "nama": "Basis Data", "sks": 3,
             "wajib": False,
             "pilihan": [{"kelas": "A", "hari": "Senin", "mulai": "08:00",
                          "selesai": "10:00"}]}]}
        data.update(timpa)
        return data

    def test_kunci_asing_ditolak_semua_level(self):
        with self.assertRaises(ValueError):
            baca_json(json.dumps(self.katalog(asing=1)))
        data = self.katalog()
        data["mata_kuliah"][0]["wajibb"] = True
        with self.assertRaises(ValueError) as ctx:
            baca_json(json.dumps(data))
        self.assertIn("wajibb", str(ctx.exception))
        data = self.katalog()
        data["mata_kuliah"][0]["pilihan"][0]["ruangg"] = "R.1"
        with self.assertRaises(ValueError):
            baca_json(json.dumps(data))
        data = self.katalog()
        data["mata_kuliah"][0]["pilihan"] = [{"kelas": "A", "pertemuan": [
            {"hari": "Senin", "mulai": "08:00", "selesai": "10:00",
             "gedung": "X"}]}]
        with self.assertRaises(ValueError):
            baca_json(json.dumps(data))

    def test_kunci_json_duplikat_ditolak(self):
        teks = ('{"mata_kuliah": [{"kode": "IF301", "kode": "IF302",'
                ' "nama": "X", "sks": 3, "pilihan": [{"kelas": "A",'
                ' "hari": "Senin", "mulai": "08:00", "selesai": "10:00"}]}]}')
        with self.assertRaises(ValueError) as ctx:
            baca_json(teks)
        self.assertIn("dua kali", str(ctx.exception))

    def test_pertemuan_dan_field_ringkas_ditolak(self):
        data = self.katalog()
        data["mata_kuliah"][0]["pilihan"] = [{
            "kelas": "A", "hari": "Senin",
            "pertemuan": [{"hari": "Rabu", "mulai": "08:00",
                           "selesai": "10:00"}]}]
        with self.assertRaises(ValueError):
            baca_json(json.dumps(data))

    def test_csv_wajib_kosong_baris_lanjutan(self):
        teks = ("kode,nama,sks,kelas,hari,mulai,selesai,wajib\n"
                "IF301,Basis Data,3,A,Senin,08:00,10:00,tidak\n"
                "IF301,Basis Data,3,A,Rabu,08:00,10:00,\n")
        r = baca_csv(teks)
        self.assertFalse(r.mata_kuliah[0].wajib)
        self.assertEqual(len(r.mata_kuliah[0].pilihan[0].pertemuan), 2)

    def test_csv_judul_duplikat_ditolak(self):
        teks = ("kode,nama,sks,kelas,hari,mulai,selesai,kode\n"
                "IF301,Basis Data,3,A,Senin,08:00,10:00,IF301\n")
        with self.assertRaises(ValueError):
            baca_csv(teks)

    def test_bersih_teks_cf_dibuang(self):
        self.assertEqual(bersih_teks("A\u202eB\u2066C"), "ABC")
        self.assertEqual(bersih_teks("A\u2028B"), "A B")


class TestCliCari(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.berkas = os.path.join(self.tmp.name, "katalog.json")
        with open(self.berkas, "w", encoding="utf-8") as f:
            json.dump({"batas_sks": 24, "mata_kuliah": [
                {"kode": "IF301", "nama": "Basis Data", "sks": 3,
                 "wajib": True, "pilihan": [
                     {"kelas": "A", "pertemuan": [
                         {"hari": "Senin", "mulai": "08:00",
                          "selesai": "10:30"},
                         {"hari": "Jumat", "mulai": "11:00",
                          "selesai": "13:00"}]},
                     {"kelas": "B", "hari": "Selasa", "mulai": "08:00",
                      "selesai": "10:30"}]},
                {"kode": "IF302", "nama": "Kecerdasan Buatan", "sks": 2,
                 "wajib": False, "pilihan": [
                     {"kelas": "A", "hari": "Rabu", "mulai": "10:00",
                      "selesai": "11:40"}]}]}, f)

    def jalankan(self, *argv):
        keluar, galat = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(keluar), \
                contextlib.redirect_stderr(galat):
            kode = main(list(argv))
        return kode, keluar.getvalue(), galat.getvalue()

    def test_cari_exit_0_dan_grid(self):
        kode, keluar, _ = self.jalankan("cari", self.berkas)
        self.assertEqual(kode, 0)
        self.assertIn("Solusi 1", keluar)
        self.assertIn("IF301=A", keluar)
        self.assertIn("Jadwal mingguan", keluar)

    def test_cari_larang_menggeser_kelas(self):
        kode, keluar, _ = self.jalankan(
            "cari", self.berkas, "--larang", "Jumat 11:00-13:00")
        self.assertEqual(kode, 0)
        self.assertIn("Larangan waktu: Jumat 11:00-13:00", keluar)
        self.assertIn("IF301=B", keluar.split("Solusi 2")[0])

    def test_cari_json(self):
        kode, keluar, _ = self.jalankan("cari", self.berkas, "--json",
                                        "--maks", "2")
        self.assertEqual(kode, 0)
        data = json.loads(keluar)
        self.assertTrue(data["ada_solusi"])
        self.assertFalse(data["terpotong"])
        self.assertEqual(len(data["solusi"]), 2)
        self.assertEqual(data["solusi"][0]["total_sks"], 5)

    def test_cari_tidak_ada_solusi_exit_1(self):
        kode, keluar, _ = self.jalankan(
            "cari", self.berkas, "--larang",
            "Senin 08:00-10:30, Selasa 08:00-10:30")
        self.assertEqual(kode, 1)
        self.assertIn("Tidak ada solusi", keluar)
        kode, keluar, _ = self.jalankan(
            "cari", self.berkas, "--batas-sks", "2", "--json")
        self.assertEqual(kode, 1)
        data = json.loads(keluar)
        self.assertFalse(data["ada_solusi"])
        self.assertTrue(data["alasan_gagal"])

    def test_cari_tidak_valid_exit_2(self):
        for argv in (("cari", self.berkas, "--maks", "0"),
                     ("cari", self.berkas, "--maks", "51"),
                     ("cari", self.berkas, "--larang", "Jumat 11-13"),
                     ("cari", self.berkas, "--larang", "Jumat 11:00-13:00,"),
                     ("cari", os.path.join(self.tmp.name, "hilang.json"))):
            kode, _, galat = self.jalankan(*argv)
            self.assertEqual(kode, 2, argv)
            self.assertIn("Galat", galat)

    def test_pilih_kosong_exit_2(self):
        kode, _, galat = self.jalankan("cek", self.berkas, "--pilih", "")
        self.assertEqual(kode, 2)
        self.assertIn("Galat", galat)

    def test_katalog_raksasa_cli_exit_2(self):
        berkas = os.path.join(self.tmp.name, "raksasa.json")
        with open(berkas, "w", encoding="utf-8") as f:
            json.dump({"mata_kuliah": [
                {"kode": "MK%04d" % i, "nama": "X", "sks": 3,
                 "wajib": False,
                 "pilihan": [{"kelas": "A", "hari": "Senin",
                              "mulai": "08:00", "selesai": "09:00"}]}
                for i in range(MAKS_MATA_KULIAH + 1)]}, f)
        kode, _, galat = self.jalankan("cari", berkas)
        self.assertEqual(kode, 2)
        self.assertIn("melebihi batas", galat)


if __name__ == "__main__":
    unittest.main()
