import json
import unittest

from susunjadwal.parser import baca_csv, baca_json


def katalog_json(**timpa):
    data = {
        "nama": "Semester 5",
        "batas_sks": 24,
        "mata_kuliah": [
            {"kode": "IF301", "nama": "Basis Data", "sks": 3, "wajib": True,
             "pilihan": [
                 {"kelas": "A", "dosen": "Dr. Siti", "hari": "Senin",
                  "mulai": "08:00", "selesai": "10:30", "ruang": "R.301"},
                 {"kelas": "B", "dosen": "Dr. Budi",
                  "pertemuan": [
                      {"hari": "Selasa", "mulai": "13:00",
                       "selesai": "14:40", "ruang": "R.302"},
                      {"hari": "Kamis", "mulai": "13:00",
                       "selesai": "15:30", "ruang": "Lab 2"}]}]},
            {"kode": "IF302", "nama": "Kecerdasan Buatan", "sks": 2,
             "wajib": False,
             "pilihan": [
                 {"kelas": "A", "hari": "Rabu", "mulai": "10:00",
                  "selesai": "11:40"}]},
        ],
    }
    data.update(timpa)
    return json.dumps(data)


class TestBacaJson(unittest.TestCase):
    def test_ringkas_dan_multi_pertemuan(self):
        r = baca_json(katalog_json())
        self.assertEqual(r.batas_sks, 24)
        self.assertEqual(r.total_sks_wajib, 3)
        kelas_b = r.cari("if301").cari_pilihan("b")
        self.assertEqual(len(kelas_b.pertemuan), 2)
        self.assertEqual(kelas_b.pertemuan[1].ruang, "Lab 2")

    def test_root_daftar(self):
        data = json.loads(katalog_json())["mata_kuliah"]
        self.assertEqual(len(baca_json(json.dumps(data)).mata_kuliah), 2)

    def test_hari_singkatan_dan_jam_titik(self):
        teks = katalog_json().replace('"Senin"', '"sen"').replace(
            '"08:00"', '"8.00"')
        p = baca_json(teks).mata_kuliah[0].pilihan[0].pertemuan[0]
        self.assertEqual((p.hari, p.mulai), (0, 480))

    def test_sks_desimal_dan_bool_ditolak(self):
        for nilai in (2.9, True, "2.9", "tiga"):
            data = json.loads(katalog_json())
            data["mata_kuliah"][0]["sks"] = nilai
            with self.assertRaises(ValueError, msg=repr(nilai)):
                baca_json(json.dumps(data))

    def test_sks_float_bulat_diterima(self):
        data = json.loads(katalog_json())
        data["mata_kuliah"][0]["sks"] = 3.0
        self.assertEqual(baca_json(json.dumps(data)).mata_kuliah[0].sks, 3)

    def test_batas_sks_desimal_dan_bool_ditolak(self):
        for nilai in (24.9, True):
            with self.assertRaises(ValueError, msg=repr(nilai)):
                baca_json(katalog_json(batas_sks=nilai))
        self.assertEqual(baca_json(katalog_json(batas_sks=24.0)).batas_sks, 24)

    def test_sks_di_luar_rentang(self):
        data = json.loads(katalog_json())
        data["mata_kuliah"][0]["sks"] = 11
        with self.assertRaises(ValueError):
            baca_json(json.dumps(data))

    def test_kode_dan_kelas_duplikat(self):
        data = json.loads(katalog_json())
        data["mata_kuliah"][1]["kode"] = "if301"
        with self.assertRaises(ValueError):
            baca_json(json.dumps(data))
        data = json.loads(katalog_json())
        data["mata_kuliah"][0]["pilihan"][1]["kelas"] = "a"
        with self.assertRaises(ValueError):
            baca_json(json.dumps(data))

    def test_jam_terbalik_dan_katalog_kosong(self):
        data = json.loads(katalog_json())
        data["mata_kuliah"][0]["pilihan"][0]["selesai"] = "07:00"
        with self.assertRaises(ValueError):
            baca_json(json.dumps(data))
        with self.assertRaises(ValueError):
            baca_json('{"mata_kuliah": []}')
        with self.assertRaises(ValueError):
            baca_json("bukan json")

    def test_pertemuan_sendiri_bentrok_ditolak(self):
        data = json.loads(katalog_json())
        data["mata_kuliah"][0]["pilihan"][1]["pertemuan"][1] = {
            "hari": "Selasa", "mulai": "14:00", "selesai": "16:00"}
        with self.assertRaises(ValueError):
            baca_json(json.dumps(data))

    def test_wajib_teks(self):
        data = json.loads(katalog_json())
        data["mata_kuliah"][0]["wajib"] = "ya"
        data["mata_kuliah"][1]["wajib"] = "tidak"
        r = baca_json(json.dumps(data))
        self.assertTrue(r.mata_kuliah[0].wajib)
        self.assertFalse(r.mata_kuliah[1].wajib)
        data["mata_kuliah"][0]["wajib"] = "mungkin"
        with self.assertRaises(ValueError):
            baca_json(json.dumps(data))


