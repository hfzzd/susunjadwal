"""Pembaca berkas katalog mata kuliah: JSON dan CSV.

Format JSON::

    {
      "nama": "Semester 5",
      "batas_sks": 24,
      "mata_kuliah": [
        {"kode": "IF301", "nama": "Basis Data", "sks": 3, "wajib": true,
         "pilihan": [
           {"kelas": "A", "dosen": "Dr. ...", "hari": "Senin",
            "mulai": "08:00", "selesai": "10:30", "ruang": "R.301"},
           {"kelas": "B", "dosen": "Dr. ...",
            "pertemuan": [
              {"hari": "Selasa", "mulai": "13:00", "selesai": "14:40",
               "ruang": "R.302"},
              {"hari": "Kamis", "mulai": "13:00", "selesai": "15:30",
               "ruang": "Lab 2"}]}]}
      ]
    }

Pilihan boleh ditulis ringkas (hari/mulai/selesai/ruang langsung) atau
dengan daftar ``pertemuan`` bila kelasnya bertemu lebih dari sekali
seminggu.

Format CSV (satu baris = satu pertemuan; baris dengan kode+kelas yang sama
digabung jadi satu pilihan)::

    kode,nama,sks,kelas,hari,mulai,selesai,ruang,dosen,wajib
    IF301,Basis Data,3,A,Senin,08:00,10:30,R.301,Dr. ...,ya

Pemisah boleh koma atau titik-koma (bawaan Excel Indonesia; dideteksi
dari baris judul). Kolom ``ruang``, ``dosen``, dan ``wajib`` boleh
dikosongkan/dihilangkan.
Batas SKS pada CSV diisi lewat flag CLI ``--batas-sks``.

Semua kesalahan format dilaporkan sebagai ValueError berbahasa Indonesia
yang menyebut letak masalahnya, bukan traceback.
"""
import csv
import io
import json

from .model import (MAKS_MATA_KULIAH, MataKuliah, Pertemuan, Pilihan,
                    Rencana, indeks_hari, parse_jam)

_BENAR = {"ya", "y", "true", "1", "wajib"}
_SALAH = {"tidak", "t", "false", "0", "pilihan", "elektif"}


_KUNCI_KATALOG = {"nama", "batas_sks", "mata_kuliah"}
_KUNCI_MATA_KULIAH = {"kode", "nama", "sks", "wajib", "pilihan"}
_KUNCI_PILIHAN = {"kelas", "dosen", "hari", "mulai", "selesai", "ruang",
                  "pertemuan"}
_KUNCI_PERTEMUAN = {"hari", "mulai", "selesai", "ruang"}


def _tolak_kunci_asing(data, diizinkan, konteks):
    """Kunci tak dikenal ditolak, bukan diabaikan diam-diam.

    Salah ketik seperti "wajibb": false dulu terbaca wajib=true, sehingga
    mata kuliah pilihan salah dianggap wajib dan dipaksa masuk solver.
    """
    asing = sorted(set(data) - diizinkan)
    if asing:
        raise ValueError(
            "%s: kunci tidak dikenal %s (yang dikenal: %s)"
            % (konteks, ", ".join(repr(k) for k in asing),
               ", ".join(sorted(diizinkan))))


def _objek_tanpa_duplikat(pasangan):
    hasil = {}
    for kunci, nilai in pasangan:
        if kunci in hasil:
            raise ValueError("kunci JSON %r muncul dua kali" % kunci)
        hasil[kunci] = nilai
    return hasil


def _teks(nilai):
    return "" if nilai is None else str(nilai).strip()


def _wajib_dari(nilai, konteks):
    if isinstance(nilai, bool):
        return nilai
    if nilai is None or _teks(nilai) == "":
        return True
    kata = _teks(nilai).lower()
    if kata in _BENAR:
        return True
    if kata in _SALAH:
        return False
    raise ValueError("%s: nilai wajib %r tidak dikenal (pakai ya/tidak)"
                     % (konteks, nilai))


