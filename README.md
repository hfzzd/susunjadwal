# SusunJadwal

**Versi 0.2.0** — penyusun jadwal kuliah bebas bentrok untuk mahasiswa
Indonesia. CLI Python *offline* (tanpa internet), hanya memakai pustaka
standar, seluruh pesan berbahasa Indonesia.

## Masalahnya

Tiap awal semester, menyusun KRS dari pengumuman kelas kampus itu rawan
dan makan waktu: tiap mata kuliah punya beberapa pilihan kelas, ada kelas
yang bertemu dua kali seminggu (teori + praktikum), total SKS tidak boleh
melewati batas, dan mata kuliah wajib tidak boleh ada yang tertinggal.
Satu bentrok yang luput baru ketahuan saat KRS ditolak — atau lebih
buruk, saat kuliah sudah jalan. SusunJadwal memeriksa pilihan kelasmu
sebelum kamu benar-benar mendaftar: bentrok, total SKS, dan kelengkapan
mata kuliah wajib, sekaligus menampilkan jadwal mingguannya.

SusunJadwal bisa **memeriksa** pilihan kelas yang kamu tentukan sendiri
(perintah `cek`), dan sejak Day-2 juga **mencarikan** kombinasi kelas
bebas bentrok secara otomatis (perintah `cari`): semua mata kuliah wajib
terambil tepat satu kelas, mata kuliah pilihan diambil sebanyak mungkin
selama muat, total SKS tidak melewati batas, dan waktu yang kamu larang
(mis. Jumat 11:00–13:00) tidak dipakai kuliah. Sejak Day-3, `cari`
juga menerima **preferensi waktu lunak** (hindari pagi/Jumat siang/hari
tertentu, jeda antarkelas, hari kosong) yang dinilai sebagai **skor
0–100** per solusi, dan satu solusi bisa **diekspor ke CSV/Markdown**
untuk dibuka di spreadsheet atau ditempel ke catatan. Sejak Day-4,
satu solusi juga bisa **diekspor ke ICS** untuk diimpor ke aplikasi
kalender (Google Calendar, Apple Calendar, Outlook, dan sejenisnya)
sebagai acara kuliah berulang mingguan.

## Cara menjalankan

Butuh Python 3.9 atau lebih baru. Dari folder proyek ini, tanpa instalasi:

```bash
python3 -m susunjadwal --version
python3 -m susunjadwal cek contoh/semester-5.json
python3 -m susunjadwal cari contoh/semester-5.json
```

Atau pasang sebagai perintah `susunjadwal`:

```bash
pip install .
susunjadwal cek contoh/semester-5.json
```

## Format berkas katalog

Katalog adalah daftar mata kuliah beserta pilihan kelasnya, ditulis
sendiri dari pengumuman jadwal kampus. Dua format didukung dan isinya
setara — contoh lengkap keduanya ada di `contoh/semester-5.json` dan
`contoh/semester-5.csv` (7 mata kuliah: 5 wajib 15 SKS + 2 pilihan).

### JSON

```json
{
  "nama": "Semester 5 — Teknik Informatika",
  "batas_sks": 24,
  "mata_kuliah": [
    {
      "kode": "IF301",
      "nama": "Basis Data",
      "sks": 3,
      "wajib": true,
      "pilihan": [
        {"kelas": "A", "dosen": "Dr. Siti Aminah, M.T.", "hari": "Senin",
          "mulai": "08:00", "selesai": "10:30", "ruang": "R.301"},
        {"kelas": "B", "dosen": "Dr. Budi Hartono, M.Kom.",
          "pertemuan": [
            {"hari": "Selasa", "mulai": "13:00", "selesai": "14:40", "ruang": "R.302"},
            {"hari": "Kamis", "mulai": "13:00", "selesai": "15:30", "ruang": "Lab Basis Data"}
          ]}
      ]
    }
  ]
}
```

Aturannya:

- `nama` dan `batas_sks` boleh dihilangkan; batas SKS bawaan 24.
- Pilihan kelas satu pertemuan ditulis ringkas (`hari`/`mulai`/`selesai`/
  `ruang` langsung di pilihan); kelas multi-pertemuan memakai daftar
  `pertemuan` seperti kelas B di atas. Pilihan dipilih **utuh** — teori
  dan praktikumnya tidak bisa diambil separuh.
- `hari`: nama hari Indonesia `Senin`..`Minggu` atau singkatannya
  (`sen`, `sel`, `rab`, `kam`, `jum`, `sab`, `min`).
- `mulai`/`selesai`: `"08:00"`, `"8.00"`, atau angka jam penuh `8`.
  Jam selesai harus setelah jam mulai.
- `sks` bilangan bulat 1–10; `batas_sks` bilangan bulat 1–60.
- `wajib`: `true`/`false` (atau teks `ya`/`tidak`); bila dihilangkan
  dianggap wajib.
- Kode mata kuliah dan nama kelas tidak boleh duplikat, dan pertemuan
  satu kelas tidak boleh saling bentrok. Semua kesalahan format
  dilaporkan dalam Bahasa Indonesia dan menyebut letak masalahnya —
  bukan *traceback*.
- **Kunci JSON yang tidak dikenal ditolak**, di semua level (katalog,
  mata kuliah, pilihan, pertemuan) — jadi salah ketik seperti
  `"wajibb": false` adalah galat yang menyebut kuncinya, bukan diam-diam
  terbaca sebagai wajib. Kunci JSON duplikat juga ditolak.
- Pilihan kelas tidak boleh mencampur daftar `pertemuan` dengan field
  ringkas `hari`/`mulai`/`selesai`/`ruang` — kombinasi itu ditolak
  sebagai galat, bukan salah satunya diabaikan diam-diam.
- Katalog dibatasi paling banyak **100 mata kuliah**; lebih dari itu
  ditolak dengan pesan yang jelas (satu semester nyata jauh di bawah
  itu, dan batas ini menjaga pencarian tetap cepat dan aman).

### CSV

Satu baris = satu pertemuan. Baris dengan `kode`+`kelas` yang sama
digabung menjadi satu pilihan multi-pertemuan (nama/sks/wajib/dosen
antarbarisnya harus konsisten):

```csv
kode,nama,sks,kelas,hari,mulai,selesai,ruang,dosen,wajib
IF301,Basis Data,3,A,Senin,08:00,10:30,R.301,"Dr. Siti Aminah, M.T.",ya
IF301,Basis Data,3,B,Selasa,13:00,14:40,R.302,"Dr. Budi Hartono, M.Kom.",ya
IF301,Basis Data,3,B,Kamis,13:00,15:30,Lab Basis Data,"Dr. Budi Hartono, M.Kom.",ya
```

- Pemisah boleh **koma** maupun **titik-koma** — Excel berbahasa
  Indonesia menyimpan CSV dengan titik-koma karena koma dipakai sebagai
  pemisah desimal. Pemisahnya dideteksi otomatis dari baris judul.
- Kolom `ruang`, `dosen`, dan `wajib` boleh dikosongkan/dihilangkan.
  Nilai `wajib`: `ya`/`tidak` (juga `true`/`false`, `1`/`0`,
  `wajib`/`pilihan`). Pada baris lanjutan kelas yang sama, `wajib`
  kosong berarti **sama dengan baris sebelumnya**, bukan wajib.
