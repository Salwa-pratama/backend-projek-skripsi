# Audit Report — Synthetic Queries v2

- Total query: **620**
- Total section: **31**
- Total kategori: **5**
- Duplikat setelah normalisasi: **0**
- Seed split: `42`

## Validasi

| Pemeriksaan | Hasil |
|---|---|
| 20 query per section | ✅ |
| 4 query per kategori per section | ✅ |
| Tidak ada duplikat | ✅ |
| Semua label punya URL | ✅ |
| Split train/val/test terisi | ✅ |
| Total 620 query | ✅ |

## Distribusi kategori

| Kategori | Jumlah |
|---|---:|
| `formal` | 124 |
| `santai` | 124 |
| `error-based` | 124 |
| `confusion` | 124 |
| `perbandingan` | 124 |

## Distribusi split

| Split | Jumlah |
|---|---:|
| `train` | 496 |
| `val` | 62 |
| `test` | 62 |

## Statistik panjang query

- Min: 5 kata
- Median: 9 kata
- Maks: 17 kata
- Rata-rata: 8.85 kata

## Distribusi per section

| Bab | Section | formal | santai | error-based | confusion | perbandingan | Total |
|---|---|---:|---:|---:|---:|---:|---:|
| `fungsi` | `defining-functions` | 4 | 4 | 4 | 4 | 4 | 20 |
| `fungsi` | `function-definitions` | 4 | 4 | 4 | 4 | 4 | 20 |
| `fungsi` | `more-on-defining-functions` | 4 | 4 | 4 | 4 | 4 | 20 |
| `list-dan-dictionary` | `common-sequence-operations` | 4 | 4 | 4 | 4 | 4 | 20 |
| `list-dan-dictionary` | `dictionaries` | 4 | 4 | 4 | 4 | 4 | 20 |
| `list-dan-dictionary` | `lists` | 4 | 4 | 4 | 4 | 4 | 20 |
| `list-dan-dictionary` | `looping-techniques` | 4 | 4 | 4 | 4 | 4 | 20 |
| `list-dan-dictionary` | `mapping-types-dict` | 4 | 4 | 4 | 4 | 4 | 20 |
| `list-dan-dictionary` | `more-on-lists` | 4 | 4 | 4 | 4 | 4 | 20 |
| `list-dan-dictionary` | `mutable-sequence-types` | 4 | 4 | 4 | 4 | 4 | 20 |
| `list-dan-dictionary` | `the-del-statement` | 4 | 4 | 4 | 4 | 4 | 20 |
| `percabangan` | `boolean-operations` | 4 | 4 | 4 | 4 | 4 | 20 |
| `percabangan` | `comparisons` | 4 | 4 | 4 | 4 | 4 | 20 |
| `percabangan` | `conditional-expressions` | 4 | 4 | 4 | 4 | 4 | 20 |
| `percabangan` | `if-statements` | 4 | 4 | 4 | 4 | 4 | 20 |
| `percabangan` | `pass-statements` | 4 | 4 | 4 | 4 | 4 | 20 |
| `percabangan` | `the-if-statement` | 4 | 4 | 4 | 4 | 4 | 20 |
| `perulangan` | `break-and-continue-statements` | 4 | 4 | 4 | 4 | 4 | 20 |
| `perulangan` | `else-clauses-on-loops` | 4 | 4 | 4 | 4 | 4 | 20 |
| `perulangan` | `first-steps-towards-programming` | 4 | 4 | 4 | 4 | 4 | 20 |
| `perulangan` | `for-statements` | 4 | 4 | 4 | 4 | 4 | 20 |
| `perulangan` | `the-for-statement` | 4 | 4 | 4 | 4 | 4 | 20 |
| `perulangan` | `the-range-function` | 4 | 4 | 4 | 4 | 4 | 20 |
| `perulangan` | `the-while-statement` | 4 | 4 | 4 | 4 | 4 | 20 |
| `variabel-dan-tipe-data` | `boolean-operations-and-or-not` | 4 | 4 | 4 | 4 | 4 | 20 |
| `variabel-dan-tipe-data` | `boolean-type-bool` | 4 | 4 | 4 | 4 | 4 | 20 |
| `variabel-dan-tipe-data` | `comparisons` | 4 | 4 | 4 | 4 | 4 | 20 |
| `variabel-dan-tipe-data` | `numbers` | 4 | 4 | 4 | 4 | 4 | 20 |
| `variabel-dan-tipe-data` | `numeric-types-int-float-complex` | 4 | 4 | 4 | 4 | 4 | 20 |
| `variabel-dan-tipe-data` | `text` | 4 | 4 | 4 | 4 | 4 | 20 |
| `variabel-dan-tipe-data` | `truth-value-testing` | 4 | 4 | 4 | 4 | 4 | 20 |

## Section rawan tertukar (confusion pairs)

| Section A | Section B |
|---|---|
| `percabangan::if-statements` | `percabangan::the-if-statement` |
| `perulangan::for-statements` | `perulangan::the-for-statement` |
| `list-dan-dictionary::lists` | `list-dan-dictionary::more-on-lists` |
| `percabangan::comparisons` | `variabel-dan-tipe-data::comparisons` |
| `percabangan::boolean-operations` | `variabel-dan-tipe-data::boolean-operations-and-or-not` |

## Statistik pemanggilan API

- Total panggilan tercatat: **58**
- Panggilan sukses: **58**
- Panggilan gagal: **0**
- Section dengan warning: **0**

## Duplikat yang dibuang

| Query | Section asal | Duplikat dari |
|---|---|---|
| Saya bingung, kapan harus pakai for dan kapan pakai while? | `perulangan::the-for-statement` | `perulangan::first-steps-towards-programming` |
| Apa yang terjadi jika positional argument diletakkan setelah keyword argument? | `fungsi::more-on-defining-functions` | `fungsi::defining-functions` |

## Kesimpulan

Dataset memenuhi target 31 section × 20 query = 620 query, dengan 4 query per kategori per section. Dataset siap dipakai untuk fine-tuning dan evaluasi section-level. Karena test set masih sintetis, verifikasi manusia tetap diperlukan sebelum klaim evaluasi final.