def _bilangan_bulat(nilai, konteks, nama):
    """Angka bulat persis: bool dan float non-bulat (2.9) ditolak, tidak
    dipotong diam-diam. Float bulat seperti 3.0 diterima sebagai 3; teks
    harus bilangan bulat murni (\"3\"), bukan \"3.0\"/\"2,9\"."""
    if isinstance(nilai, bool):
        raise ValueError("%s: %s %r bukan angka bulat" % (konteks, nama, nilai))
    if isinstance(nilai, float):
        if nilai.is_integer():
            return int(nilai)
        raise ValueError("%s: %s %r bukan angka bulat" % (konteks, nama, nilai))
    if isinstance(nilai, int):
        return nilai
    teks = _teks(nilai)
    try:
        return int(teks)
    except ValueError:
        raise ValueError("%s: %s %r bukan angka bulat" % (konteks, nama, nilai))


def _sks_dari(nilai, konteks):
    sks = _bilangan_bulat(nilai, konteks, "sks")
    if not 1 <= sks <= 10:
        raise ValueError("%s: sks harus antara 1 dan 10, dapat %r"
                         % (konteks, nilai))
    return sks


def _batas_dari(nilai, konteks="katalog"):
    batas = _bilangan_bulat(nilai, konteks, "batas_sks")
    if not 1 <= batas <= 60:
        raise ValueError("%s: batas_sks harus antara 1 dan 60, dapat %r"
                         % (konteks, nilai))
    return batas


def _pertemuan_dari(data, konteks, ketat=False):
    if not isinstance(data, dict):
        raise ValueError("%s: pertemuan harus berupa objek" % konteks)
    if ketat:
        _tolak_kunci_asing(data, _KUNCI_PERTEMUAN, konteks)
    hari = indeks_hari(data.get("hari"))
    if hari is None:
        raise ValueError("%s: hari %r tidak dikenal (Senin..Minggu)"
                         % (konteks, data.get("hari")))
    mulai = parse_jam(data.get("mulai"))
    selesai = parse_jam(data.get("selesai"))
    if mulai is None:
        raise ValueError("%s: jam mulai %r tidak valid (contoh 08:00)"
                         % (konteks, data.get("mulai")))
    if selesai is None:
        raise ValueError("%s: jam selesai %r tidak valid (contoh 10:30)"
                         % (konteks, data.get("selesai")))
    if selesai <= mulai:
        raise ValueError("%s: jam selesai harus setelah jam mulai (%s-%s)"
                         % (konteks, data.get("mulai"), data.get("selesai")))
    return Pertemuan(hari, mulai, selesai, _teks(data.get("ruang")))


def _pilihan_dari(data, konteks):
    if not isinstance(data, dict):
        raise ValueError("%s: pilihan kelas harus berupa objek" % konteks)
    kelas = _teks(data.get("kelas"))
    if not kelas:
        raise ValueError("%s: nama kelas kosong" % konteks)
    konteks = "%s kelas %s" % (konteks, kelas)
    _tolak_kunci_asing(data, _KUNCI_PILIHAN, konteks)
    mentah = data.get("pertemuan")
    if mentah is None:
        pertemuan = [_pertemuan_dari(data, konteks)]
    else:
        ringkas = [k for k in ("hari", "mulai", "selesai", "ruang")
                   if k in data]
        if ringkas:
            raise ValueError(
                "%s: jangan campur daftar pertemuan dengan field ringkas "
                "%s; pakai salah satu supaya tidak ada jadwal yang hilang "
                "diam-diam" % (konteks, ", ".join(ringkas)))
        if not isinstance(mentah, list) or not mentah:
            raise ValueError("%s: pertemuan harus daftar tidak kosong" % konteks)
        pertemuan = [_pertemuan_dari(p, "%s pertemuan ke-%d" % (konteks, i + 1),
                                     ketat=True)
                     for i, p in enumerate(mentah)]
    pertemuan.sort(key=lambda p: (p.hari, p.mulai))
    return Pilihan(kelas, _teks(data.get("dosen")), tuple(pertemuan))