- Judul kolom yang duplikat (mis. dua kolom `kode`) ditolak sebagai
  galat, bukan diam-diam yang kedua menang.
- Batas SKS pada CSV diisi lewat flag `--batas-sks` (bawaan 24).

## Perintah

### Lihat katalog: `cek berkas`

```bash
python3 -m susunjadwal cek contoh/semester-5.json
```

Keluaran asli perintah di atas:

```text
Katalog mata kuliah — Semester 5 — Teknik Informatika
Batas SKS: 24 | total SKS katalog: 19 (wajib 15)

IF301 Basis Data (3 SKS, wajib)
  kelas A    Senin 08:00-10:30 (R.301) — Dr. Siti Aminah, M.T.
  kelas B    Selasa 13:00-14:40 (R.302); Kamis 13:00-15:30 (Lab Basis Data) — Dr. Budi Hartono, M.Kom.
IF302 Sistem Operasi (3 SKS, wajib)
  kelas A    Senin 10:30-13:00 (R.301) — Ir. Andi Wijaya, M.T.
  kelas B    Rabu 13:00-15:30 (R.304) — Dr. Rina Marlina, M.Kom.
IF303 Jaringan Komputer (3 SKS, wajib)
  kelas A    Rabu 13:00-14:40 (R.305); Jumat 08:00-09:40 (Lab Jaringan) — Dr. Dedi Supriadi, M.T.
  kelas B    Kamis 08:00-10:30 (R.305) — Dr. Dedi Supriadi, M.T.
IF304 Rekayasa Perangkat Lunak (3 SKS, wajib)
  kelas A    Selasa 08:00-10:30 (R.306) — Dr. Maya Kusuma, M.Kom.
  kelas B    Jumat 13:00-15:30 (R.306) — Dr. Maya Kusuma, M.Kom.
IF305 Pemrograman Web (3 SKS, wajib)
  kelas A    Kamis 10:30-13:00 (Lab Web) — Fajar Nugroho, M.Kom.
  kelas B    Senin 13:00-15:30 (Lab Web) — Fajar Nugroho, M.Kom.
IF306 Kecerdasan Buatan (2 SKS, pilihan)
  kelas A    Jumat 10:00-11:40 (R.307) — Dr. Lilis Suryani, M.T.
  kelas B    Rabu 10:30-12:10 (R.307) — Dr. Lilis Suryani, M.T.
IF307 Keamanan Informasi (2 SKS, pilihan)
  kelas A    Selasa 10:30-12:10 (R.308) — Dr. Hendra Gunawan, M.Kom.
  kelas B    Kamis 15:30-17:10 (R.308) — Dr. Hendra Gunawan, M.Kom.
```

Bila ada pasangan mata kuliah yang **semua** kombinasi kelasnya bentrok
(pasangan mustahil — tidak akan pernah bisa diambil bersamaan semester
ini, apa pun kelasnya), katalog menampilkannya di bagian akhir supaya
ketahuan sebelum mulai menyusun. Katalog juga memperingatkan bila SKS
wajib saja sudah melewati batas.

### Periksa pilihan: `cek berkas --pilih KODE=KELAS,...`

```bash
python3 -m susunjadwal cek contoh/semester-5.json --pilih IF301=A,IF302=A,IF303=B,IF304=A,IF305=A,IF306=A,IF307=A
```

Keluaran aslinya:

```text
Pilihan diperiksa: IF301=A, IF302=A, IF303=B, IF304=A, IF305=A, IF306=A, IF307=A
Total SKS: 19 dari batas 24
Hasil: AMAN, tidak ada bentrok, SKS cukup, dan semua mata kuliah wajib terpilih.

Jadwal mingguan:
  Senin
    08:00-10:30  IF301 Basis Data kelas A (R.301)
    10:30-13:00  IF302 Sistem Operasi kelas A (R.301)
  Selasa
    08:00-10:30  IF304 Rekayasa Perangkat Lunak kelas A (R.306)
    10:30-12:10  IF307 Keamanan Informasi kelas A (R.308)
  Kamis
    08:00-10:30  IF303 Jaringan Komputer kelas B (R.305)
    10:30-13:00  IF305 Pemrograman Web kelas A (Lab Web)
  Jumat
    10:00-11:40  IF306 Kecerdasan Buatan kelas A (R.307)
```

Kode dan kelas tidak peka huruf besar-kecil. Kode yang sama dua kali,
kode tak dikenal, atau kelas tak dikenal adalah galat (kode keluar 2).

Contoh pilihan yang bentrok — IF302 kelas B dan IF303 kelas A sama-sama
Rabu siang:

```bash
python3 -m susunjadwal cek contoh/semester-5.json --pilih IF301=A,IF302=B,IF303=A,IF304=A,IF305=A
```

```text
Pilihan diperiksa: IF301=A, IF302=B, IF303=A, IF304=A, IF305=A
Total SKS: 15 dari batas 24
Bentrok ditemukan (1):
  - IF302 Sistem Operasi (kelas B) bentrok dengan IF303 Jaringan Komputer (kelas A): Rabu 13:00-15:30 (R.304) vs Rabu 13:00-14:40 (R.305)
Hasil: BELUM AMAN (ada bentrok jadwal), perbaiki yang di atas.

Jadwal mingguan:
  Senin
    08:00-10:30  IF301 Basis Data kelas A (R.301)
  Selasa
    08:00-10:30  IF304 Rekayasa Perangkat Lunak kelas A (R.306)
  Rabu
    13:00-14:40  IF303 Jaringan Komputer kelas A (R.305)
    13:00-15:30  IF302 Sistem Operasi kelas B (R.304)
  Kamis
    10:30-13:00  IF305 Pemrograman Web kelas A (Lab Web)
  Jumat
    08:00-09:40  IF303 Jaringan Komputer kelas A (Lab Jaringan)
```

### Cari kombinasi otomatis: `cari berkas`

```bash
python3 -m susunjadwal cari contoh/semester-5.json --maks 1
```

Keluaran asli perintah di atas (tanpa `--maks`, bawaan menampilkan
sampai 5 solusi):

```text
Ditemukan 1 solusi bebas bentrok (peringkat terbaik dulu: SKS pilihan terbanyak, lalu skor preferensi tertinggi, lalu hari kuliah paling sedikit):

Solusi 1 — 19 SKS dari batas 24, skor 100/100, 3 hari kuliah: IF301=A, IF302=A, IF303=B, IF304=B, IF305=A, IF306=A, IF307=B
Jadwal mingguan:
  Senin
    08:00-10:30  IF301 Basis Data kelas A (R.301)
    10:30-13:00  IF302 Sistem Operasi kelas A (R.301)
  Kamis
    08:00-10:30  IF303 Jaringan Komputer kelas B (R.305)
    10:30-13:00  IF305 Pemrograman Web kelas A (Lab Web)
    15:30-17:10  IF307 Keamanan Informasi kelas B (R.308)
  Jumat
    10:00-11:40  IF306 Kecerdasan Buatan kelas A (R.307)
    13:00-15:30  IF304 Rekayasa Perangkat Lunak kelas B (R.306)
```

