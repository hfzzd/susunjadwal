import contextlib
import csv
import io
import itertools
import json
import os
import random
import tempfile
import unittest

from susunjadwal.cli import main
from susunjadwal.ekspor import (aman_csv, aman_markdown, ekspor_csv,
                                ekspor_markdown)
from susunjadwal.model import MataKuliah, Pertemuan, Pilihan, Rencana
from susunjadwal.preferensi import (Preferensi, nilai_solusi,
                                    parse_hindari_hari, penalti_jeda)
from susunjadwal.solver import Larangan, cari_solusi, parse_larangan


def mk(kode, sks=3, wajib=True, kelas=(("A", 0, 480, 600),), nama=None,
       dosen=""):
    """kelas: tuple (nama, hari, mulai, selesai) atau (nama, ((hari, m, s), ...))."""
    pilihan = []
    for item in kelas:
        if isinstance(item[1], tuple):
            pertemuan = tuple(Pertemuan(h, m, s) for h, m, s in item[1])
        else:
            pertemuan = (Pertemuan(item[1], item[2], item[3]),)
        pilihan.append(Pilihan(item[0], dosen, pertemuan))
    return MataKuliah(kode, nama or ("MK " + kode), sks, wajib,
                      tuple(pilihan))


def terpilih(solusi):
    return [(m.kode, p.kelas) for m, p in solusi.terpilih]


