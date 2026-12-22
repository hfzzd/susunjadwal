"""Tampilan teks: katalog, hasil cek, dan grid jadwal mingguan.

Semua teks dari berkas katalog (nama mata kuliah/dosen/ruang/kode/kelas)
dilewatkan ``bersih_teks`` sebelum ditampilkan, supaya karakter kontrol
(ESC, baris baru, dst.) tidak mengacaukan atau memalsukan baris keluaran
terminal. Keluaran JSON tidak lewat sini dan tetap terstruktur apa adanya.
"""
from .model import HARI, bersih_teks, format_jam


def tampil_katalog(rencana, mustahil=()):
    baris = []
    judul = "Katalog mata kuliah"
    if rencana.nama:
        judul += " — %s" % bersih_teks(rencana.nama)
    baris.append(judul)
    baris.append("Batas SKS: %d | total SKS katalog: %d (wajib %d)"
                 % (rencana.batas_sks, rencana.total_sks_semua,
                    rencana.total_sks_wajib))
    if rencana.total_sks_wajib > rencana.batas_sks:
        baris.append("PERINGATAN: SKS wajib saja (%d) sudah melewati batas %d."
                     % (rencana.total_sks_wajib, rencana.batas_sks))
    baris.append("")
    for mk in rencana.mata_kuliah:
        baris.append("%s %s (%d SKS, %s)"
                     % (bersih_teks(mk.kode), bersih_teks(mk.nama), mk.sks,
                        "wajib" if mk.wajib else "pilihan"))
        for p in mk.pilihan:
            jadwal = "; ".join(per.label() for per in p.pertemuan)
            dosen = " — %s" % bersih_teks(p.dosen) if p.dosen else ""
            baris.append("  kelas %-4s %s%s"
                         % (bersih_teks(p.kelas), jadwal, dosen))
    if mustahil:
        baris.append("")
        baris.append("Pasangan yang tidak bisa diambil bersamaan "
                     "(semua kombinasi kelasnya bentrok):")
        for a, b in mustahil:
            baris.append("  %s %s  x  %s %s"
                         % (bersih_teks(a.kode), bersih_teks(a.nama),
                            bersih_teks(b.kode), bersih_teks(b.nama)))
    return "\n".join(baris)


def tampil_grid(terpilih):
    """Grid mingguan sederhana: per hari, pertemuan urut jam."""
    per_hari = {i: [] for i in range(7)}
    for mk, p in terpilih:
        for per in p.pertemuan:
            per_hari[per.hari].append((per.mulai, per.selesai, mk, p, per))
    baris = ["Jadwal mingguan:"]
    ada = False
    for hari in range(7):
        isi = sorted(per_hari[hari],
                     key=lambda x: (x[0], x[1], x[2].kode, x[3].kelas))
        if not isi:
            continue
        ada = True
        baris.append("  %s" % HARI[hari])
        for mulai, selesai, mk, p, per in isi:
            ruang = " (%s)" % bersih_teks(per.ruang) if per.ruang else ""
            baris.append("    %s-%s  %s %s kelas %s%s"
                         % (format_jam(mulai), format_jam(selesai),
                            bersih_teks(mk.kode), bersih_teks(mk.nama),
                            bersih_teks(p.kelas), ruang))
    if not ada:
        baris.append("  (kosong)")
    return "\n".join(baris)


def tampil_hasil_cek(hasil):
    baris = ["Pilihan diperiksa: %s"
             % ", ".join("%s=%s" % (bersih_teks(mk.kode),
                                    bersih_teks(p.kelas))
                         for mk, p in hasil.terpilih),
             "Total SKS: %d dari batas %d" % (hasil.total_sks, hasil.batas_sks)]
    if hasil.lewat_batas:
        baris.append("LEWAT BATAS: kelebihan %d SKS."
                     % (hasil.total_sks - hasil.batas_sks))
    if hasil.bentrok:
        baris.append("Bentrok ditemukan (%d):" % len(hasil.bentrok))
        for b in hasil.bentrok:
            baris.append("  - %s" % b.label())
    if hasil.wajib_belum:
        baris.append("Mata kuliah wajib belum dipilih: %s"
                     % ", ".join("%s %s" % (bersih_teks(mk.kode),
                                            bersih_teks(mk.nama))
                                 for mk in hasil.wajib_belum))
    if hasil.aman:
        baris.append("Hasil: AMAN, tidak ada bentrok, SKS cukup, dan "
                     "semua mata kuliah wajib terpilih.")
    else:
        alasan = []
        if hasil.bentrok:
            alasan.append("ada bentrok jadwal")
        if hasil.lewat_batas:
            alasan.append("total SKS melewati batas")
        if hasil.wajib_belum:
            alasan.append("mata kuliah wajib belum lengkap dipilih")
        baris.append("Hasil: BELUM AMAN (%s), perbaiki yang di atas."
                     % "; ".join(alasan))
    baris.append("")
    baris.append(tampil_grid(hasil.terpilih))
    return "\n".join(baris)


def tampil_hasil_cari(hasil):
    baris = []
    if hasil.larangan:
        baris.append("Larangan waktu: %s"
                     % ", ".join(l.label() for l in hasil.larangan))
    if not hasil.ada:
        baris.append("Tidak ada solusi bebas bentrok.")
        for alasan in hasil.alasan_gagal:
            baris.append("  - %s" % bersih_teks(alasan))
        return "\n".join(baris)
    baris.append("Ditemukan %d solusi bebas bentrok (peringkat terbaik "
                 "dulu: SKS pilihan terbanyak, lalu skor preferensi "
                 "tertinggi, lalu hari kuliah paling sedikit):"
                 % len(hasil.solusi))
    if hasil.terpotong:
        baris.append("Catatan: pencarian dihentikan sebelum tuntas "
                     "(katalog besar), jadi mungkin masih ada solusi "
                     "lain yang belum ditemukan.")
    for i, sol in enumerate(hasil.solusi, start=1):
        baris.append("")
        baris.append("Solusi %d — %d SKS dari batas %d, skor %d/100, "
                     "%d hari kuliah: %s"
                     % (i, sol.total_sks, hasil.batas_sks, sol.skor,
                        sol.hari_terpakai,
                        ", ".join("%s=%s" % (bersih_teks(mk.kode),
                                             bersih_teks(p.kelas))
                                  for mk, p in sol.terpilih)))
        for r in sol.rincian_penalti:
            baris.append("  penalti -%d: %s"
                         % (r["penalti"], bersih_teks(r["keterangan"])))
        for mk, alasan in sol.tidak_diambil:
            baris.append("  tidak diambil: %s %s (%d SKS) — %s"
                         % (bersih_teks(mk.kode), bersih_teks(mk.nama),
                            mk.sks, bersih_teks(alasan)))
        baris.append(tampil_grid(sol.terpilih))
    return "\n".join(baris)
