# SusunJadwal

**Versi 0.1.0** — penyusun jadwal kuliah bebas bentrok untuk mahasiswa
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
(mis. Jumat 11:00–13:00) tidak dipakai kuliah.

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
Ditemukan 1 solusi bebas bentrok (peringkat terbaik dulu: SKS pilihan terbanyak, lalu hari kuliah paling sedikit):

Solusi 1 — 19 SKS dari batas 24, 3 hari kuliah: IF301=A, IF302=A, IF303=B, IF304=B, IF305=A, IF306=A, IF307=B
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
  `larangan`, `terpotong`, dan daftar `solusi` (masing-masing memuat
  `total_sks`, `sks_pilihan_terambil`, `hari_terpakai`, `terpilih`
  beserta pertemuannya, dan `tidak_diambil` beserta alasannya).

Contoh larangan waktu — Jumat 11:00–13:00 tidak boleh ada kuliah,
solusinya bergeser ke kombinasi lain yang tetap 19 SKS dan malah bebas
Jumat sama sekali:

```bash
python3 -m susunjadwal cari contoh/semester-5.json --maks 1 --larang "Jumat 11:00-13:00"
```

```text
Larangan waktu: Jumat 11:00-13:00
Ditemukan 1 solusi bebas bentrok (peringkat terbaik dulu: SKS pilihan terbanyak, lalu hari kuliah paling sedikit):

Solusi 1 — 19 SKS dari batas 24, 3 hari kuliah: IF301=B, IF302=B, IF303=B, IF304=A, IF305=A, IF306=B, IF307=A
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
Ditemukan 1 solusi bebas bentrok (peringkat terbaik dulu: SKS pilihan terbanyak, lalu hari kuliah paling sedikit):

Solusi 1 — 17 SKS dari batas 17, 3 hari kuliah: IF301=A, IF302=A, IF303=A, IF304=B, IF305=B, IF306=A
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
- `--version` — menampilkan `SusunJadwal 0.1.0`.
- `-h` / `--help` — bantuan.

### Kode keluar

| Kode | Arti |
|---|---|
| 0 | Sukses. Untuk `--pilih`: **aman** — pilihan lengkap semua mata kuliah wajib, tidak ada bentrok, dan total SKS tidak melewati batas. Untuk `cari`: ada solusi bebas bentrok. |
| 1 | Belum aman / tidak ada solusi: ada bentrok, total SKS melewati batas, **mata kuliah wajib belum lengkap dipilih**, atau `cari` tidak menemukan kombinasi bebas bentrok (penyebabnya dijelaskan). Pilihan yang bersih tapi belum lengkap tetap kode 1, bukan aman. |
| 2 | Berkas/pilihan/flag tidak valid: berkas tidak ditemukan, format salah, kode/kelas tak dikenal atau duplikat, `--maks` di luar 1–50, `--larang` formatnya salah, `--pilih` kosong. Pesan galatnya berbahasa Indonesia. |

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
3. Lalu **hari kuliah paling sedikit** — jadwal terkumpul di hari yang
   lebih sedikit lebih disukai.
4. Terakhir urutan kelas menurut katalog, supaya hasilnya stabil.

Pencarian juga dibatasi jumlah langkahnya; bila batas itu tercapai
pada katalog yang sangat besar/rumit, hasilnya ditandai **terpotong**
secara jujur (di keluaran teks maupun field `terpotong` pada JSON) —
solusi yang ditampilkan tetap sah dan bebas bentrok, hanya mungkin
bukan yang peringkatnya paling atas.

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

## Batasan jujur (Day-2)

- **Preferensi waktu dan skor belum ada.** Peringkat solusi Day-2
  hanya berdasarkan SKS/jumlah pilihan terambil dan hari kuliah
  paling sedikit (lihat *Cara peringkat solusi bekerja*). Menghindari
  kuliah pagi, Jumat siang, hari tertentu, jeda antarkelas, atau hari
  kosong — beserta skor solusinya — adalah pekerjaan Day-3. Untuk
  sekarang, waktu yang benar-benar tidak boleh dipakai bisa dinyatakan
  lewat `--larang`.
- **Ekspor belum ada.** Hasil `cari`/`cek` baru bisa ditampilkan sebagai
  teks atau JSON; ekspor CSV/Markdown menyusul Day-3 dan ekspor ICS
  kalender Day-4.
- **Data jadwal harus diisi sendiri** dari pengumuman kampus ke berkas
  JSON/CSV. SusunJadwal tidak mengambil data dari sistem akademik mana
  pun, tidak memeriksa kuota kelas, prasyarat, atau bentrok ruang antar
  mahasiswa — hanya jadwalmu sendiri.
- Satu berkas = satu rencana semester, paling banyak 100 mata kuliah.

## Menjalankan test

```bash
python3 -m unittest discover -s tests -v
```

69 test (parser JSON/CSV, model, analisis, solver, CLI `cek`/`cari`,
termasuk regresi audit pagi dan sore 21 Desember serta audit pagi
22 Desember) — semuanya lolos di versi 0.1.0.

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

## Roadmap

- **Day-3** — preferensi waktu (hindari pagi/Jumat siang/hari tertentu,
  jeda antarkelas, hari kosong) + skor solusi + ekspor CSV/Markdown.
- **Day-4** — ekspor ICS kalender + dokumentasi final v0.2.0.

## Lisensi

MIT.