class TestNilaiSolusi(unittest.TestCase):
    def skor(self, daftar_mk, preferensi):
        return nilai_solusi([(m, m.pilihan[0]) for m in daftar_mk],
                            preferensi)

    def test_tanpa_preferensi_skor_100(self):
        self.assertEqual(self.skor([mk("W1")], Preferensi()), (100, []))
        self.assertEqual(self.skor([mk("W1")], None), (100, []))

    def test_pagi_batas_tepat_0900(self):
        pref = Preferensi(hindari_pagi=True)
        self.assertEqual(self.skor([mk("W1", kelas=(("A", 0, 540, 600),))],
                                   pref)[0], 100)
        skor, rincian = self.skor([mk("W1", kelas=(("A", 0, 539, 600),))],
                                  pref)
        self.assertEqual(skor, 90)
        self.assertEqual(rincian[0]["jenis"], "pagi")
        self.assertEqual(rincian[0]["penalti"], 10)

    def test_jumat_siang_irisan_batas(self):
        pref = Preferensi(hindari_jumat_siang=True)
        # Jumat 10:00-11:00 dan 13:00-14:00 hanya bersentuhan, bukan irisan.
        for mulai, selesai in ((600, 660), (780, 840)):
            self.assertEqual(
                self.skor([mk("W1", kelas=(("A", 4, mulai, selesai),))],
                          pref)[0], 100)
        # Jumat 10:30-11:30 beririsan; Senin jam yang sama tidak kena.
        self.assertEqual(
            self.skor([mk("W1", kelas=(("A", 4, 630, 690),))], pref)[0], 85)
        self.assertEqual(
            self.skor([mk("W1", kelas=(("A", 0, 630, 690),))], pref)[0], 100)

    def test_hindari_hari_per_pertemuan(self):
        pref = Preferensi(hindari_hari=(5, 6))
        multi = mk("W1", kelas=(("A", ((0, 480, 600), (5, 480, 600))),))
        skor, rincian = self.skor([multi], pref)
        self.assertEqual(skor, 80)
        self.assertEqual([r["jenis"] for r in rincian], ["hari_dihindari"])

    def test_jeda_hari_sama_termasuk_multi_pertemuan(self):
        pref = Preferensi(jeda_maks=60)
        # Dua pertemuan kelas yang sama pada hari yang sama: jeda 2 jam.
        multi = mk("W1", kelas=(("A", ((0, 480, 540), (0, 660, 720))),))
        skor, rincian = self.skor([multi], pref)
        self.assertEqual(skor, 95)  # kelebihan 60 menit -> 5
        self.assertEqual(rincian[0]["jenis"], "jeda")
        # Kelas lain mengisi celahnya: jeda 30+30, tidak kena.
        pengisi = mk("W2", kelas=(("A", 0, 570, 630),))
        self.assertEqual(self.skor([multi, pengisi], pref)[0], 100)
        # Pertemuan kedua (Rabu) yang berjeda dengan kelas Rabu lain.
        teori_prak = mk("W1", kelas=(("A", ((0, 480, 600), (2, 480, 540))),))
        rabu = mk("W2", kelas=(("A", 2, 660, 720),))
        self.assertEqual(self.skor([teori_prak, rabu], pref)[0], 95)

    def test_jeda_antarhari_tidak_dihitung_dan_batas_tepat(self):
        pref = Preferensi(jeda_maks=60)
        senin = mk("W1", kelas=(("A", 0, 480, 540),))
        selasa = mk("W2", kelas=(("A", 1, 1200, 1260),))
        self.assertEqual(self.skor([senin, selasa], pref)[0], 100)
        # Jeda tepat 60 tidak kena; kelebihan 1 menit dibulatkan ke atas.
        pas = mk("W2", kelas=(("A", 0, 600, 660),))
        lebih = mk("W2", kelas=(("A", 0, 601, 660),))
        self.assertEqual(self.skor([senin, pas], pref)[0], 100)
        self.assertEqual(self.skor([senin, lebih], pref)[0], 95)
        self.assertEqual(penalti_jeda(60, 60), 0)
        self.assertEqual(penalti_jeda(61, 60), 5)
        self.assertEqual(penalti_jeda(121, 60), 10)

    def test_hari_kosong_hanya_senin_jumat(self):
        pref = Preferensi(hari_kosong_min=5)
        akhir_pekan = [mk("W1", kelas=(("A", 5, 480, 600),)),
                       mk("W2", kelas=(("A", 6, 480, 600),))]
        self.assertEqual(self.skor(akhir_pekan, pref)[0], 100)
        senin = mk("W3", kelas=(("A", 0, 480, 600),))
        skor, rincian = self.skor(akhir_pekan + [senin], pref)
        self.assertEqual(skor, 75)  # kosong 4 dari target 5
        self.assertEqual(rincian[0]["jenis"], "hari_kosong")
        self.assertEqual(self.skor([senin], Preferensi(
            hari_kosong_min=4))[0], 100)

    def test_skor_tidak_di_bawah_nol(self):
        pref = Preferensi(hindari_pagi=True, hindari_hari=(0, 1, 2, 3, 4),
                          hari_kosong_min=5)
        daftar = [mk("W%d" % i, kelas=(("A", i, 480, 600),))
                  for i in range(5)]
        skor, rincian = self.skor(daftar, pref)
        self.assertEqual(skor, 0)
        self.assertGreater(sum(r["penalti"] for r in rincian), 100)

    def test_validasi_preferensi_dan_parse_hari(self):
        for kwargs in ({"jeda_maks": -1}, {"jeda_maks": 721},
                       {"jeda_maks": True}, {"hari_kosong_min": 6},
                       {"hari_kosong_min": -1}, {"hindari_hari": (7,)},
                       {"hindari_hari": (True,)}):
            with self.assertRaises(ValueError, msg=repr(kwargs)):
                Preferensi(**kwargs)
        self.assertEqual(parse_hindari_hari("Sabtu, Minggu"), (5, 6))
        self.assertEqual(parse_hindari_hari("senin,senin"), (0,))
        self.assertEqual(parse_hindari_hari(""), ())
        self.assertEqual(parse_hindari_hari(None), ())
        for teks in ("Funday", "Senin,,Selasa", "Senin,"):
            with self.assertRaises(ValueError, msg=teks):
                parse_hindari_hari(teks)