Solusi terbaik contoh ini mengambil semua 5 mata kuliah wajib **dan**
kedua mata kuliah pilihan (19 SKS), terkumpul di 3 hari kuliah saja
(Senin/Kamis/Jumat).

Flag perintah `cari`:

- `--maks N` — jumlah solusi terbanyak yang ditampilkan, 1–50
  (bawaan 5). Di luar rentang itu adalah galat (kode keluar 2).
- `--larang "Hari JJ:MM-JJ:MM,..."` — waktu yang tidak boleh dipakai
  kuliah, boleh beberapa sekaligus dipisah koma, mis.
  `--larang "Jumat 11:00-13:00,Senin 07:00-09:00"`. Larangan berlaku
  ke **semua** pertemuan pilihan kelas, termasuk pertemuan kedua kelas
  multi-pertemuan. Format yang salah adalah galat (kode keluar 2).
- `--batas-sks N` — timpa batas SKS dari berkas.
- `--json` — keluaran JSON terstruktur: `ada_solusi`, `batas_sks`,
  `larangan`, `preferensi`, `terpotong`, dan daftar `solusi`
  (masing-masing memuat `total_sks`, `sks_pilihan_terambil`, `skor`,
  `rincian_penalti`, `hari_terpakai`, `terpilih` beserta
  pertemuannya, dan `tidak_diambil` beserta alasannya).
- Flag preferensi waktu lunak dan ekspor dijelaskan di bagian
  berikutnya: `--hindari-pagi`, `--hindari-jumat-siang`,
  `--hindari-hari`, `--jeda-maks`, `--hari-kosong`, `--ekspor`,
  `--solusi`, `--mulai`, `--minggu`.

Contoh larangan waktu — Jumat 11:00–13:00 tidak boleh ada kuliah,
solusinya bergeser ke kombinasi lain yang tetap 19 SKS dan malah bebas
Jumat sama sekali:

```bash
python3 -m susunjadwal cari contoh/semester-5.json --maks 1 --larang "Jumat 11:00-13:00"
```

```text
Larangan waktu: Jumat 11:00-13:00
Ditemukan 1 solusi bebas bentrok (peringkat terbaik dulu: SKS pilihan terbanyak, lalu skor preferensi tertinggi, lalu hari kuliah paling sedikit):

Solusi 1 — 19 SKS dari batas 24, skor 100/100, 3 hari kuliah: IF301=B, IF302=B, IF303=B, IF304=A, IF305=A, IF306=B, IF307=A
Jadwal mingguan:
  Selasa
    08:00-10:30  IF304 Rekayasa Perangkat Lunak kelas A (R.306)
    10:30-12:10  IF307 Keamanan Informasi kelas A (R.308)
    13:00-14:40  IF301 Basis Data kelas B (R.302)
  Rabu
    10:30-12:10  IF306 Kecerdasan Buatan kelas B (R.307)
    13:00-15:30  IF302 Sistem Operasi kelas B (R.304)
  Kamis
    08:00-10:30  IF303 Jaringan Komputer kelas B (R.305)
    10:30-13:00  IF305 Pemrograman Web kelas A (Lab Web)
    13:00-15:30  IF301 Basis Data kelas B (Lab Basis Data)
```

#### Preferensi waktu lunak dan skor solusi

Selain larangan keras (`--larang`), kamu bisa menyatakan waktu yang
**sebaiknya dihindari** lewat flag preferensi. Preferensi bersifat
**lunak**: ia tidak pernah mengalahkan kendala keras — mata kuliah
wajib tetap terambil, batas SKS dan `--larang` tetap mutlak — ia hanya
memengaruhi peringkat di antara solusi yang sama-sama sah. Setiap
solusi dinilai **skor 0–100** (`maks(0, 100 - total penalti)`) dan
rincian penaltinya ditampilkan per item supaya bisa diaudit. Tanpa
preferensi aktif, skor selalu 100.

Definisi penalti eksplisit:

| Flag | Arti | Penalti |
|---|---|---|
| `--hindari-pagi` | pertemuan **mulai sebelum 09:00** (mulai tepat 09:00 tidak kena) | **-10** per pertemuan |
| `--hindari-jumat-siang` | pertemuan Jumat yang **beririsan 11:00–13:00** | **-15** per pertemuan |
| `--hindari-hari "Sabtu,Minggu"` | pertemuan pada hari yang dihindari (nama hari Indonesia, boleh singkatan) | **-20** per pertemuan |
| `--jeda-maks MENIT` (0–720) | jeda antarkelas pada hari yang sama melebihi MENIT | **-5 per jam kelebihan**, dibulatkan ke atas, per jeda |
| `--hari-kosong N` (0–5) | target minimal N hari kosong **Senin–Jumat** | **-25 per hari kurang** dari target |

Jeda dihitung antarpertemuan berurutan pada **hari yang sama**
(termasuk pertemuan kedua kelas multi-pertemuan dan dua pertemuan
kelas yang sama), bukan antarhari. Hari kosong hanya dihitung
Senin–Jumat (Sabtu/Minggu tidak dihitung sebagai hari kosong).
Nilai flag di luar rentang, nama hari tidak dikenal, atau koma kosong
pada `--hindari-hari` adalah galat (kode keluar 2).

Contoh: hindari pagi dan Jumat siang, jeda antarkelas sebaiknya
paling lama 60 menit, dan targetkan 2 hari kosong Senin–Jumat.
Solusi terbaik tetap 19 SKS — preferensi tidak mengorbankan SKS —
dengan skor 80 (dua pertemuan pagi yang tidak terhindarkan), dan
solusi kedua skor 70 karena tambahan penalti jeda Selasa:

```bash
python3 -m susunjadwal cari contoh/semester-5.json --maks 2 --hindari-pagi --hindari-jumat-siang --jeda-maks 60 --hari-kosong 2
```

Keluaran asli perintah di atas:

```text
Ditemukan 2 solusi bebas bentrok (peringkat terbaik dulu: SKS pilihan terbanyak, lalu skor preferensi tertinggi, lalu hari kuliah paling sedikit):

Solusi 1 — 19 SKS dari batas 24, skor 80/100, 3 hari kuliah: IF301=B, IF302=B, IF303=B, IF304=A, IF305=A, IF306=B, IF307=A
  penalti -10: IF303 kelas B Kamis 08:00-10:30 mulai sebelum 09:00
  penalti -10: IF304 kelas A Selasa 08:00-10:30 mulai sebelum 09:00
Jadwal mingguan:
  Selasa
    08:00-10:30  IF304 Rekayasa Perangkat Lunak kelas A (R.306)
    10:30-12:10  IF307 Keamanan Informasi kelas A (R.308)
    13:00-14:40  IF301 Basis Data kelas B (R.302)
  Rabu
    10:30-12:10  IF306 Kecerdasan Buatan kelas B (R.307)
    13:00-15:30  IF302 Sistem Operasi kelas B (R.304)
  Kamis
    08:00-10:30  IF303 Jaringan Komputer kelas B (R.305)
    10:30-13:00  IF305 Pemrograman Web kelas A (Lab Web)
    13:00-15:30  IF301 Basis Data kelas B (Lab Basis Data)

Solusi 2 — 19 SKS dari batas 24, skor 70/100, 3 hari kuliah: IF301=B, IF302=B, IF303=B, IF304=A, IF305=A, IF306=B, IF307=B
  penalti -10: IF303 kelas B Kamis 08:00-10:30 mulai sebelum 09:00
  penalti -10: IF304 kelas A Selasa 08:00-10:30 mulai sebelum 09:00
  penalti -10: jeda Selasa 10:30-13:00 antara IF304 dan IF301 melebihi 60 menit
Jadwal mingguan:
  Selasa
    08:00-10:30  IF304 Rekayasa Perangkat Lunak kelas A (R.306)
    13:00-14:40  IF301 Basis Data kelas B (R.302)
  Rabu
    10:30-12:10  IF306 Kecerdasan Buatan kelas B (R.307)
    13:00-15:30  IF302 Sistem Operasi kelas B (R.304)
  Kamis
    08:00-10:30  IF303 Jaringan Komputer kelas B (R.305)
    10:30-13:00  IF305 Pemrograman Web kelas A (Lab Web)
    13:00-15:30  IF301 Basis Data kelas B (Lab Basis Data)
    15:30-17:10  IF307 Keamanan Informasi kelas B (R.308)
```

#### Ekspor CSV/Markdown/ICS

Satu solusi bisa diekspor ke stdout (arahkan ke berkas bila perlu)
dengan `--ekspor csv`, `--ekspor md`, atau `--ekspor ics`, dan
`--solusi N` memilih
solusi peringkat ke-N (bawaan 1; hanya berlaku bersama `--ekspor` —
memakainya tanpa `--ekspor` adalah galat kode keluar 2, begitu juga
menggabungkan `--ekspor` dengan `--json`, atau `--solusi` melebihi
jumlah solusi yang ditemukan):

```bash
python3 -m susunjadwal cari contoh/semester-5.json --hindari-pagi --hindari-jumat-siang --jeda-maks 60 --hari-kosong 2 --ekspor csv > jadwal.csv
python3 -m susunjadwal cari contoh/semester-5.json --hindari-pagi --hindari-jumat-siang --jeda-maks 60 --hari-kosong 2 --ekspor md --solusi 2 > jadwal.md
```

Keluaran asli ekspor CSV solusi peringkat 1 (satu baris per pertemuan,
urut hari/jam):

```csv
kode,nama,sks,wajib,kelas,dosen,hari,mulai,selesai,ruang
IF304,Rekayasa Perangkat Lunak,3,ya,A,"Dr. Maya Kusuma, M.Kom.",Selasa,08:00,10:30,R.306
IF307,Keamanan Informasi,2,tidak,A,"Dr. Hendra Gunawan, M.Kom.",Selasa,10:30,12:10,R.308
IF301,Basis Data,3,ya,B,"Dr. Budi Hartono, M.Kom.",Selasa,13:00,14:40,R.302
IF306,Kecerdasan Buatan,2,tidak,B,"Dr. Lilis Suryani, M.T.",Rabu,10:30,12:10,R.307
IF302,Sistem Operasi,3,ya,B,"Dr. Rina Marlina, M.Kom.",Rabu,13:00,15:30,R.304
IF303,Jaringan Komputer,3,ya,B,"Dr. Dedi Supriadi, M.T.",Kamis,08:00,10:30,R.305
IF305,Pemrograman Web,3,ya,A,"Fajar Nugroho, M.Kom.",Kamis,10:30,13:00,Lab Web
IF301,Basis Data,3,ya,B,"Dr. Budi Hartono, M.Kom.",Kamis,13:00,15:30,Lab Basis Data
```

Keluaran asli ekspor Markdown solusi peringkat 2:

```markdown
# Jadwal kuliah — 19 SKS dari batas 24, skor preferensi 70/100

| Hari | Jam | Kode | Mata kuliah | SKS | Kelas | Dosen | Ruang |
| --- | --- | --- | --- | ---: | --- | --- | --- |
| Selasa | 08:00-10:30 | IF304 | Rekayasa Perangkat Lunak | 3 | A | Dr. Maya Kusuma, M.Kom. | R.306 |
| Selasa | 13:00-14:40 | IF301 | Basis Data | 3 | B | Dr. Budi Hartono, M.Kom. | R.302 |
| Rabu | 10:30-12:10 | IF306 | Kecerdasan Buatan | 2 | B | Dr. Lilis Suryani, M.T. | R.307 |
| Rabu | 13:00-15:30 | IF302 | Sistem Operasi | 3 | B | Dr. Rina Marlina, M.Kom. | R.304 |
| Kamis | 08:00-10:30 | IF303 | Jaringan Komputer | 3 | B | Dr. Dedi Supriadi, M.T. | R.305 |
| Kamis | 10:30-13:00 | IF305 | Pemrograman Web | 3 | A | Fajar Nugroho, M.Kom. | Lab Web |
| Kamis | 13:00-15:30 | IF301 | Basis Data | 3 | B | Dr. Budi Hartono, M.Kom. | Lab Basis Data |
| Kamis | 15:30-17:10 | IF307 | Keamanan Informasi | 2 | B | Dr. Hendra Gunawan, M.Kom. | R.308 |
```

Ekspor aman terhadap teks katalog yang jahat:

- **CSV anti *formula-injection*** — sel yang diawali `=`, `+`, `-`,
  `@`, `|`, atau `%` (termasuk setelah whitespace/tab/NBSP/BOM) diberi
  awalan apostrof, jadi nama mata kuliah seperti `=2+5|cmd` atau dosen
  `@SUM(A1)` tidak berubah menjadi formula saat dibuka di spreadsheet.
  *Quoting* mengikuti modul `csv` standar (mis. nama dosen berkoma
  ter-*quote* seperti contoh di atas).
