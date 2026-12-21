import unittest

from susunjadwal.model import (Pertemuan, bersih_teks, format_jam,
                               indeks_hari, parse_jam)


class TestHariJam(unittest.TestCase):
    def test_hari_penuh_dan_singkatan(self):
        self.assertEqual(indeks_hari("Senin"), 0)
        self.assertEqual(indeks_hari("sen"), 0)
        self.assertEqual(indeks_hari("SEL"), 1)
        self.assertEqual(indeks_hari("jum'at"), 4)
        self.assertEqual(indeks_hari("Ahad"), 6)
        self.assertIsNone(indeks_hari("Monday"))
        self.assertIsNone(indeks_hari(3))

    def test_parse_jam(self):
        self.assertEqual(parse_jam("08:00"), 480)
        self.assertEqual(parse_jam("8.00"), 480)
        self.assertEqual(parse_jam("08.30"), 510)
        self.assertEqual(parse_jam(8), 480)
        self.assertEqual(parse_jam("24:00"), 1440)
        self.assertIsNone(parse_jam("25:00"))
        self.assertIsNone(parse_jam("08:60"))
        self.assertIsNone(parse_jam("delapan"))
        self.assertIsNone(parse_jam(True))
        self.assertEqual(format_jam(510), "08:30")


class TestPertemuan(unittest.TestCase):
    def test_bentrok_dan_tidak(self):
        a = Pertemuan(0, 480, 600)
        self.assertTrue(a.tumpang_tindih(Pertemuan(0, 540, 660)))
        # Selesai tepat saat yang lain mulai: tidak bentrok.
        self.assertFalse(a.tumpang_tindih(Pertemuan(0, 600, 720)))
        self.assertFalse(a.tumpang_tindih(Pertemuan(0, 360, 480)))
        # Jam sama, hari beda: tidak bentrok.
        self.assertFalse(a.tumpang_tindih(Pertemuan(1, 480, 600)))

    def test_label_ruang_dibersihkan(self):
        p = Pertemuan(0, 480, 600, "R.301\x1b[31m\nPalsu")
        label = p.label()
        self.assertNotIn("\x1b", label)
        self.assertNotIn("\n", label)


class TestBersihTeks(unittest.TestCase):
    def test_karakter_kontrol_dibuang(self):
        hasil = bersih_teks("Jahat\x1b[31m\nHasil: AMAN\t\x07")
        self.assertNotIn("\x1b", hasil)
        self.assertNotIn("\n", hasil)
        self.assertNotIn("\t", hasil)
        self.assertNotIn("\x07", hasil)

    def test_nama_sah_tidak_berubah(self):
        for nama in ("Basis Data", "Jum'at Berkah", "Dr. Siti Aminah, M.T.",
                     "Kalkulus Lanjut", "Ruang R.301"):
            self.assertEqual(bersih_teks(nama), nama)


if __name__ == "__main__":
    unittest.main()
