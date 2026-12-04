# Dataset Card — Synthetic Queries v2 (PyJourney)

## Identitas

| Item | Nilai |
|---|---|
| Nama dataset | `synthetic_queries_v2` |
| Jumlah query | **620** |
| Label | **31 section** (komposit `chapter_slug::section_id`) |
| Bahasa | Indonesia |
| Metode | **LLM-assisted synthetic query generation** |
| Model generator | `nemotron-3-ultra-550b-a55b:free` |
| Endpoint | `https://crowllm.com/v1/chat/completions` |
| Tanggal generate | 2026-12-03T12:41:18+00:00 |
| Seed split | `42` |
| Sumber materi | `projek3/frontend/content/corpus` (5 bab, 31 section) |

> **Catatan metodologis:** dataset ini **bukan** output pipeline GPL. GPL adalah *related work* dan hanya dipakai sebagai pembanding konseptual. Query di sini dihasilkan oleh LLM, lalu divalidasi dan dilabeli memakai struktur kurikulum.

## Tujuan

Melatih model *sentence embedding* agar dapat memetakan pertanyaan siswa ke section materi yang tepat, sehingga bot pemandu dapat memberikan URL remediasi `/home/materi/<bab>/<section>`.

## Skema label

| Field | Deskripsi |
|---|---|
| `query` | Pertanyaan siswa sintetis |
| `category` | `formal`, `santai`, `error-based`, `confusion`, `perbandingan` |
| `chapter_slug` | Slug bab |
| `section_id` | ID section di frontend |
| `label` | `chapter_slug::section_id` (unik) |
| `url` | URL materi tujuan |
| `split` | `train`, `val`, atau `test` |

## Distribusi

### Per kategori

| Kategori | Jumlah |
|---|---:|
| `formal` | 124 |
| `santai` | 124 |
| `error-based` | 124 |
| `confusion` | 124 |
| `perbandingan` | 124 |

### Per split

| Split | Jumlah |
|---|---:|
| `train` | 496 |
| `val` | 62 |
| `test` | 62 |

## Strategi split

Stratified per section: **16 train / 2 val / 2 test**. Test set sintetis dan **wajib diverifikasi manusia** sebelum dipakai sebagai klaim evaluasi final.

## Prompt generation (contoh)

```text
Kamu adalah generator dataset pertanyaan siswa berbahasa Indonesia untuk sistem temu kembali materi Python.

TUGAS
Buat tepat 5 pertanyaan siswa tentang section materi di bawah ini.
Semua pertanyaan HARUS kategori "confusion": siswa bingung dengan konsep, langkah, atau istilah tertentu dan merasa belum paham.

KONTEKS MATERI
Section: Bilangan
Bab 1: Variabel & Tipe Data
Poin kunci: Variabel adalah nama yang merujuk ke sebuah objek; tipe mengikuti nilainya.; Gunakan type() untuk memeriksa tipe dan int(), float(), str() untuk konversi.; Operator // adalah floor division, % menghasilkan sisa bagi, dan ** adalah perpangkatan.; Nilai seperti 0, 0.0, '', [], {}, dan None dianggap falsy.
Tujuan bab: Membuat variabel dan memahami bahwa Python tidak memerlukan deklarasi tipe.; Mengenali tipe data dasar: int, float, str, dan bool.; Melakukan operasi aritmetika, perbandingan, dan operasi boolean.; Memahami konsep truth value serta konversi tipe dasar.
Ringkasan bab: Mulai dari cara Python mengevaluasi ekspresi, memberi nama pada nilai, lalu berkenalan dengan angka, teks, boolean, dan perbandingan.
Materi: Interpreter bertindak seperti kalkulator sederhana: kamu bisa mengetikkan ekspresi dan ia akan menuliskan nilainya. Sintaks ekspresi sangat lugas: operator `+`, `-`, `*`, dan `/` bisa dipakai untuk melakukan aritmetika; tanda kurung (`()`) bisa dipakai untuk pengelompokan. Sebagai contoh:

Bilangan bulat (misalnya `2`, `4`, `20`) bertipe `int`, sedangkan bilangan dengan bagian pecahan (misalnya `5.0`, `1.6`) bertipe `float`. Kita akan melihat lebih banyak tentang tipe numerik nanti di tutorial.

Pembagian (`/`) selalu mengembalikan float. Untuk melakukan floor division dan mendapatkan hasil bilangan bulat, kamu bisa memakai operator `//`; untuk menghitung sisa bagi, kamu bisa memakai `%`:

Dengan Python, kamu bisa memakai operator `**` untuk menghitung pangkat:

Tanda sama dengan (`=`) dipakai untuk menugaskan nilai ke sebuah variabel. Setelahnya, tidak ada hasil yang ditampilkan sebelum prompt interaktif berikutnya:

Jika sebuah variabel belum 'didefinisikan' (belum diberi nilai), mencoba memakainya akan menghasilkan kesalahan:

Dukungan floating point tersedia penuh; operator dengan operan bertipe campuran mengonversi operan bilangan bulat menjadi floating point:

Dalam mode interaktif, ekspresi terakhir yang dicetak ditugaskan ke variabel `_`. Artinya, saat kamu memakai Python sebagai kalkulator meja, melanjutkan perhitungan menjadi sedikit lebih mudah, misalnya:

Variabel ini sebaiknya dianggap hanya-baca oleh pengguna. Jangan secara eksplisit menugaskan nilai kepadanya — kamu akan membuat variabel lokal independen dengan nama yang sama yang menutupi variabel bawaan dengan perilaku magisnya.

Selain `int` dan `float`, Python mendukung tipe bilangan lain, seperti `Decimal` dan `Fraction`. Python juga mendukung bilangan kompleks secara bawaan, dan memakai akhiran `j` atau `J` untuk menandakan bagian imajiner (misalnya `3+5j`).
Contoh kode (konteks, jangan disalin ke pertanyaan):
angka_pertama = 2
angka_kedua = 2
hasil = angka_pertama + angka_kedua
print(hasil)

angka_pertama = 50
angka_kedua = 5
faktor = 6
hasil = angka_pertama - angka_kedua * faktor
print(hasil)

hasil = (angka_pertama - angka_kedua * faktor) / 4
print(hasil)

angka_pertama = 8
angka_kedua = 5
hasil = angka_pertama / angka_kedua  # pembagian menghasilkan bilangan pecahan
print(hasil)

angka_pertama = 17
angka_kedua = 3

hasil = angka_pertama / angka_kedua  # pembagian biasa menghasilkan bilangan pecahan
print(hasil)

hasil = angka_pertama // angka_kedua  # pembagian bulat membuang bagian pecahan
print(hasil)

sisa = angka_pertama % angka_kedua  # operator % menghasilkan sisa pembagian
print(sisa)

hasil = (angka_pertama // angka_kedua) * 3 + sisa  # hasil bagi bulat * pembagi + sisa
print(hasil)

ATURAN
1. Gunakan bahasa Indonesia. Boleh formal atau santai sesuai kategori.
2. Jangan menulis kode, tanda kurung kurawal, backtick, atau markdown.
3. Jangan memberi jawaban. Hanya pertanyaan.
4. Panjang 5-25 kata per pertanyaan.
5. Jangan menyalin judul section mentah-mentah.
6. Setiap pertanyaan harus bisa dijawab dari materi di atas.
7. Gunakan kata-kata siswa, bukan istilah internal dataset.
8. Variasikan pembuka dan susunan kalimat. Jangan monoton.
9. Jangan mengulang pertanyaan yang sudah ada.
10. Jangan menyebut nama variabel contoh seperti foo, bar, atau baz. Fokus pada konsep, bukan potongan kode.

CONTOH GAYA (jangan disalin persis)
- aku bingung bedanya if sama elif itu apa ya?

FORMAT OUTPUT
Balas HANYA JSON valid, tanpa penjelasan dan tanpa markdown:
{"queries":[{"query":"...","category":"confusion"}]}
```

## Validasi otomatis

- JSON valid dan field `query` + `category` lengkap.
- 4 query per kategori per section (20 per section).
- Tidak ada duplikat persis maupun setelah normalisasi.
- Panjang 4–30 kata, tanpa sintaks kode/markdown.
- Heuristik bahasa Indonesia (minimal satu penanda leksikal).
- Label section valid dan URL terbentuk.

## Limitasi

1. Query bersifat sintetis, bukan pertanyaan manusia asli.
2. Model generator dapat menghasilkan pola bahasa yang berulang.
3. Test set sintetis cenderung lebih mudah daripada pertanyaan manusia.
4. Beberapa section memiliki prosa sangat pendek, sehingga konteks prompt banyak dibantu deskripsi bab dan contoh kode.
5. Ada section yang isinya mirip (`if-statements` vs `the-if-statement`, `lists` vs `more-on-lists`, `comparisons` di dua bab). Ini dilaporkan sebagai confusion pair dan dipakai sebagai hard negative.

## Reproduksibilitas

- Notebook: `notebooks/01_generate_synthetic_queries.ipynb`
- Cache respons mentah: `dataset_v2/raw/`
- Dependency: `requirements.txt`
- Seed split: `42`

## Lisensi & penggunaan

Dataset ini dibuat untuk keperluan akademik (skripsi). Materi sumber diadaptasi dari dokumentasi Python; cantumkan sumber dokumentasi asli dan jangan mengklaim dataset ini sebagai output GPL.