def _validasi_rencana(rencana):
    if not rencana.mata_kuliah:
        raise ValueError("katalog kosong: tidak ada mata kuliah")
    if len(rencana.mata_kuliah) > MAKS_MATA_KULIAH:
        raise ValueError(
            "katalog berisi %d mata kuliah, melebihi batas %d — "
            "satu katalog untuk satu semester; pecah katalognya"
            % (len(rencana.mata_kuliah), MAKS_MATA_KULIAH))
    _batas_dari(rencana.batas_sks)
    kode_terlihat = {}
    for mk in rencana.mata_kuliah:
        kunci = mk.kode.lower()
        if kunci in kode_terlihat:
            raise ValueError("kode mata kuliah %s muncul dua kali" % mk.kode)
        kode_terlihat[kunci] = mk
        if not mk.pilihan:
            raise ValueError("%s %s: tidak ada pilihan kelas"
                             % (mk.kode, mk.nama))
        kelas_terlihat = set()
        for p in mk.pilihan:
            if p.kelas.lower() in kelas_terlihat:
                raise ValueError("%s: kelas %s muncul dua kali"
                                 % (mk.kode, p.kelas))
            kelas_terlihat.add(p.kelas.lower())
            if p.bentrok_internal():
                raise ValueError(
                    "%s kelas %s: pertemuannya sendiri saling bentrok"
                    % (mk.kode, p.kelas))
    return rencana


def baca_json(teks):
    try:
        data = json.loads(teks, object_pairs_hook=_objek_tanpa_duplikat)
    except RecursionError:
        raise ValueError("JSON bersarang terlalu dalam")
    except ValueError as exc:
        if isinstance(exc, json.JSONDecodeError):
            raise ValueError("JSON tidak valid: %s (baris %d)"
                             % (exc.msg, exc.lineno))
        raise
    if isinstance(data, list):
        data = {"mata_kuliah": data}
    if not isinstance(data, dict):
        raise ValueError("isi berkas harus objek JSON dengan kunci mata_kuliah")
    _tolak_kunci_asing(data, _KUNCI_KATALOG, "katalog")
    mentah = data.get("mata_kuliah")
    if not isinstance(mentah, list):
        raise ValueError("kunci mata_kuliah harus berupa daftar")
    batas = _batas_dari(data.get("batas_sks", 24))
    daftar = []
    for i, item in enumerate(mentah):
        konteks = "mata_kuliah ke-%d" % (i + 1)
        if not isinstance(item, dict):
            raise ValueError("%s: harus berupa objek" % konteks)
        _tolak_kunci_asing(item, _KUNCI_MATA_KULIAH, konteks)
        kode = _teks(item.get("kode"))
        nama = _teks(item.get("nama"))
        if not kode:
            raise ValueError("%s: kode kosong" % konteks)
        if not nama:
            raise ValueError("%s (%s): nama kosong" % (konteks, kode))
        konteks = "%s %s" % (kode, nama)
        pilihan_mentah = item.get("pilihan")
        if not isinstance(pilihan_mentah, list) or not pilihan_mentah:
            raise ValueError("%s: pilihan harus daftar tidak kosong" % konteks)
        daftar.append(MataKuliah(
            kode, nama, _sks_dari(item.get("sks"), konteks),
            _wajib_dari(item.get("wajib"), konteks),
            tuple(_pilihan_dari(p, konteks) for p in pilihan_mentah)))
    return _validasi_rencana(Rencana(tuple(daftar), batas, _teks(data.get("nama"))))


def _pemisah_csv(teks):
    """Deteksi pemisah dari baris judul: koma atau titik-koma.

    Excel berbahasa Indonesia menyimpan CSV dengan titik-koma karena koma
    dipakai sebagai pemisah desimal. Titik-koma dipilih hanya bila di baris
    judul jumlahnya melebihi koma, jadi CSV koma (termasuk kolom berkoma
    dalam tanda kutip di baris data) tidak berubah perilaku.
    """
    for baris in teks.splitlines():
        if baris.strip():
            return ";" if baris.count(";") > baris.count(",") else ","
    return ","


