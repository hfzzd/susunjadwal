"""Antarmuka baris perintah SusunJadwal.

Kode keluar: 0 aman/sukses (untuk ``cari``: ada solusi), 1 belum aman
(bentrok, SKS lewat batas, mata kuliah wajib belum lengkap dipilih,
atau ``cari`` tidak menemukan solusi), 2 berkas/pilihan tidak valid.
"""
import argparse
import json
import sys

from . import __version__
from .analisis import cek_pilihan, pasangan_mustahil, parse_pilihan
from .model import bersih_teks
from .ekspor import (MAKS_MINGGU, ekspor_csv, ekspor_ics,
                     ekspor_markdown, parse_tanggal_mulai)
from .parser import baca_berkas
from .preferensi import Preferensi, parse_hindari_hari
from .solver import cari_solusi, parse_larangan
from .tampil import tampil_hasil_cari, tampil_hasil_cek, tampil_katalog


def _parser():
    p = argparse.ArgumentParser(
        prog="susunjadwal",
        description="Penyusun jadwal kuliah bebas bentrok untuk mahasiswa "
                    "Indonesia (offline, tanpa internet).")
    p.add_argument("--version", action="version",
                   version="SusunJadwal %s" % __version__)
    sub = p.add_subparsers(dest="perintah")

    cek = sub.add_parser(
        "cek", help="tampilkan katalog, atau periksa pilihan kelas tertentu")
    cek.add_argument("berkas", help="berkas katalog .json atau .csv")
    cek.add_argument("--pilih", metavar="KODE=KELAS,...",
                     help="pilihan yang diperiksa, mis. IF301=A,IF302=B")
    cek.add_argument("--batas-sks", type=int, default=None,
                     help="timpa batas SKS dari berkas")
    cek.add_argument("--json", action="store_true", help="keluaran JSON")

    cari = sub.add_parser(
        "cari", help="cari kombinasi kelas bebas bentrok secara otomatis")
    cari.add_argument("berkas", help="berkas katalog .json atau .csv")
    cari.add_argument("--maks", type=int, default=5,
                      help="jumlah solusi terbanyak yang ditampilkan "
                           "(1-50, bawaan 5)")
    cari.add_argument("--larang", metavar='"Hari JJ:MM-JJ:MM,..."',
                      help='waktu yang tidak boleh dipakai kuliah, mis. '
                           '"Jumat 11:00-13:00"')
    cari.add_argument("--batas-sks", type=int, default=None,
                      help="timpa batas SKS dari berkas")
    cari.add_argument("--json", action="store_true", help="keluaran JSON")
    cari.add_argument("--hindari-pagi", action="store_true",
                      help="preferensi lunak: hindari kelas mulai "
                           "sebelum 09:00 (penalti skor 10/pertemuan)")
    cari.add_argument("--hindari-jumat-siang", action="store_true",
                      help="preferensi lunak: hindari Jumat 11:00-13:00 "
                           "(penalti 15/pertemuan)")
    cari.add_argument("--hindari-hari", metavar='"Hari,..."',
                      help='preferensi lunak: hindari hari tertentu, '
                           'mis. "Sabtu,Minggu" (penalti 20/pertemuan)')
    cari.add_argument("--jeda-maks", type=int, default=None, metavar="MENIT",
                      help="preferensi lunak: jeda antarkelas sehari "
                           "sebaiknya tidak lebih dari MENIT "
                           "(penalti 5/jam kelebihan)")
    cari.add_argument("--hari-kosong", type=int, default=0, metavar="N",
                      help="preferensi lunak: target minimal N hari "
                           "kosong Senin-Jumat (penalti 25/hari kurang)")
    cari.add_argument("--ekspor", choices=("csv", "md", "ics"),
                      default=None,
                      help="ekspor satu solusi ke CSV/Markdown/ICS "
                           "kalender (ke stdout, arahkan ke berkas "
                           "bila perlu)")
    cari.add_argument("--solusi", type=int, default=None, metavar="N",
                      help="solusi peringkat ke-N yang diekspor "
                           "(hanya bersama --ekspor, bawaan 1)")
    cari.add_argument("--mulai", metavar="YYYY-MM-DD", default=None,
                      help="tanggal mulai semester untuk --ekspor ics "
                           "(wajib untuk ics), mis. 2026-02-09")
    cari.add_argument("--minggu", type=int, default=None, metavar="N",
                      help="jumlah minggu perkuliahan untuk "
                           "--ekspor ics (1-52, bawaan 16)")
    return p


