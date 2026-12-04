# PyJourney — Training Model (Dataset v2)

Folder ini berisi pipeline **LLM-assisted synthetic query generation** dan
**fine-tuning Sentence-Transformers** untuk bot pemandu belajar Sokratik PyJourney.

> **Penting:** dataset di sini **bukan** output pipeline GPL. GPL adalah *related work*
> dan hanya dipakai sebagai pembanding konseptual. Metode yang benar-benar dijalankan:
> query sintetis dihasilkan LLM, divalidasi, dilabeli memakai struktur kurikulum, lalu
> dipakai untuk fine-tuning SBERT dengan `MultipleNegativesRankingLoss`.

## Sumber materi

- Korpus: `projek3/frontend/content/corpus`
- 5 bab, **31 section**, full bahasa Indonesia.
- Setiap section dipetakan ke URL `/home/materi/<chapter_slug>/<section_id>`.

## Struktur folder

```
training_model/
├── .env                      # NEMOTRON_API + MODEL_NAME (jangan di-commit)
├── .venv/                    # environment Python 3.12
├── requirements.txt
├── README.md
├── catatan_curl.tct
├── pipeline/
│   ├── corpus.py             # loader korpus + section card + confusable pairs
│   ├── generate.py           # prompt, API call, cache, validasi, split, export
│   └── train.py              # fine-tuning, evaluasi, artefak
├── notebooks/
│   ├── 01_generate_synthetic_queries.ipynb
│   └── 02_finetune_and_evaluate.ipynb
├── scripts/
│   ├── run_generate.py
│   ├── run_train.py
│   └── build_notebooks.py
├── dataset_v2/
│   ├── raw/                  # cache respons mentah LLM per section
│   ├── synthetic_queries_v2.csv
│   ├── synthetic_queries_v2.json
│   ├── train.csv / val.csv / test.csv
│   ├── dataset_card.md
│   ├── audit_report.md
│   ├── generation_stats.json
│   └── figures/
└── output_artifacts/
    ├── finetuned_sbert/      # model siap pakai
    ├── corpus_metadata_v2.json
    ├── corpus_embeddings_baseline.npy
    ├── corpus_embeddings_finetuned.npy
    ├── metrics.json
    ├── predictions_test.csv
    └── figures/
```

## Setup

```bash
cd projek3/training_model
source .venv/bin/activate
python -m pip install -r requirements.txt
```

`.env` minimal:

```env
NEMOTRON_API=isi_api_key
MODEL_NAME=nvidia/nemotron-3-ultra-550b-a55b:free
# opsional
# LLM_BASE_URL=https://crowllm.com/v1/chat/completions
```

## Menjalankan pipeline

### Lewat notebook (untuk analisis laporan)

```bash
source .venv/bin/activate
jupyter nbconvert --to notebook --execute --inplace \
  --ExecutePreprocessor.timeout=7200 \
  notebooks/01_generate_synthetic_queries.ipynb
jupyter nbconvert --to notebook --execute --inplace \
  --ExecutePreprocessor.timeout=7200 \
  notebooks/02_finetune_and_evaluate.ipynb
```

### Lewat CLI

```bash
source .venv/bin/activate
python scripts/run_generate.py            # generate + validasi + export
python scripts/run_generate.py --force    # abaikan cache
python scripts/run_train.py               # fine-tune + evaluasi + simpan model
python scripts/run_train.py --no-retrain  # muat model yang sudah ada
```

## Desain dataset

| Item | Nilai |
|---|---|
| Jumlah section | 31 |
| Query per section | 20 (4 per kategori) |
| Total query | **620** |
| Kategori | `formal`, `santai`, `error-based`, `confusion`, `perbandingan` |
| Label | `chapter_slug::section_id` (komposit) |
| Split | 16 train / 2 val / 2 test per section → **496 / 62 / 62** |

Label komposit dipakai karena `section_id` tidak unik lintas bab
(contoh: `comparisons` ada di `percabangan` dan `variabel-dan-tipe-data`).

### Section yang rawan tertukar

- `if-statements` vs `the-if-statement`
- `for-statements` vs `the-for-statement`
- `lists` vs `more-on-lists`
- `percabangan::comparisons` vs `variabel-dan-tipe-data::comparisons`
- `boolean-operations` vs `boolean-operations-and-or-not`

Pasangan ini dipakai sebagai **hard negative** saat training dan dilaporkan di
confusion matrix.

## Desain training

| Komponen | Nilai |
|---|---|
| Base model | `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` |
| Loss | `MultipleNegativesRankingLoss` |
| Input | triplet `(query, section card positif, section card hard negative)` |
| Epoch | 5 |
| Batch size | 32 |
| Learning rate | 2e-5 |
| Seed | 42 |
| Device | CPU (torch 2.6.0+cpu) |

Dokumen positif adalah **section card** (judul + konteks bab + tujuan + poin kunci +
prosa + ringkasan kode), bukan passage lepas. Ini penting agar model belajar
memetakan pertanyaan ke section yang tepat, bukan sekadar ke potongan teks.

## Metrik evaluasi

- **Section-level:** Top-1, Top-3, Top-5, MRR.
- **Chapter-level:** Top-1, Top-3, Top-5, MRR (pembanding eksperimen lama).
- **Analisis:** per bab, per kategori, confusion matrix, dan contoh error.

## Reproduksibilitas

- Semua respons mentah LLM disimpan di `dataset_v2/raw/` beserta prompt, model,
  timestamp, dan usage.
- Rerun tanpa `--force` akan memakai cache.
- Split memakai seed `42`.
- `dataset_v2/audit_report.md` mencatat validasi, distribusi, duplikat, dan warning.

## Catatan untuk skripsi

1. Sebut metode ini **LLM-assisted synthetic query generation**, bukan GPL.
2. Test set masih sintetis → verifikasi manual 62 query test sebelum klaim final.
3. Laporkan section-level, bukan hanya chapter-level, karena bot memberi URL section.
4. Jelaskan bahwa section card menggabungkan konteks bab untuk menutupi section
   dengan prosa pendek.
5. Cantumkan sumber dokumentasi Python dan batasan lisensi/penggunaan akademik.