def baca_csv(teks, batas_sks=24):
    batas_sks = _batas_dari(batas_sks)
    teks = teks.lstrip("\ufeff")
    pembaca = csv.DictReader(io.StringIO(teks), delimiter=_pemisah_csv(teks))
    if pembaca.fieldnames is None:
        raise ValueError("CSV kosong: baris judul tidak ditemukan")
    judul = [(_teks(f).lower()) for f in pembaca.fieldnames]
    duplikat = sorted({k for k in judul if k and judul.count(k) > 1})
    if duplikat:
        raise ValueError("judul kolom CSV muncul dua kali: %s"
                         % ", ".join(duplikat))
    wajib_kolom = ["kode", "nama", "sks", "kelas", "hari", "mulai", "selesai"]
    hilang = [k for k in wajib_kolom if k not in judul]
    if hilang:
        raise ValueError("CSV kekurangan kolom: %s (judul: %s)"
                         % (", ".join(hilang), ", ".join(judul)))
    # kode -> {meta, kelas -> {dosen, pertemuan[]}}
    urutan = []
    katalog = {}
    for nomor, baris in enumerate(pembaca, start=2):
        berlebih = baris.get(None)
        if berlebih and any(_teks(v) for v in berlebih):
            raise ValueError(
                "baris %d: field berlebih %r melebihi jumlah kolom judul"
                % (nomor, berlebih))
        baris = {_teks(k).lower(): _teks(v) for k, v in baris.items() if k}
        if not any(baris.values()):
            continue
        konteks = "baris %d" % nomor
        kode, nama, kelas = baris.get("kode", ""), baris.get("nama", ""), baris.get("kelas", "")
        if not kode or not nama or not kelas:
            raise ValueError("%s: kode, nama, dan kelas tidak boleh kosong" % konteks)
        konteks = "%s (%s kelas %s)" % (konteks, kode, kelas)
        sks = _sks_dari(baris.get("sks"), konteks)
        entri_awal = katalog.get(kode.lower())
        if not _teks(baris.get("wajib")) and entri_awal is not None:
            # Kosong pada baris lanjutan berarti "sama dengan baris
            # sebelumnya", bukan wajib=true.
            wajib = entri_awal["wajib"]
        else:
            wajib = _wajib_dari(baris.get("wajib"), konteks)
        pertemuan = _pertemuan_dari(baris, konteks)
        entri = entri_awal
        if entri is None:
            entri = katalog[kode.lower()] = {
                "kode": kode, "nama": nama, "sks": sks, "wajib": wajib,
                "kelas": {}, "urutan_kelas": []}
            urutan.append(entri)
        else:
            if entri["nama"].lower() != nama.lower() or entri["sks"] != sks \
                    or entri["wajib"] != wajib:
                raise ValueError(
                    "%s: nama/sks/wajib tidak sama dengan baris %s sebelumnya"
                    % (konteks, kode))
        slot = entri["kelas"].get(kelas.lower())
        if slot is None:
            slot = entri["kelas"][kelas.lower()] = {
                "kelas": kelas, "dosen": baris.get("dosen", ""), "pertemuan": []}
            entri["urutan_kelas"].append(slot)
        elif baris.get("dosen") and slot["dosen"] \
                and baris["dosen"].lower() != slot["dosen"].lower():
            raise ValueError("%s: dosen tidak sama dengan baris kelas ini sebelumnya"
                             % konteks)
        elif baris.get("dosen"):
            slot["dosen"] = baris["dosen"]
        slot["pertemuan"].append(pertemuan)
    daftar = []
    for entri in urutan:
        pilihan = []
        for slot in entri["urutan_kelas"]:
            pertemuan = sorted(slot["pertemuan"], key=lambda p: (p.hari, p.mulai))
            pilihan.append(Pilihan(slot["kelas"], slot["dosen"], tuple(pertemuan)))
        daftar.append(MataKuliah(entri["kode"], entri["nama"], entri["sks"],
                                 entri["wajib"], tuple(pilihan)))
    return _validasi_rencana(Rencana(tuple(daftar), batas_sks))


def baca_berkas(path, batas_sks=None):
    """Baca berkas .json/.csv (format ditebak dari isi bila ekstensi lain)."""
    try:
        with open(path, "r", encoding="utf-8-sig") as f:
            teks = f.read()
    except OSError as exc:
        raise ValueError("tidak bisa membaca %s: %s" % (path, exc.strerror or exc))
    if not teks.strip():
        raise ValueError("berkas %s kosong" % path)
    nama = str(path).lower()
    if nama.endswith(".csv"):
        return baca_csv(teks, 24 if batas_sks is None else batas_sks)
    if nama.endswith(".json"):
        rencana = baca_json(teks)
    elif teks.lstrip()[:1] in "{[":
        rencana = baca_json(teks)
    else:
        return baca_csv(teks, 24 if batas_sks is None else batas_sks)
    if batas_sks is not None:
        rencana = Rencana(rencana.mata_kuliah, _batas_dari(batas_sks),
                          rencana.nama)
        _validasi_rencana(rencana)
    return rencana
