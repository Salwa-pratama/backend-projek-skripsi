#!/usr/bin/env python3
"""Bangun dua notebook pipeline dataset v2 (nbformat)."""

from __future__ import annotations

from pathlib import Path

import nbformat as nbf

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK_DIR = ROOT / "notebooks"

KERNEL = {
    "kernelspec": {
        "display_name": "Python 3 (projek3/training_model)",
        "language": "python",
        "name": "projek3-training",
    },
    "language_info": {"name": "python", "version": "3.12"},
}


def build_notebook(cells):
    notebook = nbf.v4.new_notebook()
    notebook["metadata"] = KERNEL
    notebook["cells"] = [
        nbf.v4.new_markdown_cell(content)
        if kind == "markdown"
        else nbf.v4.new_code_cell(content)
        for kind, content in cells
    ]
    return notebook


NOTEBOOK_01 = [
    (
        "markdown",
        """# 01 — Generate Synthetic Queries v2 (LLM-Assisted)

**Proyek:** PyJourney — Asisten Belajar Sokratik Pemrograman Python  
**Tujuan notebook:** membangun dataset query sintetis **section-level** dari korpus baru
`projek3/frontend/content/corpus` (5 bab, 31 section, full Indonesia).

## Metode

Notebook ini menjalankan **LLM-assisted synthetic query generation**, bukan pipeline GPL:

1. Setiap section diubah menjadi *section card* (judul, konteks bab, tujuan, poin kunci, prosa, contoh kode).
2. LLM diminta membuat **5 query per kategori** untuk setiap section.
3. Query divalidasi (JSON, bahasa Indonesia, panjang, tanpa kode, tidak duplikat).
4. Dipilih **4 query per kategori** → **20 query/section** → **620 query**.
5. Split stratified **16 train / 2 val / 2 test** per section.
6. Output: CSV/JSON, dataset card, audit report, dan grafik.

> GPL adalah *related work* dan hanya dipakai sebagai pembanding konseptual.
> Dataset ini **tidak** diklaim sebagai output GPL.

## Kategori query

`formal`, `santai`, `error-based`, `confusion`, `perbandingan`.

> Implementasi fungsi ada di `pipeline/corpus.py` dan `pipeline/generate.py`.
> Notebook ini menjalankan pipeline dan menampilkan output untuk analisis laporan.
""",
    ),
    (
        "code",
        """import sys
import json
from pathlib import Path

import pandas as pd

ROOT = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
sys.path.insert(0, str(ROOT))

from pipeline.corpus import CATEGORIES, build_section_cards, load_env, mask_secret
from pipeline.generate import run_generation

ENV = load_env(ROOT / ".env")
print("ROOT          :", ROOT)
print("Model LLM     :", ENV.get("MODEL_NAME"))
print("API key       :", mask_secret(ENV.get("NEMOTRON_API", "")))
print("Kategori      :", CATEGORIES)
print("Jumlah section:", len(build_section_cards()))""",
    ),
    (
        "markdown",
        """## 1. Section card

Section card adalah representasi section yang dipakai sebagai konteks prompt sekaligus
dokumen positif saat retrieval. Karena beberapa section prosanya sangat pendek, card
menggabungkan konteks bab (`description`, `objectives`, `keyPoints`) dan ringkasan kode.""",
    ),
    (
        "code",
        """cards = build_section_cards()
card_table = pd.DataFrame([
    {
        "chapter": card["chapter_slug"],
        "section_id": card["section_id"],
        "section_title": card["section_title"],
        "url": card["section_url"],
        "blok": card["block_count"],
        "kata_prosa": len(card["prose"].split()),
        "kata_kode": len(card["code_summary"].split()),
    }
    for card in cards
])
display(card_table)""",
    ),
    (
        "markdown",
        """## 2. Contoh section card dan prompt

Prompt dibuat per kategori agar distribusi 4 query/kategori/section konsisten.
Model diminta membalas JSON valid tanpa markdown.""",
    ),
    (
        "code",
        """from pipeline.generate import build_category_prompt

example = next(card for card in cards if card["label"] == "percabangan::boolean-operations")
print("=== SECTION CARD ===")
print(example["card_text"][:1800])
print("\\n=== PROMPT (kategori: confusion) ===")
print(build_category_prompt(example, "confusion", 5, set())[:2400])""",
    ),
    (
        "markdown",
        """## 3. Generate 620 query

- **31 section × 5 kategori = 155 panggilan API** (satu call per kategori).
- Setiap call meminta 5 query; dipilih 4 terbaik per kategori.
- Respons mentah, prompt, model, dan timestamp disimpan di `dataset_v2/raw/` sebagai cache.
- `FORCE_REGENERATE = False` berarti rerun memakai cache (hemat token dan reproducible).
- Validasi: JSON valid, 4–30 kata, bahasa Indonesia, tanpa sintaks kode, tidak duplikat.

Jalankan cell di bawah. Proses ini bisa memakan waktu beberapa menit tergantung API.""",
    ),
    (
        "code",
        """FORCE_REGENERATE = False
MAX_WORKERS = 1
SEED = 42

result = run_generation(
    root=ROOT,
    force=FORCE_REGENERATE,
    max_workers=MAX_WORKERS,
    seed=SEED,
)
print(json.dumps(result["stats"], indent=2, ensure_ascii=False))""",
    ),
    (
        "markdown",
        """## 4. Validasi dataset

Pemeriksaan utama: total 620, 31 section, 20 query/section, 4 query/kategori/section,
tidak ada duplikat, semua label punya URL, dan split terisi.""",
    ),
    (
        "code",
        """import re

df = pd.read_csv(ROOT / "dataset_v2/synthetic_queries_v2.csv")
print("Shape:", df.shape)
display(df.head(10))

def normalize(text):
    return re.sub(r"[^a-z0-9]+", " ", str(text).lower()).strip()

df["norm"] = df["query"].map(normalize)
checks = {
    "total 620 query": len(df) == 620,
    "31 section": df["label"].nunique() == 31,
    "20 query per section": bool((df.groupby("label").size() == 20).all()),
    "4 query per kategori/section": bool((df.groupby(["label", "category"]).size() == 4).all()),
    "tidak ada duplikat": int(df["norm"].duplicated().sum()) == 0,
    "semua punya URL": bool(df["url"].notna().all()),
    "split lengkap": set(df["split"]) == {"train", "val", "test"},
}
display(pd.DataFrame(checks.items(), columns=["Pemeriksaan", "Hasil"]))""",
    ),
    (
        "code",
        """display(df.groupby(["label", "category"]).size().unstack(fill_value=0))
print("Statistik query per section:")
display(df.groupby("label").size().describe().to_frame("jumlah"))""",
    ),
    (
        "markdown",
        """## 5. Split dataset

Split stratified per section dan category-aware:
**16 train / 2 val / 2 test** untuk setiap section (496 / 62 / 62).""",
    ),
    (
        "code",
        """display(df.groupby(["split", "category"]).size().unstack(fill_value=0))
display(df.groupby("split").size().to_frame("jumlah"))""",
    ),
    (
        "markdown",
        """## 6. Contoh query per kategori""",
    ),
    (
        "code",
        """for category in CATEGORIES:
    print(f"\\n### {category}")
    subset = df[df["category"] == category].sample(3, random_state=SEED)
    for query in subset["query"]:
        print("-", query)""",
    ),
    (
        "markdown",
        """## 7. Grafik distribusi""",
    ),
    (
        "code",
        """from IPython.display import Image, display as display_image

for name in [
    "distribusi_section_kategori.png",
    "distribusi_kategori.png",
    "distribusi_panjang_query.png",
    "distribusi_split.png",
]:
    path = ROOT / "dataset_v2/figures" / name
    print(name)
    display_image(Image(filename=str(path)))""",
    ),
    (
        "markdown",
        """## 8. Dataset card

Dataset card memuat provenance, prompt, skema label, validasi, limitasi, dan catatan
bahwa dataset ini bukan output GPL.""",
    ),
    (
        "code",
        """print((ROOT / "dataset_v2/dataset_card.md").read_text(encoding="utf-8")[:5000])""",
    ),
    (
        "markdown",
        """## 9. Catatan untuk laporan

- Dataset: **620 query sintetis**, 31 section, 5 kategori.
- Metode: **LLM-assisted synthetic query generation**.
- Model generator: tercatat di `dataset_v2/generation_stats.json`.
- Test set masih sintetis → **wajib diverifikasi manusia** sebelum klaim evaluasi final.
- Section yang mirip (`if-statements` vs `the-if-statement`, `lists` vs `more-on-lists`,
  `comparisons` di dua bab) dilaporkan sebagai *confusion pair* dan dipakai sebagai hard
  negative di notebook 02.
""",
    ),
]