def main(argv=None):
    args = _parser().parse_args(argv)
    if args.perintah not in ("cek", "cari"):
        _parser().print_help()
        return 2
    try:
        rencana = baca_berkas(args.berkas, batas_sks=args.batas_sks)
        if args.perintah == "cari":
            if args.ekspor and args.json:
                raise ValueError("--ekspor tidak bisa digabung --json; "
                                 "pilih salah satu")
            if args.solusi is not None and not args.ekspor:
                raise ValueError("--solusi hanya berlaku bersama "
                                 "--ekspor csv|md|ics")
            if args.ekspor == "ics" and not args.mulai:
                raise ValueError("--ekspor ics butuh --mulai "
                                 "YYYY-MM-DD (tanggal mulai semester)")
            if args.mulai is not None and args.ekspor != "ics":
                raise ValueError("--mulai hanya berlaku bersama "
                                 "--ekspor ics")
            if args.minggu is not None and args.ekspor != "ics":
                raise ValueError("--minggu hanya berlaku bersama "
                                 "--ekspor ics")
            # Validasi flag ICS di muka: tanggal/jumlah minggu yang
            # salah adalah galat (exit 2) bahkan bila tidak ada solusi.
            tanggal_mulai = None
            if args.ekspor == "ics":
                tanggal_mulai = parse_tanggal_mulai(args.mulai)
                if args.minggu is not None and not (
                        1 <= args.minggu <= MAKS_MINGGU):
                    raise ValueError(
                        "--minggu harus bilangan bulat 1-%d, dapat %d"
                        % (MAKS_MINGGU, args.minggu))
            if args.solusi is not None and args.solusi < 1:
                raise ValueError("--solusi harus minimal 1, dapat %d"
                                 % args.solusi)
            preferensi = Preferensi(
                hindari_pagi=args.hindari_pagi,
                hindari_jumat_siang=args.hindari_jumat_siang,
                hindari_hari=parse_hindari_hari(args.hindari_hari),
                jeda_maks=args.jeda_maks,
                hari_kosong_min=args.hari_kosong)
            hasil = cari_solusi(rencana, maks=args.maks,
                                larangan=parse_larangan(args.larang),
                                preferensi=preferensi)
            if args.ekspor:
                if not hasil.ada:
                    print(tampil_hasil_cari(hasil))
                    return 1
                nomor = args.solusi if args.solusi is not None else 1
                if nomor > len(hasil.solusi):
                    raise ValueError(
                        "--solusi %d melebihi jumlah solusi yang "
                        "ditemukan (%d); naikkan --maks"
                        % (nomor, len(hasil.solusi)))
                sol = hasil.solusi[nomor - 1]
                if args.ekspor == "csv":
                    teks = ekspor_csv(sol)
                elif args.ekspor == "ics":
                    teks = ekspor_ics(
                        sol, tanggal_mulai,
                        minggu=(args.minggu if args.minggu is not None
                                else 16))
                else:
                    teks = ekspor_markdown(sol, hasil.batas_sks)
                sys.stdout.write(teks)
                return 0
            if args.json:
                print(json.dumps(hasil.ke_dict(), ensure_ascii=False,
                                 indent=2))
            else:
                print(tampil_hasil_cari(hasil))
            return 0 if hasil.ada else 1
        if args.pilih is not None:
            hasil = cek_pilihan(rencana, parse_pilihan(rencana, args.pilih))
            if args.json:
                print(json.dumps(hasil.ke_dict(), ensure_ascii=False, indent=2))
            else:
                print(tampil_hasil_cek(hasil))
            return 0 if hasil.aman else 1
        mustahil = pasangan_mustahil(rencana)
        if args.json:
            print(json.dumps({
                "nama": rencana.nama, "batas_sks": rencana.batas_sks,
                "total_sks_katalog": rencana.total_sks_semua,
                "total_sks_wajib": rencana.total_sks_wajib,
                "mata_kuliah": [mk.ke_dict() for mk in rencana.mata_kuliah],
                "pasangan_mustahil": [
                    {"a": a.kode, "b": b.kode} for a, b in mustahil],
            }, ensure_ascii=False, indent=2))
        else:
            print(tampil_katalog(rencana, mustahil))
        return 0
    except ValueError as exc:
        print("Galat: %s" % bersih_teks(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
