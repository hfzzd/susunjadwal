import contextlib
import io
import json
import os
import tempfile
import unittest

from susunjadwal.analisis import cek_pilihan, pasangan_mustahil, parse_pilihan
from susunjadwal.cli import main
from susunjadwal.parser import baca_json


def rencana_contoh(batas_sks=24):
    return baca_json(json.dumps({
        "batas_sks": batas_sks,
        "mata_kuliah": [
            {"kode": "IF301", "nama": "Basis Data", "sks": 3, "wajib": True,
             "pilihan": [
                 {"kelas": "A", "pertemuan": [
                     {"hari": "Senin", "mulai": "08:00", "selesai": "10:30"},
                     {"hari": "Rabu", "mulai": "13:00", "selesai": "15:30"}]},
                 {"kelas": "B", "hari": "Selasa", "mulai": "08:00",
                  "selesai": "10:30"}]},
            {"kode": "IF302", "nama": "Sistem Operasi", "sks": 3,
             "wajib": True,
             "pilihan": [
                 {"kelas": "A", "hari": "Senin", "mulai": "10:30",
                  "selesai": "13:00"},
                 {"kelas": "B", "hari": "Rabu", "mulai": "14:00",
                  "selesai": "16:30"}]},
            {"kode": "IF303", "nama": "Kecerdasan Buatan", "sks": 2,
             "wajib": False,
             "pilihan": [
                 {"kelas": "A", "hari": "Jumat", "mulai": "08:00",
                  "selesai": "09:40"}]},
        ]}))


class TestParsePilihan(unittest.TestCase):
    def test_urutan_katalog_dan_tidak_peka_huruf(self):
        r = rencana_contoh()
        terpilih = parse_pilihan(r, "if303=a, IF301=b")
        self.assertEqual([mk.kode for mk, _ in terpilih], ["IF301", "IF303"])

    def test_kode_kelas_tak_dikenal_dan_duplikat(self):
        r = rencana_contoh()
        for teks in ("IF999=A", "IF301=Z", "IF301=A,IF301=B", "IF301A", ""):
            with self.assertRaises(ValueError, msg=teks):
                parse_pilihan(r, teks)


class TestCekPilihan(unittest.TestCase):
    def test_lengkap_bersih_aman(self):
        # IF301=A selesai Senin 10:30, IF302=A mulai 10:30: tidak bentrok.
        r = rencana_contoh()
        hasil = cek_pilihan(r, parse_pilihan(r, "IF301=A,IF302=A"))
        self.assertTrue(hasil.aman)
        self.assertEqual(hasil.bentrok, [])
        self.assertEqual(hasil.wajib_belum, [])

    def test_multi_pertemuan_satu_bentrok(self):
        # IF301=A (Senin+Rabu) vs IF302=B (Rabu): tepat satu bentrok.
        r = rencana_contoh()
        hasil = cek_pilihan(r, parse_pilihan(r, "IF301=A,IF302=B"))
        self.assertFalse(hasil.aman)
        self.assertEqual(len(hasil.bentrok), 1)
        self.assertEqual(hasil.bentrok[0].pertemuan_a.nama_hari, "Rabu")

    def test_wajib_belum_dipilih_belum_aman(self):
        r = rencana_contoh()
        hasil = cek_pilihan(r, parse_pilihan(r, "IF303=A"))
        self.assertEqual(hasil.bentrok, [])
        self.assertFalse(hasil.lewat_batas)
        self.assertEqual([mk.kode for mk in hasil.wajib_belum],
                         ["IF301", "IF302"])
        self.assertFalse(hasil.aman)
        self.assertFalse(hasil.ke_dict()["aman"])

    def test_sks_lewat_batas(self):
        r = rencana_contoh(batas_sks=5)
        hasil = cek_pilihan(r, parse_pilihan(r, "IF301=B,IF302=A"))
        self.assertTrue(hasil.lewat_batas)
        self.assertFalse(hasil.aman)

    def test_pasangan_mustahil(self):
        r = rencana_contoh()
        # IF301/IF302 masih punya kombinasi bersih (A+A), jadi bukan mustahil.
        self.assertEqual(pasangan_mustahil(r), [])
        mustahil = baca_json(json.dumps({"mata_kuliah": [
            {"kode": "A1", "nama": "Satu", "sks": 2, "pilihan": [
                {"kelas": "A", "hari": "Senin", "mulai": "08:00",
                 "selesai": "10:00"}]},
            {"kode": "B1", "nama": "Dua", "sks": 2, "pilihan": [
                {"kelas": "A", "hari": "Senin", "mulai": "09:00",
                 "selesai": "11:00"},
                {"kelas": "B", "hari": "Senin", "mulai": "08:00",
                 "selesai": "09:30"}]},
        ]}))
        pasangan = pasangan_mustahil(mustahil)
        self.assertEqual([(a.kode, b.kode) for a, b in pasangan],
                         [("A1", "B1")])