NOTEBOOK_02 = [
    (
        "markdown",
        """# 02 — Fine-Tuning & Evaluasi SBERT (Section-Level)

**Proyek:** PyJourney — Asisten Belajar Sokratik Pemrograman Python  
**Tujuan notebook:** fine-tune dan evaluasi model *sentence embedding* untuk memetakan
pertanyaan siswa ke **section materi** yang tepat.

## Desain eksperimen

| Komponen | Nilai |
|---|---|
| Base model | `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` |
| Loss | `MultipleNegativesRankingLoss` (MNRL) |
| Input | triplet `(query, section card positif, section card hard negative)` |
| Hard negative | section mirip (`CONFUSABLE_PAIRS`), lalu sibling bab, lalu acak |
| Epoch | 5 |
| Batch size | 32 |
| Learning rate | 2e-5 |
| Split | 496 train / 62 val / 62 test |

## Metrik

- **Section-level:** Top-1, Top-3, Top-5, MRR.
- **Chapter-level:** Top-1, Top-3, Top-5, MRR (pembanding eksperimen lama).
- **Analisis:** per bab, per kategori, confusion matrix, dan contoh error.

> Implementasi fine-tuning dan evaluasi ada di `pipeline/train.py`.
> Notebook ini menjalankan eksperimen dan menampilkan hasil untuk analisis laporan.
""",
    ),
    (
        "code",
        """import sys
import json
from pathlib import Path

import pandas as pd

ROOT = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
sys.path.insert(0, str(ROOT))

from pipeline.corpus import CATEGORIES, build_section_cards
from pipeline.train import DEFAULT_BASE_MODEL, run_training

train_df = pd.read_csv(ROOT / "dataset_v2/train.csv")
val_df = pd.read_csv(ROOT / "dataset_v2/val.csv")
test_df = pd.read_csv(ROOT / "dataset_v2/test.csv")
cards = build_section_cards()

print("Base model     :", DEFAULT_BASE_MODEL)
print("Train/Val/Test :", len(train_df), len(val_df), len(test_df))
print("Section        :", test_df["label"].nunique())
print("Kategori       :", CATEGORIES)
display(test_df.groupby(["label", "category"]).size().unstack(fill_value=0).head())""",
    ),
    (
        "markdown",
        """## 1. Training

`RETRAIN = True` akan melatih ulang dari base model. Set `False` untuk memuat model
yang sudah tersimpan di `output_artifacts/finetuned_sbert/`.

Evaluator kustom menghitung Top-1 section-level pada validation set setiap epoch,
lalu `save_best_model=True` menyimpan checkpoint terbaik.""",
    ),
    (
        "code",
        """RETRAIN = True
EPOCHS = 5
BATCH_SIZE = 32
LEARNING_RATE = 2e-5
SEED = 42

result = run_training(
    root=ROOT,
    base_model=DEFAULT_BASE_MODEL,
    retrain=RETRAIN,
    epochs=EPOCHS,
    batch_size=BATCH_SIZE,
    learning_rate=LEARNING_RATE,
    seed=SEED,
)""",
    ),
    (
        "markdown",
        """## 2. Perbandingan baseline vs fine-tuned (test set)""",
    ),
    (
        "code",
        """rows = []
for name in ("baseline", "finetuned"):
    section = result[name]["section"]
    chapter = result[name]["chapter"]
    rows.append({
        "model": name,
        "Top-1 section": section["top1"],
        "Top-3 section": section["top3"],
        "Top-5 section": section["top5"],
        "MRR section": section["mrr"],
        "Top-1 chapter": chapter["top1"],
        "Top-3 chapter": chapter["top3"],
        "Top-5 chapter": chapter["top5"],
        "MRR chapter": chapter["mrr"],
    })

metrics_df = pd.DataFrame(rows).set_index("model").T
delta = (metrics_df["finetuned"] - metrics_df["baseline"]).rename("delta")
display(pd.concat([metrics_df.round(4), delta.round(4)], axis=1))""",
    ),
    (
        "markdown",
        """## 3. Analisis per bab""",
    ),
    (
        "code",
        """chapter_rows = []
for chapter in sorted(set(result["baseline"]["per_chapter"]) | set(result["finetuned"]["per_chapter"])):
    baseline = result["baseline"]["per_chapter"].get(chapter, {})
    finetuned = result["finetuned"]["per_chapter"].get(chapter, {})
    chapter_rows.append({
        "chapter": chapter,
        "baseline Top-1": baseline.get("top1", 0),
        "finetuned Top-1": finetuned.get("top1", 0),
        "delta": finetuned.get("top1", 0) - baseline.get("top1", 0),
        "n": finetuned.get("n", baseline.get("n", 0)),
    })
display(pd.DataFrame(chapter_rows).round(4))""",
    ),
    (
        "markdown",
        """## 4. Analisis per kategori query""",
    ),
    (
        "code",
        """category_rows = []
for category in CATEGORIES:
    baseline = result["baseline"]["per_category"].get(category, {})
    finetuned = result["finetuned"]["per_category"].get(category, {})
    category_rows.append({
        "category": category,
        "baseline Top-1": baseline.get("top1", 0),
        "finetuned Top-1": finetuned.get("top1", 0),
        "delta": finetuned.get("top1", 0) - baseline.get("top1", 0),
        "n": finetuned.get("n", baseline.get("n", 0)),
    })
display(pd.DataFrame(category_rows).round(4))""",
    ),
    (
        "markdown",
        """## 5. Riwayat validasi per epoch""",
    ),
    (
        "code",
        """history = pd.DataFrame(result["training_history"])
if history.empty:
    print("Model dimuat dari artefak; tidak ada history training baru.")
else:
    display(history.round(4))""",
    ),
    (
        "markdown",
        """## 6. Error analysis (test set)

`rank = 1` berarti prediksi section benar. Baris dengan `rank > 1` adalah kesalahan
Top-1 yang perlu dianalisis — terutama apakah model tertukar dengan section yang mirip.""",
    ),
    (
        "code",
        """pred = pd.read_csv(ROOT / "output_artifacts/predictions_test.csv")
display(pred.head(10))

wrong = pred[pred["rank"] > 1].sort_values("rank")
print(f"Salah Top-1: {len(wrong)} / {len(pred)}")
display(wrong[["query", "category", "true_label", "pred_label", "rank"]].head(20))""",
    ),
    (
        "markdown",
        """## 7. Grafik evaluasi""",
    ),
    (
        "code",
        """from IPython.display import Image, display as display_image

for name in [
    "perbandingan_metrik_section.png",
    "top1_per_chapter.png",
    "top1_per_category.png",
    "confusion_matrix_section.png",
]:
    path = ROOT / "output_artifacts/figures" / name
    print(name)
    display_image(Image(filename=str(path)))""",
    ),
    (
        "markdown",
        """## 8. Artefak tersimpan

Semua artefak berada di `projek3/training_model/output_artifacts/`:

- `finetuned_sbert/` — model siap pakai.
- `corpus_metadata_v2.json` — metadata section + URL.
- `corpus_embeddings_baseline.npy` dan `corpus_embeddings_finetuned.npy`.
- `metrics.json` — konfigurasi + seluruh metrik.
- `predictions_test.csv` — prediksi per query test.
- `figures/` — grafik untuk laporan.""",
    ),
    (
        "code",
        """for path in sorted((ROOT / "output_artifacts").rglob("*")):
    if path.is_file():
        print(path.relative_to(ROOT), f"({path.stat().st_size / 1024:.1f} KB)")""",
    ),
    (
        "markdown",
        """## 9. Interpretasi dan catatan laporan

- Bandingkan **section-level** dan **chapter-level**; section-level lebih relevan karena
  bot harus memberi URL section yang tepat.
- Jika Top-1 naik tetapi Top-3/MRR juga naik, fine-tuning memperbaiki peringkat secara
  keseluruhan, bukan hanya menebak satu kasus.
- Periksa confusion matrix: kesalahan yang dominan biasanya berasal dari section yang
  isinya mirip (`if-statements` vs `the-if-statement`, `lists` vs `more-on-lists`).
- Test set masih sintetis. Untuk klaim final di skripsi, verifikasi manual 62 query test
  atau tambahkan test set manusia yang benar-benar *unseen*.
- Jangan menyebut eksperimen ini sebagai GPL. Ini **LLM-assisted synthetic query
  generation + MNRL**, dengan GPL sebagai related work.
""",
    ),
]


def main() -> int:
    NOTEBOOK_DIR.mkdir(parents=True, exist_ok=True)
    path_01 = NOTEBOOK_DIR / "01_generate_synthetic_queries.ipynb"
    path_02 = NOTEBOOK_DIR / "02_finetune_and_evaluate.ipynb"
    nbf.write(build_notebook(NOTEBOOK_01), path_01)
    nbf.write(build_notebook(NOTEBOOK_02), path_02)
    print("Ditulis:", path_01)
    print("Ditulis:", path_02)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