class TestPreferensiLunakDiSolver(unittest.TestCase):
    def test_wajib_tetap_terambil_walau_kena_preferensi(self):
        r = Rencana((mk("W1", kelas=(("A", 0, 480, 600),)),
                     mk("E1", wajib=False, kelas=(("A", 0, 600, 720),))), 24)
        hasil = cari_solusi(r, preferensi=Preferensi(hindari_pagi=True))
        self.assertEqual(terpilih(hasil.solusi[0]),
                         [("W1", "A"), ("E1", "A")])
        self.assertEqual(hasil.solusi[0].skor, 90)

    def test_sks_pilihan_mengalahkan_skor(self):
        besar = mk("BIG", sks=6, wajib=False, kelas=(("A", 0, 480, 600),))
        kecil = mk("S1", sks=3, wajib=False, kelas=(("A", 0, 600, 720),))
        hasil = cari_solusi(Rencana((besar, kecil), 6),
                            preferensi=Preferensi(hindari_pagi=True))
        # BIG skornya 90 < 100, tapi SKS pilihan 6 > 3 menang duluan.
        self.assertEqual(terpilih(hasil.solusi[0]), [("BIG", "A")])
        self.assertEqual(hasil.solusi[0].skor, 90)

    def test_skor_menentukan_setelah_sks_dan_jumlah_seri(self):
        pagi = mk("E1", wajib=False, kelas=(("A", 0, 480, 600),))
        siang = mk("E2", wajib=False, kelas=(("A", 0, 600, 720),))
        hasil = cari_solusi(Rencana((pagi, siang), 3),
                            preferensi=Preferensi(hindari_pagi=True))
        self.assertEqual(terpilih(hasil.solusi[0]), [("E2", "A")])
        self.assertEqual([s.skor for s in hasil.solusi], [100, 90, 100])

    def test_larangan_dan_batas_sks_tetap_mutlak(self):
        w = mk("W1", kelas=(("A", 4, 660, 780), ("B", 1, 480, 600)))
        hasil = cari_solusi(
            Rencana((w,), 24), larangan=parse_larangan("Jumat 11:00-13:00"),
            preferensi=Preferensi(hindari_hari=(1,)))
        # Kelas B kena penalti hari, tapi kelas A menabrak larangan.
        self.assertEqual(terpilih(hasil.solusi[0]), [("W1", "B")])
        self.assertEqual(hasil.solusi[0].skor, 80)
        wajib = mk("W1", sks=20, kelas=(("A", 0, 480, 600),))
        pilihan = mk("E1", sks=6, wajib=False, kelas=(("A", 1, 600, 720),))
        hasil = cari_solusi(Rencana((wajib, pilihan), 24),
                            preferensi=Preferensi(hindari_pagi=True))
        self.assertEqual(terpilih(hasil.solusi[0]), [("W1", "A")])
        self.assertIn("lewat batas", hasil.solusi[0].tidak_diambil[0][1])

    def katalog_semua_cocok(self, hari_beda):
        daftar = []
        for i in range(12):
            kelas = tuple(("ABCD"[j], j if hari_beda else 0,
                           480 + i * 30, 505 + i * 30) for j in range(4))
            daftar.append(mk("MK%02d" % i, wajib=False, kelas=kelas))
        return Rencana(tuple(daftar), 60)

    def test_bound_jeda_hari_kosong_tidak_meledak(self):
        # Regresi audit pagi 23 Des: bound lama mengabaikan penalti
        # jeda/hari-kosong (optimistis 0) sehingga katalog 12x4 yang
        # semua cocok terpotong (~11-17 dtk) begitu preferensi itu
        # aktif. Bukti memakai batas node longgar, bukan timing.
        kasus = [
            (Preferensi(jeda_maks=0), {True: (60, 4, "AAAAAAAAABCD"),
                                       False: (45, 1, "AAAAAAAAAAAA")}),
            (Preferensi(hari_kosong_min=5),
             {True: (75, 1, "AAAAAAAAAAAA"),
              False: (75, 1, "AAAAAAAAAAAA")}),
            (Preferensi(hindari_pagi=True, jeda_maks=0, hari_kosong_min=2),
             {True: (35, 3, "AAAAAAAAAABC"),
              False: (25, 1, "AAAAAAAAAAAA")}),
        ]
        for pref, harapan in kasus:
            for hari_beda in (True, False):
                hasil = cari_solusi(self.katalog_semua_cocok(hari_beda),
                                    maks=5, preferensi=pref,
                                    batas_node=5000)
                self.assertFalse(hasil.terpotong, (pref, hari_beda))
                skor, hari, kelas = harapan[hari_beda]
                terbaik = hasil.solusi[0]
                self.assertEqual((terbaik.skor, terbaik.hari_terpakai,
                                  "".join(p.kelas
                                          for _, p in terbaik.terpilih)),
                                 (skor, hari, kelas), (pref, hari_beda))
        # Hari kosong 5 varian hari beda: empat solusi hari-tunggal
        # skor 75 harus semuanya ditemukan, bukan terpotong di A saja.
        hasil = cari_solusi(self.katalog_semua_cocok(True), maks=5,
                            preferensi=Preferensi(hari_kosong_min=5),
                            batas_node=5000)
        self.assertEqual(["".join(p.kelas for _, p in s.terpilih)
                          for s in hasil.solusi],
                         ["A" * 12, "B" * 12, "C" * 12, "D" * 12,
                          "A" * 11 + "B"])

    def test_top_cocok_brute_force_dengan_preferensi(self):
        rng = random.Random(20261223)
        for _ in range(150):
            daftar = []
            for i in range(rng.randint(1, 6)):
                kelas = []
                for j in range(rng.randint(1, 3)):
                    pertemuan = []
                    for _ in range(rng.randint(1, 2)):
                        mulai = rng.choice([420, 480, 540, 600, 660, 780])
                        pertemuan.append((rng.randint(0, 6), mulai,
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
            pref = Preferensi(
                hindari_pagi=rng.random() < 0.5,
                hindari_jumat_siang=rng.random() < 0.5,
                hindari_hari=tuple(sorted(rng.sample(
                    range(7), rng.randint(0, 2)))),
                jeda_maks=rng.choice([None, 0, 30, 60, 120]),
                hari_kosong_min=rng.randint(0, 5))
            maks = rng.choice([1, 3, 5])
            hasil = cari_solusi(r, maks=maks, larangan=larangan,
                                preferensi=pref)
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
                skor, _ = nilai_solusi(ter, pref)
                kelas_map = {m.kode: p.kelas for m, p in ter}
                kunci = (-sum(m.sks for m, _ in ter if not m.wajib),
                         -sum(1 for m, _ in ter if not m.wajib),
                         -skor,
                         len({per.hari for _, p in ter
                              for per in p.pertemuan}),
                         tuple(kelas_map.get(k, "~") for k in urutan))
                semua.append((kunci, tuple((m.kode, p.kelas)
                                            for m, p in ter)))
            semua.sort()
            self.assertEqual(dapat, semua[:maks])


class TestEkspor(unittest.TestCase):
    def solusi_jahat(self):
        jahat = MataKuliah(
            "IF301", "=2+5|cmd", 3, True,
            (Pilihan("A", "@SUM(A1)", (Pertemuan(0, 480, 600, "=Ruang"),)),))
        lain = mk("IF302", wajib=False, kelas=(("A", 0, 480, 600),),
                  nama="Biasa")
        hasil = cari_solusi(Rencana((jahat, lain), 24))
        return hasil.solusi[0]

    def test_aman_csv_formula_injection(self):
        for teks in ("=2+5|cmd", "+SUM(A1)", "-2+3", "@SUM(A1)", "|cmd",
                     "%cmd", " =x", "\t=x", "\u00a0=x", "\u2003=x",
                     "\ufeff=x"):
            self.assertTrue(aman_csv(teks).startswith("'"), repr(teks))
        self.assertEqual(aman_csv("Basis Data"), "Basis Data")
        self.assertEqual(aman_csv("a=b"), "a=b")

    def test_ekspor_csv_terquote_dan_aman(self):
        baris = list(csv.reader(io.StringIO(ekspor_csv(self.solusi_jahat()))))
        self.assertEqual(baris[0], ["kode", "nama", "sks", "wajib", "kelas",
                                    "dosen", "hari", "mulai", "selesai",
                                    "ruang"])
        self.assertEqual(baris[1][1], "'=2+5|cmd")
        self.assertEqual(baris[1][5], "'@SUM(A1)")
        self.assertEqual(baris[1][9], "'=Ruang")
        berkoma = mk("IF303", nama="Basis Data, Lanjut",
                     dosen="Dr. Siti, M.T.")
        hasil = cari_solusi(Rencana((berkoma,), 24))
        baris = list(csv.reader(io.StringIO(
            ekspor_csv(hasil.solusi[0]))))
        self.assertEqual(baris[1][1], "Basis Data, Lanjut")
        self.assertEqual(baris[1][5], "Dr. Siti, M.T.")

    def test_aman_markdown_pipa_tautan_html(self):
        self.assertEqual(aman_markdown("a|b"), "a\\|b")
        self.assertEqual(aman_markdown("a\nb"), "a b")
        self.assertEqual(aman_markdown("[teks](https://x)"),
                         "\\[teks\\](https://x)")
        self.assertEqual(aman_markdown("`kode`"), "\\`kode\\`")
        # Regresi audit pagi 23 Des: HTML tidak boleh lolos apa adanya.
        self.assertEqual(aman_markdown("<a href='https://x'>klik</a>"),
                         "&lt;a href='https://x'&gt;klik&lt;/a&gt;")
        self.assertEqual(aman_markdown("<script>alert(1)</script>"),
                         "&lt;script&gt;alert(1)&lt;/script&gt;")
        self.assertEqual(aman_markdown("a & b"), "a &amp; b")
        self.assertEqual(aman_markdown("&lt;b&gt;"), "&amp;lt;b&amp;gt;")

    def test_ekspor_markdown_tabel_dan_tidak_diambil(self):
        teks = ekspor_markdown(self.solusi_jahat(), batas_sks=24)
        self.assertIn("# Jadwal kuliah — 3 SKS dari batas 24, "
                      "skor preferensi 100/100", teks)
        self.assertIn("| Senin | 08:00-10:00 | IF301 | =2+5\\|cmd | 3 | "
                      "A | @SUM(A1) | =Ruang |", teks)
        self.assertIn("Tidak diambil:", teks)
        self.assertIn("- IF302 Biasa (3 SKS)", teks)
        jahat = mk("IF304", nama="<script>alert(1)</script>")
        hasil = cari_solusi(Rencana((jahat,), 24))
        teks = ekspor_markdown(hasil.solusi[0])
        self.assertNotIn("<script>", teks)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", teks)


class TestCliPreferensiEkspor(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.berkas = os.path.join(self.tmp.name, "katalog.json")
        with open(self.berkas, "w", encoding="utf-8") as f:
            json.dump({"batas_sks": 24, "mata_kuliah": [
                {"kode": "IF301", "nama": "Basis Data", "sks": 3,
                 "wajib": True, "pilihan": [
                     {"kelas": "A", "hari": "Senin", "mulai": "08:00",
                      "selesai": "10:00"},
                     {"kelas": "B", "hari": "Senin", "mulai": "10:00",
                      "selesai": "12:00"}]},
                {"kode": "IF302", "nama": "Sistem Operasi", "sks": 3,
                 "wajib": False, "pilihan": [
                     {"kelas": "A", "hari": "Selasa", "mulai": "10:00",
                      "selesai": "12:00"}]}]}, f)

    def jalankan(self, *argv):
        keluar, galat = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(keluar), \
                contextlib.redirect_stderr(galat):
            kode = main(list(argv))
        return kode, keluar.getvalue(), galat.getvalue()

    def test_flag_preferensi_dan_json(self):
        kode, keluar, _ = self.jalankan(
            "cari", self.berkas, "--hindari-pagi", "--jeda-maks", "60",
            "--hari-kosong", "2", "--json")
        self.assertEqual(kode, 0)
        data = json.loads(keluar)
        self.assertEqual(data["preferensi"]["jeda_maks_menit"], 60)
        self.assertEqual(data["preferensi"]["hari_kosong_min"], 2)
        self.assertTrue(data["preferensi"]["hindari_pagi"])
        # Kelas B menghindari pagi: skor 100, hari kosong Senin-Jumat 3.
        self.assertEqual(data["solusi"][0]["skor"], 100)
        self.assertEqual(data["solusi"][0]["terpilih"][0]["kelas"], "B")

    def test_ekspor_csv_md_dan_solusi_ke_n(self):
        kode, keluar, _ = self.jalankan("cari", self.berkas,
                                        "--ekspor", "csv")
        self.assertEqual(kode, 0)
        baris = list(csv.reader(io.StringIO(keluar)))
        self.assertEqual([b[0] for b in baris[1:]], ["IF301", "IF302"])
        kode, keluar, _ = self.jalankan("cari", self.berkas, "--ekspor",
                                        "md", "--solusi", "2")
        self.assertEqual(kode, 0)
        self.assertIn("| Senin | 10:00-12:00 | IF301 |", keluar)
        kode, _, galat = self.jalankan("cari", self.berkas, "--ekspor",
                                       "csv", "--solusi", "99")
        self.assertEqual(kode, 2)
        self.assertIn("--maks", galat)

    def test_solusi_tanpa_ekspor_galat(self):
        # Regresi audit pagi 23 Des: dulu diam-diam diabaikan, exit 0.
        for argv in (("cari", self.berkas, "--solusi", "1"),
                     ("cari", self.berkas, "--solusi", "2"),
                     ("cari", self.berkas, "--solusi", "2", "--json")):
            kode, _, galat = self.jalankan(*argv)
            self.assertEqual(kode, 2, argv)
            self.assertIn("--solusi hanya berlaku bersama --ekspor", galat)
        kode, _, galat = self.jalankan("cari", self.berkas, "--ekspor",
                                       "csv", "--solusi", "0")
        self.assertEqual(kode, 2)
        self.assertIn("--solusi harus minimal 1", galat)

    def test_flag_tidak_valid_exit_2(self):
        for argv in (("cari", self.berkas, "--jeda-maks", "-1"),
                     ("cari", self.berkas, "--jeda-maks", "721"),
                     ("cari", self.berkas, "--hari-kosong", "6"),
                     ("cari", self.berkas, "--hari-kosong", "-1"),
                     ("cari", self.berkas, "--hindari-hari", "Funday"),
                     ("cari", self.berkas, "--hindari-hari", "Senin,,Selasa"),
                     ("cari", self.berkas, "--ekspor", "csv", "--json")):
            kode, _, galat = self.jalankan(*argv)
            self.assertEqual(kode, 2, argv)
            self.assertIn("Galat", galat, argv)

    def test_galat_larang_jam_tidak_valid_dibedakan(self):
        # Regresi audit sore 22 Des (d).
        for teks in ("Senin 25:00-26:00", "Senin 08:60-09:00"):
            kode, _, galat = self.jalankan("cari", self.berkas,
                                           "--larang", teks)
            self.assertEqual(kode, 2, teks)
            self.assertIn("jam tidak valid", galat, teks)
        for teks in ("Senin 09:00-08:00", "Senin 08:00-08:00"):
            kode, _, galat = self.jalankan("cari", self.berkas,
                                           "--larang", teks)
            self.assertEqual(kode, 2, teks)
            self.assertIn("jam selesai harus setelah jam mulai", galat, teks)


if __name__ == "__main__":
    unittest.main()