class TestCli(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        r = rencana_contoh()
        data = {"batas_sks": r.batas_sks,
                "mata_kuliah": [mk.ke_dict() for mk in r.mata_kuliah]}
        self.berkas = os.path.join(self.tmp.name, "katalog.json")
        with open(self.berkas, "w", encoding="utf-8") as f:
            json.dump(data, f)

    def jalankan(self, *argv):
        keluar, galat = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(keluar), \
                contextlib.redirect_stderr(galat):
            kode = main(list(argv))
        return kode, keluar.getvalue(), galat.getvalue()

    def test_cek_katalog_exit_0(self):
        kode, keluar, _ = self.jalankan("cek", self.berkas)
        self.assertEqual(kode, 0)
        self.assertIn("Basis Data", keluar)

    def test_pilihan_lengkap_aman_exit_0(self):
        kode, keluar, _ = self.jalankan(
            "cek", self.berkas, "--pilih", "IF301=A,IF302=A")
        self.assertEqual(kode, 0)
        self.assertIn("AMAN", keluar)

    def test_pilihan_bentrok_exit_1(self):
        kode, keluar, _ = self.jalankan(
            "cek", self.berkas, "--pilih", "IF301=A,IF302=B")
        self.assertEqual(kode, 1)
        self.assertIn("BELUM AMAN", keluar)
        self.assertIn("bentrok", keluar)

    def test_pilihan_belum_lengkap_exit_1(self):
        kode, keluar, _ = self.jalankan(
            "cek", self.berkas, "--pilih", "IF303=A")
        self.assertEqual(kode, 1)
        self.assertIn("BELUM AMAN", keluar)
        self.assertIn("wajib belum lengkap", keluar)

    def test_json_belum_lengkap_tidak_aman(self):
        kode, keluar, _ = self.jalankan(
            "cek", self.berkas, "--pilih", "IF303=A", "--json")
        self.assertEqual(kode, 1)
        data = json.loads(keluar)
        self.assertFalse(data["aman"])
        self.assertEqual(
            [m["kode"] for m in data["wajib_belum_dipilih"]],
            ["IF301", "IF302"])

    def test_berkas_hilang_dan_pilihan_salah_exit_2(self):
        kode, _, galat = self.jalankan(
            "cek", os.path.join(self.tmp.name, "tidak-ada.json"))
        self.assertEqual(kode, 2)
        self.assertIn("Galat", galat)
        kode, _, _ = self.jalankan(
            "cek", self.berkas, "--pilih", "IF999=A")
        self.assertEqual(kode, 2)

    def test_csv_titik_koma_via_cli(self):
        berkas = os.path.join(self.tmp.name, "katalog.csv")
        with open(berkas, "w", encoding="utf-8") as f:
            f.write("kode;nama;sks;kelas;hari;mulai;selesai;wajib\n"
                    "IF301;Basis Data;3;A;Senin;08:00;10:30;ya\n")
        kode, keluar, _ = self.jalankan(
            "cek", berkas, "--pilih", "IF301=A")
        self.assertEqual(kode, 0)
        self.assertIn("AMAN", keluar)

    def test_teks_kontrol_tidak_tampil_mentah(self):
        berkas = os.path.join(self.tmp.name, "jahat.json")
        with open(berkas, "w", encoding="utf-8") as f:
            json.dump({"mata_kuliah": [
                {"kode": "IF301", "nama": "Jahat\x1b[31m\nHasil: AMAN",
                 "sks": 3, "pilihan": [
                     {"kelas": "A", "hari": "Senin", "mulai": "08:00",
                      "selesai": "10:00", "ruang": "R\x07.1"}]}]}, f)
        kode, keluar, _ = self.jalankan("cek", berkas)
        self.assertEqual(kode, 0)
        self.assertNotIn("\x1b", keluar)
        self.assertNotIn("\x07", keluar)
        # JSON tetap terstruktur: nama asli utuh setelah di-parse.
        kode, keluar, _ = self.jalankan("cek", berkas, "--json")
        self.assertEqual(kode, 0)
        nama = json.loads(keluar)["mata_kuliah"][0]["nama"]
        self.assertEqual(nama, "Jahat\x1b[31m\nHasil: AMAN")


if __name__ == "__main__":
    unittest.main()
