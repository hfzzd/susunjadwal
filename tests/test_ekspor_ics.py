import contextlib
import io
import json
import os
import re
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone

from susunjadwal.cli import main
from susunjadwal.ekspor import (aman_ics, ekspor_ics, lipat_baris_ics,
                                parse_tanggal_mulai)
from susunjadwal.model import MataKuliah, Pertemuan, Pilihan
from susunjadwal.solver import Solusi

CAP = datetime(2026, 2, 1, 0, 0, 0, tzinfo=timezone.utc)
MULAI = date(2026, 2, 9)  # Senin


def solusi(kode="IF301", nama="Basis Data", kelas="A", dosen="",
           pertemuan=((0, 480, 600, ""),), sks=3, wajib=True):
    """pertemuan: tuple (hari, mulai, selesai, ruang)."""
    mk = MataKuliah(kode, nama, sks, wajib, (Pilihan(
        kelas, dosen,
        tuple(Pertemuan(h, m, s, r) for h, m, s, r in pertemuan)),))
    return Solusi(terpilih=[(mk, mk.pilihan[0])])


def ics(sol=None, mulai=MULAI, **kw):
    kw.setdefault("dtstamp", CAP)
    return ekspor_ics(sol or solusi(), mulai, **kw)


def baris_logis(teks):
    """Buka lipatan ICS: baris lanjutan (awalan spasi) digabung lagi."""
    hasil = []
    for baris in teks.split("\r\n"):
        if baris.startswith(" ") and hasil:
            hasil[-1] += baris[1:]
        elif baris:
            hasil.append(baris)
    return hasil


def nilai(teks, nama):
    return [b.split(":", 1)[1] for b in baris_logis(teks)
            if b.startswith(nama + ":") or b.startswith(nama + ";")]


class TestStrukturIcs(unittest.TestCase):
    def test_struktur_dasar_crlf_dan_vtimezone(self):
        teks = ics()
        self.assertTrue(teks.endswith("\r\n"))
        self.assertNotIn("\n", teks.replace("\r\n", ""))
        baris = baris_logis(teks)
        self.assertEqual(baris[0], "BEGIN:VCALENDAR")
        self.assertEqual(baris[-1], "END:VCALENDAR")
        for wajib in ("VERSION:2.0", "BEGIN:VTIMEZONE",
                      "TZID:Asia/Jakarta", "TZOFFSETFROM:+0700",
                      "TZOFFSETTO:+0700", "TZNAME:WIB",
                      "X-WR-TIMEZONE:Asia/Jakarta", "BEGIN:VEVENT",
                      "END:VEVENT"):
            self.assertIn(wajib, baris)
        self.assertIn("DTSTART;TZID=Asia/Jakarta:20260209T080000", baris)
        self.assertIn("DTEND;TZID=Asia/Jakarta:20260209T100000", baris)
        self.assertIn("RRULE:FREQ=WEEKLY;COUNT=16;BYDAY=MO", baris)
        self.assertIn("SUMMARY:IF301 Basis Data (kelas A)", baris)

    def test_selesai_2400_digeser_hari_berikutnya(self):
        # Regresi audit sore 23 Des: Senin 22:00-24:00.
        teks = ics(solusi(pertemuan=((0, 1320, 1440, ""),)))
        baris = baris_logis(teks)
        self.assertIn("DTSTART;TZID=Asia/Jakarta:20260209T220000", baris)
        self.assertIn("DTEND;TZID=Asia/Jakarta:20260210T000000", baris)
        self.assertIn("RRULE:FREQ=WEEKLY;COUNT=16;BYDAY=MO", baris)

    def test_selesai_2400_hari_minggu(self):
        teks = ics(solusi(pertemuan=((6, 1320, 1440, ""),)))
        baris = baris_logis(teks)
        # Mulai Senin 2026-02-09 -> Minggu pertama 2026-02-15.
        self.assertIn("DTSTART;TZID=Asia/Jakarta:20260215T220000", baris)
        self.assertIn("DTEND;TZID=Asia/Jakarta:20260216T000000", baris)
        self.assertIn("RRULE:FREQ=WEEKLY;COUNT=16;BYDAY=SU", baris)

    def test_multi_pertemuan_satu_vevent_per_pertemuan(self):
        teks = ics(solusi(pertemuan=((0, 480, 600, "R1"),
                                     (2, 780, 900, "R2"))))
        self.assertEqual(teks.count("BEGIN:VEVENT"), 2)
        uid = nilai(teks, "UID")
        self.assertEqual(len(set(uid)), 2)
        self.assertEqual(nilai(teks, "LOCATION"), ["R1", "R2"])
        rrule = nilai(teks, "RRULE")
        self.assertIn("BYDAY=MO", rrule[0])
        self.assertIn("BYDAY=WE", rrule[1])

    def test_ruang_dosen_kosong_tetap_sah(self):
        teks = ics(solusi(dosen="", pertemuan=((0, 480, 600, ""),)))
        self.assertEqual(nilai(teks, "LOCATION"), [])
        self.assertEqual(nilai(teks, "DESCRIPTION"),
                         ["IF301 Basis Data\\, kelas A\\, 3 SKS\\, wajib"])

    def test_dosen_dan_ruang_ada(self):
        teks = ics(solusi(dosen="Dr. X", pertemuan=((0, 480, 600, "R.1"),)))
        self.assertEqual(nilai(teks, "LOCATION"), ["R.1"])
        self.assertIn("dosen Dr. X", nilai(teks, "DESCRIPTION")[0])