- **Markdown** — teks dibersihkan dari karakter kontrol/format/bidi,
  lalu `&`, `<`, `>` di-*escape* menjadi entitas HTML dan `\`, `|`,
  `[`, `]`, *backtick* di-*escape*, sehingga pipa, baris baru, tautan
  `[teks](url)`, atau HTML seperti `<a href=...>klik</a>` di nama/dosen
  tidak memecah tabel dan tidak menyuntikkan tautan aktif.

#### Ekspor ICS kalender

Ekspor ICS mengubah satu solusi menjadi berkas kalender `.ics`
(RFC 5545) berisi satu acara (`VEVENT`) berulang mingguan untuk
**setiap pertemuan** — kelas multi-pertemuan (teori + praktikum)
menjadi dua acara terpisah sesuai hari/jamnya masing-masing.
Flag-nya:

- `--ekspor ics` — wajib digabung `--mulai`; menggabungkannya dengan
  `--json` adalah galat kode keluar 2 (pola yang sama seperti ekspor
  CSV/Markdown).
- `--mulai YYYY-MM-DD` — tanggal mulai semester, **wajib** untuk ICS.
  Formatnya ketat `YYYY-MM-DD` dan tanggalnya harus nyata
  (`2026-02-30` ditolak); format lain adalah galat kode keluar 2.
- `--minggu N` — jumlah minggu perkuliahan, 1–52, **bawaan 16**.
  Di luar rentang itu galat kode keluar 2.
- `--solusi N` — solusi peringkat ke-N yang diekspor (bawaan 1),
  sama seperti ekspor CSV/Markdown; melebihi jumlah solusi yang
  ditemukan adalah galat yang menyebut `--maks`.
- `--mulai`/`--minggu` tanpa `--ekspor ics` adalah galat kode
  keluar 2, bukan diam-diam diabaikan. Semua flag ICS divalidasi
  **di muka**: flag yang salah tetap kode keluar 2 bahkan pada
  katalog yang tidak punya solusi (yang sah tetap kode keluar 1).

```bash
python3 -m susunjadwal cari contoh/semester-5.json --ekspor ics --mulai 2026-02-09 > jadwal.ics
python3 -m susunjadwal cari contoh/semester-5.json --ekspor ics --mulai 2026-02-09 --minggu 14 --solusi 2 > jadwal.ics
```

Lalu impor `jadwal.ics` ke aplikasi kalendermu. Cuplikan keluaran
asli perintah pertama di atas (7 acara untuk 7 pertemuan solusi
peringkat 1; `DTSTAMP` adalah cap waktu ekspor dalam UTC, jadi
nilainya akan berbeda saat kamu menjalankannya — selebihnya persis
sama; berkas aslinya memakai akhir baris CRLF sesuai RFC 5545):

```ics
BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//SusunJadwal//Jadwal Kuliah//ID
CALSCALE:GREGORIAN
METHOD:PUBLISH
X-WR-CALNAME:Jadwal Kuliah
X-WR-TIMEZONE:Asia/Jakarta
BEGIN:VTIMEZONE
TZID:Asia/Jakarta
BEGIN:STANDARD
DTSTART:19700101T000000
TZOFFSETFROM:+0700
TZOFFSETTO:+0700
TZNAME:WIB
END:STANDARD
END:VTIMEZONE
BEGIN:VEVENT
UID:susunjadwal-bfed2f7a29ebe99d093daf91@susunjadwal
DTSTAMP:20261224T061048Z
DTSTART;TZID=Asia/Jakarta:20260209T080000
DTEND;TZID=Asia/Jakarta:20260209T103000
RRULE:FREQ=WEEKLY;COUNT=16;BYDAY=MO
SUMMARY:IF301 Basis Data (kelas A)
LOCATION:R.301
DESCRIPTION:IF301 Basis Data\, kelas A\, 3 SKS\, wajib\, dosen Dr. Siti Ami
 nah\, M.T.
END:VEVENT
```

Keputusan dan aturan ekspor ICS, semuanya eksplisit:

- **Zona waktu eksplisit Asia/Jakarta (WIB, +07:00)** — berkas
  memuat komponen `VTIMEZONE` untuk `Asia/Jakarta` dan setiap
  `DTSTART`/`DTEND` memakai `TZID=Asia/Jakarta`. Bukan waktu
  *floating* (tanpa zona, yang ditafsirkan beda-beda oleh tiap
  aplikasi) dan bukan UTC diam-diam yang menggeser jam kuliah.
  Jam kuliah di katalog adalah jam dinding WIB, dan tetap jam
  dinding WIB di kalender mana pun berkas ini diimpor. Satu-satunya
  cap UTC adalah `DTSTAMP` (wajib UTC menurut RFC 5545), yaitu
  waktu berkas diekspor, bukan jam kuliah.
- **Kemunculan pertama** tiap acara adalah **hari kuliah pertama
  pada atau setelah tanggal `--mulai`**, bukan selalu tanggal mulai
  itu sendiri. Mis. `--mulai 2026-02-11` (Rabu): kelas Senin pertama
  kali muncul 2026-02-16, sedangkan kelas Kamis/Jumat muncul pada
  minggu yang sama (12/13 Februari).
- **Pengulangan mingguan sebanyak `--minggu` kali**
  (`RRULE:FREQ=WEEKLY;COUNT=16;BYDAY=MO` pada contoh di atas):
  `COUNT` adalah jumlah kemunculan, jadi `--minggu 16` berarti
  16 kali kuliah untuk pertemuan itu, terhitung dari kemunculan
  pertamanya masing-masing.
- **Selesai `24:00` digeser ke 00:00 hari berikutnya** — selesai
  tepat tengah malam sah di katalog, tapi ICS tidak mengenal
  `T240000`; kelas Senin 22:00–24:00 menjadi `DTSTART` Senin 22:00,
  `DTEND` Selasa 00:00, dengan `BYDAY` tetap hari kuliah aslinya
  (Senin). Berlaku juga untuk kelas Minggu malam.
- **Teks di-*escape* sesuai RFC 5545** — *backslash*, koma, dan
  titik-koma pada nama mata kuliah/dosen/ruang di-*escape* (urutan
  *backslash* dulu, terlihat sebagai `\,` pada `DESCRIPTION` di
  atas), dan karakter kontrol/format/bidi dibuang lebih dulu
  sehingga teks katalog tidak bisa menyuntikkan baris ICS palsu.
- **Baris dilipat maks 75 oktet** (CRLF + satu spasi, terlihat pada
  `DESCRIPTION` yang terlipat di atas) tanpa memotong karakter
  UTF-8 *multibyte* di tengah — nama beraksen/emoji tetap utuh
  setelah *unfolding*.
- **UID deterministik** — diturunkan dari kode + kelas + hari + jam
  + tanggal kemunculan pertama, jadi mengekspor ulang solusi
  semester yang sama menghasilkan UID yang sama dan impor ulang
  tidak menggandakan acara; semester berbeda (mis. Februari vs
  Agustus) UID-nya berbeda sehingga tidak saling menimpa.

#### Mata kuliah pilihan boleh tidak diambil

Mata kuliah wajib **harus** terambil tepat satu kelas di setiap solusi.
Mata kuliah pilihan **boleh tidak diambil** — solver tidak akan
mengorbankan mata kuliah wajib atau mengembalikan jadwal kosong hanya
demi bebas bentrok; pilihan yang bentrok dengan semua kombinasi wajib,
kena larangan waktu, atau SKS-nya tidak muat akan ditinggalkan, dan
setiap solusi menyebut mata kuliah pilihan yang tidak diambil
**beserta alasannya** (bentrok dengan mata kuliah apa, kena larangan,
atau SKS lewat batas). Contohnya bila batas SKS semester ini hanya 17,
satu dari dua mata kuliah pilihan harus ditinggalkan:

```bash
python3 -m susunjadwal cari contoh/semester-5.json --maks 1 --batas-sks 17
```

```text
Ditemukan 1 solusi bebas bentrok (peringkat terbaik dulu: SKS pilihan terbanyak, lalu skor preferensi tertinggi, lalu hari kuliah paling sedikit):