CSV_KOMA = (
    "kode,nama,sks,kelas,hari,mulai,selesai,ruang,dosen,wajib\n"
    'IF301,Basis Data,3,A,Senin,08:00,10:30,R.301,"Dr. Siti, M.T.",ya\n'
    "IF301,Basis Data,3,B,Selasa,13:00,14:40,R.302,Dr. Budi,ya\n"
    "IF301,Basis Data,3,B,Kamis,13:00,15:30,Lab 2,Dr. Budi,ya\n"
    "IF302,Kecerdasan Buatan,2,A,Rabu,10:00,11:40,R.303,,tidak\n"
)

CSV_TITIK_KOMA = (
    "kode;nama;sks;kelas;hari;mulai;selesai;ruang;dosen;wajib\n"
    "IF301;Basis Data;3;A;Senin;08:00;10:30;R.301;Dr. Siti, M.T.;ya\n"
    "IF301;Basis Data;3;B;Selasa;13:00;14:40;R.302;Dr. Budi;ya\n"
    "IF301;Basis Data;3;B;Kamis;13:00;15:30;Lab 2;Dr. Budi;ya\n"
    "IF302;Kecerdasan Buatan;2;A;Rabu;10:00;11:40;R.303;;tidak\n"
)


class TestBacaCsv(unittest.TestCase):
    def test_baris_kode_kelas_digabung(self):
        r = baca_csv(CSV_KOMA)
        self.assertEqual(len(r.mata_kuliah), 2)
        kelas_b = r.cari("IF301").cari_pilihan("B")
        self.assertEqual(len(kelas_b.pertemuan), 2)
        # Kolom berkoma dalam tanda kutip tetap utuh.
        self.assertEqual(r.cari("IF301").cari_pilihan("A").dosen,
                         "Dr. Siti, M.T.")
        self.assertFalse(r.cari("IF302").wajib)

    def test_titik_koma_excel_indonesia(self):
        r = baca_csv(CSV_TITIK_KOMA)
        self.assertEqual(len(r.mata_kuliah), 2)
        self.assertEqual(r.cari("IF301").cari_pilihan("A").dosen,
                         "Dr. Siti, M.T.")
        self.assertEqual(len(r.cari("IF301").cari_pilihan("B").pertemuan), 2)

    def test_field_berlebih_galat_nomor_baris(self):
        teks = ("kode,nama,sks,kelas,hari,mulai,selesai\n"
                "IF301,Basis Data,3,A,Senin,08:00,10:30,LEBIH\n")
        with self.assertRaisesRegex(ValueError, "baris 2"):
            baca_csv(teks)
        teks = ("kode;nama;sks;kelas;hari;mulai;selesai\n"
                "IF301;Basis Data;3;A;Senin;08:00;10:30;LEBIH\n")
        with self.assertRaisesRegex(ValueError, "baris 2"):
            baca_csv(teks)

    def test_kolom_hilang_dan_kosong(self):
        with self.assertRaises(ValueError):
            baca_csv("kode,nama\nIF301,Basis Data\n")
        with self.assertRaises(ValueError):
            baca_csv("")

    def test_baris_tidak_konsisten(self):
        teks = CSV_KOMA.replace(
            "IF301,Basis Data,3,B,Kamis", "IF301,Basis Data Lanjut,3,B,Kamis")
        with self.assertRaises(ValueError):
            baca_csv(teks)
        teks = CSV_KOMA.replace("Lab 2,Dr. Budi", "Lab 2,Dr. Lain")
        with self.assertRaises(ValueError):
            baca_csv(teks)

    def test_sks_desimal_csv_ditolak(self):
        with self.assertRaises(ValueError):
            baca_csv(CSV_TITIK_KOMA.replace(";3;A;", ";2,9;A;"))

    def test_baris_kosong_dilewati(self):
        r = baca_csv(CSV_KOMA + "\n\n")
        self.assertEqual(len(r.mata_kuliah), 2)


if __name__ == "__main__":
    unittest.main()