class TestEscapeDanLipat(unittest.TestCase):
    def test_aman_ics_escape(self):
        self.assertEqual(aman_ics("a,b;c\\d"), "a\\,b\\;c\\\\d")
        self.assertEqual(aman_ics("biasa saja"), "biasa saja")

    def test_escape_audit_sore_23_des(self):
        # Persis contoh audit sore 23 Des.
        teks = ics(solusi(
            nama="Basis Data, Lanjut; Praktikum\\Uji",
            dosen="Dr. X, M.T.; Y",
            pertemuan=((0, 1320, 1440, "R.1, Gedung;B"),)))
        baris = baris_logis(teks)
        self.assertIn("DTSTART;TZID=Asia/Jakarta:20260209T220000", baris)
        self.assertIn("DTEND;TZID=Asia/Jakarta:20260210T000000", baris)
        self.assertIn("SUMMARY:IF301 Basis Data\\, Lanjut\\; "
                      "Praktikum\\\\Uji (kelas A)", baris)
        self.assertIn("LOCATION:R.1\\, Gedung\\;B", baris)
        self.assertIn("dosen Dr. X\\, M.T.\\; Y",
                      nilai(teks, "DESCRIPTION")[0])

    def test_teks_jahat_tidak_menyuntikkan_baris_palsu(self):
        teks = ics(solusi(
            nama="Jahat\nBEGIN:VEVENT\r\nUID:palsu\u202eX",
            dosen="Dr\nEND:VEVENT",
            pertemuan=((0, 480, 600, "R\nBEGIN:VEVENT"),)))
        baris = baris_logis(teks)
        self.assertEqual(baris.count("BEGIN:VEVENT"), 1)
        self.assertEqual(baris.count("END:VEVENT"), 1)
        self.assertEqual(len(nilai(teks, "UID")), 1)
        self.assertNotIn("UID:palsu", baris)
        self.assertNotIn("\u202e", teks)

    def test_lipat_75_oktet_multibyte(self):
        nama = "Kuliah " + "é🎓" * 60
        teks = ics(solusi(nama=nama))
        for fisik in teks.split("\r\n"):
            self.assertLessEqual(len(fisik.encode("utf-8")), 75)
            fisik.encode("utf-8").decode("utf-8")  # tidak terpotong tengah
        ringkasan = nilai(teks, "SUMMARY")[0]
        self.assertEqual(ringkasan, "IF301 %s (kelas A)" % nama)
        # Baris lanjutan diawali tepat satu spasi.
        lanjutan = [b for b in teks.split("\r\n") if b.startswith(" ")]
        self.assertTrue(lanjutan)
        self.assertTrue(all(not b.startswith("  ") for b in lanjutan))

    def test_lipat_baris_ics_langsung(self):
        self.assertEqual(lipat_baris_ics("pendek"), ["pendek"])
        potongan = lipat_baris_ics("X" * 200)
        self.assertTrue(all(len(p.encode()) <= 75 for p in potongan))
        self.assertEqual(potongan[0] + "".join(p[1:] for p in potongan[1:]),
                         "X" * 200)