Solusi 1 — 17 SKS dari batas 17, skor 100/100, 3 hari kuliah: IF301=A, IF302=A, IF303=A, IF304=B, IF305=B, IF306=A
  tidak diambil: IF307 Keamanan Informasi (2 SKS) — jadwalnya muat, tapi SKS-nya lewat batas (17 + 2 > 17)
Jadwal mingguan:
  Senin
    08:00-10:30  IF301 Basis Data kelas A (R.301)
    10:30-13:00  IF302 Sistem Operasi kelas A (R.301)
    13:00-15:30  IF305 Pemrograman Web kelas B (Lab Web)
  Rabu
    13:00-14:40  IF303 Jaringan Komputer kelas A (R.305)
  Jumat
    08:00-09:40  IF303 Jaringan Komputer kelas A (Lab Jaringan)
    10:00-11:40  IF306 Kecerdasan Buatan kelas A (R.307)
    13:00-15:30  IF304 Rekayasa Perangkat Lunak kelas B (R.306)
```

#### Bila tidak ada solusi

Kalau memang tidak ada kombinasi yang memenuhi semua syarat, `cari`
tidak menampilkan daftar kosong diam-diam — ia menjelaskan
penyebabnya dan keluar dengan kode 1:

```bash
python3 -m susunjadwal cari contoh/semester-5.json --maks 1 --batas-sks 12
```

```text
Tidak ada solusi bebas bentrok.
  - SKS mata kuliah wajib saja sudah 15, melewati batas 12 — naikkan batas SKS atau kurangi mata kuliah wajib
