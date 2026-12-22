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
from .parser import baca_berkas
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
    return p


def main(argv=None):
    args = _parser().parse_args(argv)
    if args.perintah not in ("cek", "cari"):
        _parser().print_help()
        return 2
    try:
        rencana = baca_berkas(args.berkas, batas_sks=args.batas_sks)
        if args.perintah == "cari":
            hasil = cari_solusi(rencana, maks=args.maks,
                                larangan=parse_larangan(args.larang))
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