class TestTanggalDanPengulangan(unittest.TestCase):
    def test_kemunculan_pertama_pada_atau_setelah_mulai(self):
        # Mulai tepat hari kuliah.
        self.assertIn("20260209T080000",
                      nilai(ics(), "DTSTART")[1])
        # Mulai tengah minggu (Rabu): kelas Senin pertama Senin depan,
        # kelas Kamis/Jumat minggu yang sama.
        rabu = date(2026, 2, 11)
        self.assertIn("20260216T080000",
                      nilai(ics(mulai=rabu), "DTSTART")[1])
        kamis = solusi(pertemuan=((3, 480, 600, ""),))
        self.assertIn("20260212T080000",
                      nilai(ics(kamis, mulai=rabu), "DTSTART")[1])
        jumat = solusi(pertemuan=((4, 480, 600, ""),))
        self.assertIn("20260213T080000",
                      nilai(ics(jumat, mulai=rabu), "DTSTART")[1])

    def test_batas_tahun_dan_kabisat(self):
        # Rabu 2026-12-30 -> kelas Jumat pertama 2027-01-01.
        jumat = solusi(pertemuan=((4, 480, 600, ""),))
        self.assertIn("20270101T080000",
                      nilai(ics(jumat, mulai=date(2026, 12, 30)),
                            "DTSTART")[1])
        # Senin 2028-02-28 (tahun kabisat) -> kelas Selasa 2028-02-29.
        selasa = solusi(pertemuan=((1, 480, 600, ""),))
        self.assertIn("20280229T080000",
                      nilai(ics(selasa, mulai=date(2028, 2, 28)),
                            "DTSTART")[1])

    def test_count_minggu(self):
        for minggu in (1, 16, 52):
            self.assertIn("COUNT=%d" % minggu,
                          nilai(ics(minggu=minggu), "RRULE")[0])
        for salah in (0, 53, -1, True, "16", 16.0):
            with self.assertRaises(ValueError, msg=repr(salah)):
                ics(minggu=salah)

    def test_parse_tanggal_mulai(self):
        self.assertEqual(parse_tanggal_mulai("2026-02-09"), MULAI)
        for salah in ("09-02-2026", "2026/02/09", "2026-2-9",
                      "2026-02-30", "bukan tanggal", ""):
            with self.assertRaises(ValueError, msg=salah):
                parse_tanggal_mulai(salah)