```

Penjelasan lain yang bisa muncul: semua kelas suatu mata kuliah wajib
kena larangan waktu, sepasang mata kuliah wajib yang mustahil diambil
bersamaan (kedua mata kuliahnya disebut), atau kombinasi mata kuliah
wajib yang secara keseluruhan mustahil bebas bentrok.

### Flag lain

- `--batas-sks N` — timpa batas SKS dari berkas, mis. bila jatah SKS-mu
  semester ini 18: `--batas-sks 18`.
- `--json` — keluaran JSON terstruktur (untuk katalog, hasil cek,
  maupun hasil `cari`), cocok diproses program lain. Hasil cek JSON
  memuat `aman`, `total_sks`, `batas_sks`, `lewat_batas`, `terpilih`,
  `bentrok`, dan `wajib_belum_dipilih`.
- `--version` — menampilkan `SusunJadwal 0.2.0`.
- `-h` / `--help` — bantuan.

### Kode keluar

| Kode | Arti |
|---|---|
| 0 | Sukses. Untuk `--pilih`: **aman** — pilihan lengkap semua mata kuliah wajib, tidak ada bentrok, dan total SKS tidak melewati batas. Untuk `cari`: ada solusi bebas bentrok. |
| 1 | Belum aman / tidak ada solusi: ada bentrok, total SKS melewati batas, **mata kuliah wajib belum lengkap dipilih**, atau `cari` tidak menemukan kombinasi bebas bentrok (penyebabnya dijelaskan). Pilihan yang bersih tapi belum lengkap tetap kode 1, bukan aman. |
| 2 | Berkas/pilihan/flag tidak valid: berkas tidak ditemukan, format salah, kode/kelas tak dikenal atau duplikat, `--maks` di luar 1–50, `--larang` formatnya salah, `--pilih` kosong, flag preferensi di luar rentang/hari tidak dikenal, `--solusi` tanpa `--ekspor` atau melebihi jumlah solusi, `--ekspor` digabung `--json`, `--ekspor ics` tanpa `--mulai` atau `--mulai` formatnya salah/tanggalnya mustahil, `--minggu` di luar 1–52, `--mulai`/`--minggu` tanpa `--ekspor ics`. Pesan galatnya berbahasa Indonesia. |

## Cara deteksi bentrok bekerja

- Dua pertemuan bentrok bila **hari sama dan rentang waktunya
  beririsan**. Kelas yang selesai tepat saat kelas lain mulai (mis.
  08:00–10:30 lalu 10:30–13:00) **tidak** bentrok — di contoh di atas
  IF301=A dan IF302=A berurutan seperti itu dan hasilnya aman.
- Kelas multi-pertemuan diperiksa **semua** pertemuannya: cukup satu
  pertemuan (mis. praktikumnya) yang bertabrakan, seluruh pilihan itu
  bentrok, dan laporan menyebut pertemuan persisnya.
- Pasangan mustahil (semua kombinasi kelas dua mata kuliah bentrok)
  dilaporkan saat melihat katalog, sebelum kamu membuang waktu mencoba
  kombinasi yang memang tidak mungkin.

## Cara peringkat solusi bekerja

Pencarian memakai *backtracking* dengan urutan MRV (mata kuliah dengan
pilihan kelas yang masih mungkin paling sedikit diputuskan dulu) +
*forward checking*, ditambah *branch-and-bound* supaya katalog besar
tidak meledak kombinatorial. Solusi diurutkan deterministik — katalog
yang sama selalu menghasilkan urutan yang sama:

1. **SKS mata kuliah pilihan terambil terbanyak** — solver menghargai
   pilihan yang berhasil diambil, bukan membuang semua pilihan demi
   jadwal kosong yang bebas bentrok.
2. Lalu **jumlah mata kuliah pilihan terambil terbanyak** (dua mata
   kuliah 3 SKS mengalahkan satu mata kuliah 6 SKS).
3. Lalu **skor preferensi tertinggi** (lihat *Preferensi waktu lunak
   dan skor solusi*; tanpa preferensi semua skor 100).
4. Lalu **hari kuliah paling sedikit** — jadwal terkumpul di hari yang
   lebih sedikit lebih disukai.
5. Terakhir urutan kelas menurut katalog, supaya hasilnya stabil.

Urutan lengkapnya: **SKS pilihan → jumlah pilihan → skor preferensi →
hari terpakai → urutan katalog**. *Branch-and-bound* memakai kunci
optimistis yang memasukkan skor preferensi maksimum yang masih bisa
dicapai (termasuk penalti jeda/hari-kosong yang tak terhindarkan),
supaya cabang yang skornya lebih baik tidak salah terpotong —
kebenaran peringkatnya diverifikasi terhadap pencarian *brute-force*
pada katalog acak *seed* tetap termasuk preferensi dan larangan.

Pencarian juga dibatasi jumlah langkahnya; bila batas itu tercapai
pada katalog yang sangat besar/rumit, hasilnya ditandai **terpotong**
secara jujur (di keluaran teks maupun field `terpotong` pada JSON) —
solusi yang ditampilkan tetap sah dan bebas bentrok, hanya mungkin
bukan yang peringkatnya paling atas.

## Perbaikan audit sore 23 Desember 2026 dan pagi 24 Desember 2026

Sebelum ekspor ICS ditulis, rancangan Day-4 diaudit sore
23 Desember dengan menjalankan kode Day-3; syaratnya diterapkan
sejak awal dan dijaga test regresi:

- **Selesai `24:00`** sah di katalog (kelas Senin 22:00–24:00 lolos
  `cek` dan ekspor CSV/Markdown), jadi `DTEND` ICS digeser ke 00:00
  hari berikutnya — bukan `T240000` — dengan `BYDAY` tetap hari
  kuliah aslinya.
- **Koma, titik-koma, dan *backslash*** pada nama/dosen/ruang lolos
  apa adanya dari pembersihan teks Day-3, jadi teks ICS
  (`SUMMARY`/`LOCATION`/`DESCRIPTION`) meng-*escape* ketiganya
  sesuai RFC 5545, urutan *backslash* dulu.
- **Baris ICS dilipat maks 75 oktet** tanpa memotong karakter UTF-8
  *multibyte* (nama beraksen/emoji) di tengah.
- **UID deterministik** dan `DTSTAMP` UTC wajib ada, supaya impor
  ulang tidak menggandakan acara.
- **Kemunculan pertama** = hari kuliah pertama pada/setelah tanggal
  mulai, durasi semester eksplisit lewat `COUNT` minggu, dan
  keputusan zona waktu (Asia/Jakarta + `VTIMEZONE`) ditulis
  eksplisit — bukan *floating*/UTC diam-diam.
- **Pola flag Day-3 diteruskan**: `--ekspor ics` gabung `--json`
  galat kode keluar 2, `--solusi` tanpa `--ekspor` tetap galat,
  `--solusi` melebihi jumlah solusi galat menyebut `--maks`.

Audit pagi 24 Desember pada kode ICS sesi pertama menemukan empat
hal lagi, semuanya diperbaiki dan dijaga test regresi:

- **UID per semester** — kunci UID kini memasukkan tanggal
  kemunculan pertama dan menormalisasi kapitalisasi kode/kelas,
  jadi ekspor Februari vs Agustus tidak lagi bertabrakan UID-nya
  (dan saling menimpa di kalender), sementara ekspor ulang semester
  yang sama — termasuk beda kapitalisasi kode/kelas — tetap sama.
- **Format tahun manual** — `--mulai 0001-01-01` tidak lagi
  menghasilkan `DTSTART` rusak (format `%Y` tidak mengisi nol di
  depan); tahun selalu empat digit.
- **Batas kalender 9999-12-31** — kemunculan pertama, `DTEND`
  24:00, atau akhir pengulangan yang melewati batas itu kini galat
  Bahasa Indonesia kode keluar 2, bukan *crash*/*traceback*.
- **`DTSTAMP` berzona waktu dikonversi ke UTC** dengan benar
  (mis. +07:00 pukul 12:00 menjadi `050000Z`), bukan ditempeli `Z`
  apa adanya.

## Perbaikan audit sore 22 Desember 2026 dan pagi 23 Desember 2026

Sebelum preferensi/ekspor ditulis, rancangan Day-3 diaudit sore
22 Desember; syaratnya diterapkan sejak awal dan dijaga test regresi:

- **Preferensi lunak tidak mengalahkan kendala keras** — wajib tetap
  terambil, batas SKS dan `--larang` tetap mutlak; peringkat eksplisit
  SKS pilihan → jumlah pilihan → skor preferensi → hari terpakai →
  urutan katalog, dan kunci optimistis *branch-and-bound* memasukkan
  skor maksimum yang masih bisa dicapai (dibuktikan *brute-force*
  katalog acak *seed* tetap termasuk preferensi).
- **Ekspor CSV anti *formula-injection*** — sel diawali `= + - @ | %`
  (termasuk setelah whitespace/NBSP/tab) diberi awalan apostrof +
  *quoting* modul `csv`; **ekspor Markdown** meng-*escape* pipa, baris
  baru, dan tautan `[teks](url)` supaya tabel tidak pecah dan tidak
  menyuntikkan tautan aktif.
- **Jeda antarkelas** dihitung antarpertemuan pada hari yang sama
  (termasuk multi-pertemuan), bukan antarhari; batas jam pagi/Jumat
  siang/hari dihindari didefinisikan eksplisit (lihat tabel penalti).
- **Galat `--larang` dibedakan** — jam tidak valid (mis. `25:00`,
  `08:60`) kini dilaporkan "jam tidak valid (jam 0-24, menit 0-59)",
  beda dari jam selesai tidak setelah jam mulai.

Audit pagi 23 Desember menemukan tiga hal lagi, semuanya diperbaiki
dan dijaga test regresi:

- **(A) Kunci optimistis skor diperkuat** memasukkan penalti jeda dan
  hari-kosong yang tak terhindarkan, sehingga katalog besar dengan
  preferensi jeda/hari-kosong tidak lagi meledak/terpotong, dengan
  peringkat tetap benar terhadap *brute-force*.
- **(B) Ekspor Markdown meng-*escape* HTML** — `&`, `<`, `>` menjadi
  entitas HTML, jadi `<a href=...>klik</a>` dan `<script>` di
  nama/dosen tidak lolos apa adanya.
- **(C) `--solusi N` tanpa `--ekspor`** kini galat jelas kode keluar 2,
  bukan diam-diam diabaikan.

## Perbaikan audit sore 21 Desember 2026 dan pagi 22 Desember 2026

Sebelum solver ditulis, kode Day-1 diaudit lagi sore 21 Desember dan
hasilnya diperbaiki di awal Day-2 (masing-masing kini dijaga test
regresi):

- **Kunci JSON asing/duplikat ditolak** — `"wajibb": false` tidak lagi
  diam-diam terbaca wajib; kunci tak dikenal di level katalog/mata
  kuliah/pilihan/pertemuan adalah galat yang menyebut kuncinya, dan
  kunci duplikat (`"wajib": false, "wajib": true`) ditolak, bukan
  yang terakhir menang diam-diam.
- **Daftar `pertemuan` + field ringkas ditolak** — pilihan kelas yang
  mencampur keduanya tidak lagi mengabaikan field ringkasnya diam-diam.
- **CSV: `wajib` kosong dan judul duplikat** — `wajib` kosong pada
  baris lanjutan kelas yang sama berarti sama dengan baris sebelumnya
  (bukan wajib), dan judul kolom duplikat ditolak.
- **Karakter format/bidi dibuang dari teks katalog** — karakter seperti
  U+202E/U+2066 yang bisa membalik tampilan terminal kini dibuang
  bersama karakter kontrol, termasuk dari alasan mata kuliah pilihan
  tidak diambil pada keluaran JSON.
- **`--pilih ""` (kosong) adalah galat** kode keluar 2, bukan
  menampilkan katalog.

Audit pagi 22 Desember pada solver menemukan dan memperbaiki:
*branch-and-bound* diperkuat (kunci optimistis leksikografis) sehingga
katalog besar yang semua kelasnya cocok selesai sekejap tanpa
terpotong — diverifikasi terhadap pencarian *brute-force* pada ratusan
katalog acak — dan katalog lebih dari 100 mata kuliah (atau JSON
bersarang terlalu dalam) ditolak dengan pesan jelas, bukan *crash*.

## Perbaikan audit pagi 21 Desember 2026

Sebelum unit test ditulis, kode Day-1 diaudit dengan kasus tepi dan
empat hal ini diperbaiki (masing-masing kini dijaga test regresi):

- **SKS/batas desimal tidak lagi terpotong diam-diam** — `2.9` atau
  `24.9` (dan `true`) sekarang ditolak sebagai galat yang menyebut
  letaknya, bukan diam-diam menjadi 2/24/1. Angka bulat persis seperti
  `3.0` tetap diterima sebagai 3.
- **CSV titik-koma** ala Excel Indonesia kini diterima (dideteksi dari
  baris judul), bukan ditolak.
- **Wajib belum lengkap belum aman** — pilihan bersih yang belum
  memuat semua mata kuliah wajib kini berstatus BELUM AMAN dengan kode
  keluar 1, bukan AMAN.
- **Teks katalog dibersihkan dari karakter kontrol** — nama mata
  kuliah/dosen/ruang yang mengandung ESC, baris baru, tab, atau DEL
  ditampilkan aman di terminal dan tidak bisa memalsukan baris keluaran.
  Keluaran `--json` tetap terstruktur apa adanya.

Selain itu field CSV berlebih kini jadi galat yang menyebut nomor
baris, bukan diabaikan diam-diam.

## Batasan jujur

- **Hari libur dan pekan UTS/UAS tidak dikecualikan dari ekspor
  ICS** — acara berulang mingguan sebanyak `--minggu` kali tanpa
  pengecualian (`EXDATE`). Kuliah yang jatuh pada hari libur
  nasional, libur kampus, atau pekan ujian harus dihapus/diubah
  manual di aplikasi kalender setelah impor.
- **Satu zona waktu saja: Asia/Jakarta (WIB)** — jam kuliah selalu
  ditafsirkan sebagai jam dinding WIB. Kampus di WITA/WIT belum
  didukung flag zona waktu; jamnya akan tampil sebagai WIB di
  kalender.
- **Bobot penalti preferensi tetap** (pagi -10, Jumat siang -15, hari
  dihindari -20, jeda -5/jam kelebihan, hari kosong -25/hari kurang)
  dan belum bisa diubah lewat flag; yang bisa diatur adalah
  preferensi mana yang aktif dan batas jeda/target hari kosongnya.
- **Data jadwal harus diisi sendiri** dari pengumuman kampus ke berkas
  JSON/CSV. SusunJadwal tidak mengambil data dari sistem akademik mana
  pun, tidak memeriksa kuota kelas, prasyarat, atau bentrok ruang antar
  mahasiswa — hanya jadwalmu sendiri.
- Satu berkas = satu rencana semester, paling banyak 100 mata kuliah.

## Menjalankan test

```bash
python3 -m unittest discover -s tests -v
```

121 test (parser JSON/CSV, model, analisis, solver, preferensi waktu,
ekspor CSV/Markdown/ICS, CLI `cek`/`cari`, termasuk regresi audit pagi
dan sore 21 Desember, audit pagi dan sore 22 Desember, audit pagi dan
sore 23 Desember, serta audit pagi 24 Desember) — semuanya lolos di
versi 0.2.0.

## Checklist Day-1

- [x] Model mata kuliah/pilihan/pertemuan (multi-pertemuan dipilih utuh)
- [x] Parser katalog JSON dan CSV (koma dan titik-koma)
- [x] Deteksi bentrok, total SKS vs batas, kelengkapan wajib, pasangan mustahil
- [x] CLI `cek` katalog dan `--pilih`, flag `--json`/`--batas-sks`, kode keluar 0/1/2
- [x] Grid jadwal mingguan
- [x] Perbaikan audit pagi 21 Desember 2026 + test regresi
- [x] 39 unit test lolos
- [x] Contoh katalog `contoh/semester-5.json` dan `.csv` yang setara
- [x] README Day-1, versi 0.1.0

## Checklist Day-2

- [x] Solver constraint (backtracking MRV + forward checking +
  branch-and-bound, batas langkah dengan tanda terpotong jujur)
- [x] Perintah `cari` dengan `--maks` (1–50), `--larang`, `--batas-sks`,
  `--json`; kode keluar 0 ada solusi / 1 tidak ada solusi / 2 tidak valid
- [x] Mata kuliah pilihan boleh tidak diambil, dengan alasan per solusi
  (bentrok dengan siapa / kena larangan / SKS lewat batas)
- [x] Peringkat solusi deterministik: SKS pilihan terbanyak, jumlah
  pilihan terbanyak, hari kuliah paling sedikit, urutan katalog
- [x] Penjelasan tidak-ada-solusi yang menyebut penyebabnya
- [x] Perbaikan audit sore 21 Desember dan pagi 22 Desember + test regresi
- [x] 69 unit test lolos
- [x] README Day-2, versi tetap 0.1.0

## Checklist Day-3

- [x] Preferensi waktu lunak: `--hindari-pagi` (sebelum 09:00, -10),
  `--hindari-jumat-siang` (Jumat 11:00–13:00, -15), `--hindari-hari`
  (-20/pertemuan), `--jeda-maks` (-5/jam kelebihan), `--hari-kosong`
  (-25/hari kurang Senin–Jumat); skor solusi 0–100 + rincian penalti
- [x] Peringkat solusi: SKS pilihan → jumlah pilihan → skor preferensi
  → hari terpakai → urutan katalog; preferensi tidak mengalahkan
  wajib/batas SKS/`--larang`
- [x] Ekspor CSV/Markdown satu solusi (`--ekspor csv|md`, `--solusi N`)
  ke stdout, CSV anti *formula-injection*, Markdown anti pipa/tautan/HTML
- [x] Perbaikan audit sore 22 Desember dan pagi 23 Desember (A/B/C)
  + test regresi
- [x] 93 unit test lolos
- [x] README Day-3, versi tetap 0.1.0

## Checklist Day-4

- [x] Ekspor ICS satu solusi (`--ekspor ics`, `--mulai YYYY-MM-DD`
  wajib, `--minggu N` 1–52 bawaan 16, `--solusi N`): satu `VEVENT`
  berulang mingguan per pertemuan, `COUNT` minggu
- [x] Zona waktu eksplisit Asia/Jakarta + `VTIMEZONE` (bukan
  *floating*/UTC diam-diam); kemunculan pertama = hari kuliah
  pertama pada/setelah tanggal mulai; selesai 24:00 digeser 00:00
  hari berikutnya dengan `BYDAY` tetap hari aslinya
- [x] *Escape* teks RFC 5545 (*backslash*/koma/titik-koma), lipat
  baris maks 75 oktet aman UTF-8 *multibyte*, UID deterministik per
  semester, `DTSTAMP` UTC, akhir baris CRLF
- [x] Perbaikan audit sore 23 Desember dan pagi 24 Desember
  + test regresi
- [x] 121 unit test lolos
- [x] README final Day-4, versi 0.2.0

## Roadmap

Selesai — Day-1 sampai Day-4 tuntas dan proyek ditutup di v0.2.0:
periksa pilihan (`cek`), cari kombinasi bebas bentrok (`cari`),
preferensi waktu lunak + skor, dan ekspor CSV/Markdown/ICS. Tidak
ada Day-5 yang direncanakan; batasan yang tersisa (hari libur/
UTS-UAS tidak dikecualikan dari ICS, satu zona waktu WIB, bobot
penalti tetap, data katalog diisi sendiri) tercatat jujur di bagian
*Batasan jujur* di atas.

## Lisensi

MIT.