class TestUidDanDtstamp(unittest.TestCase):
    def test_uid_deterministik_dan_dtstamp(self):
        a, b = ics(), ics()
        self.assertEqual(a, b)
        self.assertEqual(nilai(a, "DTSTAMP"), ["20260201T000000Z"])
        self.assertRegex(nilai(a, "UID")[0],
                         r"^susunjadwal-[0-9a-f]{24}@susunjadwal$")

    def test_uid_beda_antar_pertemuan_dan_kelas(self):
        dasar = nilai(ics(), "UID")[0]
        lain_jam = solusi(pertemuan=((0, 600, 720, ""),))
        self.assertNotEqual(dasar, nilai(ics(lain_jam), "UID")[0])
        self.assertNotEqual(dasar, nilai(ics(solusi(kelas="B")), "UID")[0])
        self.assertNotEqual(dasar,
                            nilai(ics(solusi(kode="IF302")), "UID")[0])

    # --- Regresi audit pagi 24 Des (a)-(d) ---

    def test_audit_pagi_a_uid_beda_antar_semester(self):
        feb = nilai(ics(mulai=date(2026, 2, 9)), "UID")[0]
        agu = nilai(ics(mulai=date(2026, 8, 10)), "UID")[0]
        self.assertNotEqual(feb, agu)
        # Ekspor ulang semester yang sama: UID tetap sama.
        self.assertEqual(feb, nilai(ics(mulai=date(2026, 2, 9)), "UID")[0])

    def test_audit_pagi_a_uid_sama_beda_kapitalisasi(self):
        dasar = nilai(ics(), "UID")[0]
        kecil = solusi(kode="if301", kelas="a")
        self.assertEqual(dasar, nilai(ics(kecil), "UID")[0])

    def test_audit_pagi_b_tahun_di_bawah_1000(self):
        # 0001-01-01 hari Senin; tahun harus terformat 8 digit penuh.
        teks = ics(mulai=date(1, 1, 1))
        baris = baris_logis(teks)
        self.assertIn("DTSTART;TZID=Asia/Jakarta:00010101T080000", baris)
        self.assertIn("DTEND;TZID=Asia/Jakarta:00010101T100000", baris)
        cap_kecil = datetime(1, 1, 1, tzinfo=timezone.utc)
        self.assertEqual(nilai(ics(dtstamp=cap_kecil), "DTSTAMP"),
                         ["00010101T000000Z"])

    def test_audit_pagi_c_batas_9999_value_error(self):
        # 9999-12-31 hari Jumat. Kemunculan pertama Minggu melewati batas.
        minggu_malam = solusi(pertemuan=((6, 1320, 1440, ""),))
        with self.assertRaises(ValueError):
            ics(minggu_malam, mulai=date(9999, 12, 31))
        # Akhir pengulangan melewati batas.
        jumat = solusi(pertemuan=((4, 480, 600, ""),))
        with self.assertRaises(ValueError):
            ics(jumat, mulai=date(9999, 12, 31), minggu=2)
        # DTEND 24:00 bergeser melewati batas walau minggu=1.
        jumat_malam = solusi(pertemuan=((4, 1320, 1440, ""),))
        with self.assertRaises(ValueError):
            ics(jumat_malam, mulai=date(9999, 12, 31), minggu=1)
        # Yang masih sah: Jumat pagi minggu=1 tepat di batas.
        teks = ics(jumat, mulai=date(9999, 12, 31), minggu=1)
        self.assertIn("99991231T080000", nilai(teks, "DTSTART")[1])

    def test_audit_pagi_d_dtstamp_dikonversi_ke_utc(self):
        wib = timezone(timedelta(hours=7))
        cap = datetime(2026, 2, 9, 12, 0, 0, tzinfo=wib)
        self.assertEqual(nilai(ics(dtstamp=cap), "DTSTAMP"),
                         ["20260209T050000Z"])
        # Naive tetap dianggap UTC sesuai dokumentasi.
        naive = datetime(2026, 2, 9, 12, 0, 0)
        self.assertEqual(nilai(ics(dtstamp=naive), "DTSTAMP"),
                         ["20260209T120000Z"])


class TestCliIcs(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.berkas = self.tulis("katalog.json", {"mata_kuliah": [
            {"kode": "IF301", "nama": "Basis Data", "sks": 3,
             "wajib": True, "pilihan": [
                 {"kelas": "A", "dosen": "Dr. X", "hari": "Senin",
                  "mulai": "22:00", "selesai": "24:00", "ruang": "R.1"},
                 {"kelas": "B", "dosen": "", "hari": "Selasa",
                  "mulai": "08:00", "selesai": "10:00", "ruang": ""}]}]})
        # Dua mata kuliah wajib yang satu-satunya kelasnya bentrok.
        self.tanpa_solusi = self.tulis("bentrok.json", {"mata_kuliah": [
            {"kode": kode, "nama": kode, "sks": 3, "wajib": True,
             "pilihan": [{"kelas": "A", "dosen": "", "hari": "Senin",
                          "mulai": "08:00", "selesai": "10:00",
                          "ruang": ""}]}
            for kode in ("IF301", "IF302")]})

    def tulis(self, nama, data):
        path = os.path.join(self.tmp.name, nama)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)
        return path

    def jalankan(self, *argv):
        keluar, galat = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(keluar), \
                contextlib.redirect_stderr(galat):
            kode = main(list(argv))
        return kode, keluar.getvalue(), galat.getvalue()

    def test_ekspor_ics_exit_0(self):
        kode, keluar, _ = self.jalankan(
            "cari", self.berkas, "--ekspor", "ics",
            "--mulai", "2026-02-09")
        self.assertEqual(kode, 0)
        self.assertIn("BEGIN:VCALENDAR", keluar)
        self.assertIn("DTSTART;TZID=Asia/Jakarta:20260209T220000", keluar)
        self.assertIn("DTEND;TZID=Asia/Jakarta:20260210T000000", keluar)
        self.assertIn("COUNT=16", keluar)
        self.assertRegex(keluar, r"DTSTAMP:\d{8}T\d{6}Z")

    def test_ekspor_ics_minggu_dan_solusi(self):
        kode, keluar, _ = self.jalankan(
            "cari", self.berkas, "--ekspor", "ics", "--mulai",
            "2026-02-09", "--minggu", "1", "--solusi", "2")
        self.assertEqual(kode, 0)
        self.assertIn("COUNT=1", keluar)
        self.assertIn("kelas B", keluar)

    def test_ekspor_ics_tanpa_solusi_exit_1(self):
        kode, keluar, _ = self.jalankan(
            "cari", self.tanpa_solusi, "--ekspor", "ics",
            "--mulai", "2026-02-09")
        self.assertEqual(kode, 1)
        self.assertNotIn("BEGIN:VCALENDAR", keluar)

    def test_flag_ics_salah_exit_2(self):
        kasus = [
            ("cari", self.berkas, "--ekspor", "ics"),
            ("cari", self.berkas, "--mulai", "2026-02-09"),
            ("cari", self.berkas, "--minggu", "16"),
            ("cari", self.berkas, "--ekspor", "csv",
             "--mulai", "2026-02-09"),
            ("cari", self.berkas, "--ekspor", "md", "--minggu", "16"),
            ("cari", self.berkas, "--ekspor", "ics",
             "--mulai", "2026-02-30"),
            ("cari", self.berkas, "--ekspor", "ics",
             "--mulai", "09-02-2026"),
            ("cari", self.berkas, "--ekspor", "ics",
             "--mulai", "2026-02-09", "--minggu", "0"),
            ("cari", self.berkas, "--ekspor", "ics",
             "--mulai", "2026-02-09", "--minggu", "53"),
            ("cari", self.berkas, "--solusi", "1"),
            ("cari", self.berkas, "--ekspor", "ics",
             "--mulai", "2026-02-09", "--solusi", "0"),
            ("cari", self.berkas, "--ekspor", "ics",
             "--mulai", "2026-02-09", "--solusi", "99"),
            ("cari", self.berkas, "--ekspor", "ics",
             "--mulai", "2026-02-09", "--json"),
        ]
        for argv in kasus:
            kode, _, galat = self.jalankan(*argv)
            self.assertEqual(kode, 2, argv)
            self.assertIn("Galat", galat, argv)

    def test_flag_ics_salah_pada_katalog_tanpa_solusi_exit_2(self):
        # Validasi flag di muka: galat, bukan exit 1 "tidak ada solusi".
        for argv in (
                ("cari", self.tanpa_solusi, "--ekspor", "ics",
                 "--mulai", "2026-02-30"),
                ("cari", self.tanpa_solusi, "--ekspor", "ics",
                 "--mulai", "2026-02-09", "--minggu", "99"),
                ("cari", self.tanpa_solusi, "--ekspor", "ics")):
            kode, _, galat = self.jalankan(*argv)
            self.assertEqual(kode, 2, argv)
            self.assertIn("Galat", galat, argv)

    def test_audit_pagi_c_cli_9999_exit_2_tanpa_traceback(self):
        berkas = self.tulis("minggu.json", {"mata_kuliah": [
            {"kode": "IF301", "nama": "Basis Data", "sks": 3,
             "wajib": True, "pilihan": [
                 {"kelas": "A", "dosen": "", "hari": "Minggu",
                  "mulai": "22:00", "selesai": "24:00", "ruang": ""}]}]})
        kode, keluar, galat = self.jalankan(
            "cari", berkas, "--ekspor", "ics", "--mulai", "9999-12-31")
        self.assertEqual(kode, 2)
        self.assertIn("Galat", galat)
        self.assertNotIn("Traceback", galat)
        self.assertNotIn("BEGIN:VCALENDAR", keluar)


if __name__ == "__main__":
    unittest.main()
