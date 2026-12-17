#!/usr/bin/env python3
"""
compare_retrieval.py — Bandingkan retriever pretrained vs fine-tuned TANPA LLM.

Fokus: mengisolasi efek fine-tuning SBERT terhadap ketepatan pemilihan section.
Qwen tidak dipanggil sama sekali, sehingga hasil bersifat deterministik dan
tidak terpengaruh sampling generatif (temperature, top_p, dsb).

Kedua model membaca input yang identik:
    output_artifacts/corpus_metadata_v2.json  (31 section card)
    max_seq_length = 256

Penggunaan:
    # 1. Satu query, rute dua model berdampingan
    python compare_retrieval.py "gimana sih cara kerja loop"
    python compare_retrieval.py "gimana sih cara kerja loop" --top-k 5

    # 2. Evaluasi batch di test set (62 query berlabel)
    python compare_retrieval.py --test
    python compare_retrieval.py --test dataset_v2/test.csv --export hasil.csv
    python compare_retrieval.py --test --markdown ringkasan.md

    # 3. Tabel statistik section card (apa yang "dilihat" model)
    python compare_retrieval.py --cards

Catatan:
    - Skor cosine BUKAN probabilitas/keyakinan. Bandingkan rank/label, bukan skor.
    - Baseline diambil dari cache HuggingFace; jalankan sekali dengan internet
      kalau cache belum ada.
    - Default split test tidak pernah dipakai saat training.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
ARTIFACTS = ROOT / "output_artifacts"
DEFAULT_BASELINE = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
DEFAULT_FINETUNED = ARTIFACTS / "finetuned_sbert"
DEFAULT_TEST = ROOT / "dataset_v2" / "test.csv"
MAX_SEQ_LENGTH = 256


# ---------------------------------------------------------------- utilitas ---


def _table(headers: list[str], rows: list[list[object]], left: list[bool] | None = None) -> str:
    """Tabel teks rata kolom tanpa dependency tambahan."""
    left = left or [False] * len(headers)
    data = [[str(cell) for cell in row] for row in rows]
    widths = []
    for index, header in enumerate(headers):
        widest = max((len(row[index]) for row in data), default=0)
        widths.append(max(len(str(header)), widest))
    gap = "  "

    def render(cells: list[str]) -> str:
        return gap.join(
            cell.ljust(widths[i]) if left[i] else cell.rjust(widths[i])
            for i, cell in enumerate(cells)
        )

    lines = [render([str(h) for h in headers]), gap.join("-" * w for w in widths)]
    lines += [render(row) for row in data]
    return "\n".join(lines)


def _markdown_table(headers: list[str], rows: list[list[object]]) -> str:
    lines = ["| " + " | ".join(map(str, headers)) + " |"]
    lines.append("|" + "|".join(["---"] * len(headers)) + "|")
    for row in rows:
        lines.append("| " + " | ".join(str(cell) for cell in row) + " |")
    return "\n".join(lines)


def _title(text: str) -> None:
    print(f"\n{text}")
    print("=" * len(text))


def load_documents() -> list[dict]:
    path = ARTIFACTS / "corpus_metadata_v2.json"
    if not path.exists():
        raise SystemExit(f"Metadata tidak ditemukan: {path}")
    with open(path, encoding="utf-8") as handle:
        documents = json.load(handle)
    print(f"Corpus: {len(documents)} section card dari {path.name}")
    return documents


def load_model(name: str | Path, role: str):
    from sentence_transformers import SentenceTransformer

    try:
        model = SentenceTransformer(str(name))
    except Exception as exc:  # pragma: no cover - pesan bantuan
        if role == "baseline":
            raise SystemExit(
                f"Gagal memuat model pretrained '{name}'.\n"
                "Model ini diunduh dari HuggingFace. Kalau sedang offline, pastikan cache ada di:\n"
                "  ~/.cache/huggingface/hub/models--sentence-transformers--"
                "paraphrase-multilingual-MiniLM-L12-v2\n"
                "Unduh sekali (butuh internet):\n"
                f"  .venv/bin/python -c \"from sentence_transformers import SentenceTransformer; "
                f"SentenceTransformer('{name}')\"\n"
                f"Error asli: {exc}"
            )
        raise
    # WAJIB sama dengan training; default model baseline adalah 128.
    model.max_seq_length = MAX_SEQ_LENGTH
    return model


def encode_scores(model, queries: list[str], documents: list[dict]) -> np.ndarray:
    doc_emb = model.encode(
        [doc["text"] for doc in documents],
        batch_size=64,
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=False,
    )
    query_emb = model.encode(
        queries,
        batch_size=64,
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=False,
    )
    return query_emb @ doc_emb.T


def top_k(scores: np.ndarray, documents: list[dict], k: int) -> list[dict]:
    order = np.argsort(-scores)[:k]
    return [
        {
            "label": documents[i]["label"],
            "section_title": documents[i]["section_title"],
            "chapter_title": documents[i]["chapter_title"],
            "url": documents[i]["url"],
            "score": float(scores[i]),
        }
        for i in order
    ]


def _metrics(ranks: np.ndarray) -> dict[str, float | int]:
    return {
        "top1": float((ranks <= 1).mean()),
        "top3": float((ranks <= 3).mean()),
        "top5": float((ranks <= 5).mean()),
        "mrr": float((1.0 / ranks).mean()),
        "n": int(len(ranks)),
    }


def _chapter_ranks(scores: np.ndarray, documents: list[dict], frame: pd.DataFrame) -> np.ndarray:
    names = sorted({doc["chapter_slug"] for doc in documents})
    index = {name: i for i, name in enumerate(names)}
    doc_chapter = np.array([index[doc["chapter_slug"]] for doc in documents])

    chapter_scores = np.full((scores.shape[0], len(names)), -np.inf, dtype=np.float32)
    for column in range(len(names)):
        chapter_scores[:, column] = scores[:, doc_chapter == column].max(axis=1)

    order = np.argsort(-chapter_scores, axis=1)
    ranked = np.array(names)[order]
    return np.array([
        int(np.where(ranked[i] == true)[0][0]) + 1
        for i, true in enumerate(frame["chapter_slug"])
    ])


# ------------------------------------------------------------- mode: query ---


def cmd_query(args) -> None:
    documents = load_documents()
    print(f"memuat model (max_seq_length={MAX_SEQ_LENGTH})...")

    models = {
        "Pretrained (zero-shot)": load_model(args.baseline, "baseline"),
        "Fine-tuned": load_model(args.finetuned, "finetuned"),
    }

    results = {}
    for role, model in models.items():
        scores = encode_scores(model, [args.query], documents)[0]
        results[role] = top_k(scores, documents, args.top_k)

    print(f"\nQuery: {args.query}")
    for role, items in results.items():
        print(f"\n-- {role} " + "-" * max(0, 52 - len(role)))
        for position, item in enumerate(items, start=1):
            print(f"  {position}. {item['score']:.4f}  {item['label']}")
            print(f"       {item['section_title']} ({item['chapter_title']})")

    pretrained_top = [item["label"] for item in results["Pretrained (zero-shot)"]]
    finetuned_top = [item["label"] for item in results["Fine-tuned"]]
    overlap = sorted(set(pretrained_top) & set(finetuned_top))

    print("\n-- Ringkasan " + "-" * 43)
    print(f"  Top-1 sama          : {'ya' if pretrained_top[0] == finetuned_top[0] else 'TIDAK'}")
    print(f"  Irisan top-{args.top_k}        : {len(overlap)} section")
    print(f"  URL pretrained      : {results['Pretrained (zero-shot)'][0]['url']}")
    print(f"  URL fine-tuned      : {results['Fine-tuned'][0]['url']}")
    if pretrained_top[0] != finetuned_top[0]:
        print("\n  Catatan: dua model memilih section berbeda untuk query ini.")
    else:
        print("\n  Catatan: untuk query ini fine-tuning TIDAK mengubah pilihan section.")


# -------------------------------------------------------------- mode: test ---


def cmd_test(args) -> None:
    test_path = Path(args.test) if args.test else DEFAULT_TEST
    if not test_path.is_absolute():
        test_path = ROOT / test_path
    if not test_path.exists():
        raise SystemExit(f"Test set tidak ditemukan: {test_path}")

    frame = pd.read_csv(test_path)
    documents = load_documents()

    labels = np.array([doc["label"] for doc in documents])
    print(f"Test set: {test_path.name} ({len(frame)} query, {len(labels)} section)")
    print(f"memuat model (max_seq_length={MAX_SEQ_LENGTH})...")

    baseline_model = load_model(args.baseline, "baseline")
    finetuned_model = load_model(args.finetuned, "finetuned")

    evaluation: dict[str, dict] = {}
    for role, model in (("baseline", baseline_model), ("finetuned", finetuned_model)):
        scores = encode_scores(model, frame["query"].tolist(), documents)
        order = np.argsort(-scores, axis=1)
        ranked_labels = labels[order]
        ranks = np.array([
            int(np.where(ranked_labels[i] == true)[0][0]) + 1
            for i, true in enumerate(frame["label"])
        ])
        top1_index = order[:, 0]
        chapter_ranks = _chapter_ranks(scores, documents, frame)
        evaluation[role] = {
            "scores": scores,
            "order": order,
            "ranks": ranks,
            "chapter_ranks": chapter_ranks,
            "top1_labels": labels[top1_index],
            "top1_urls": [documents[i]["url"] for i in top1_index],
            "top1_scores": scores[np.arange(len(frame)), top1_index],
            "metrics": _metrics(ranks),
            "chapter_metrics": _metrics(chapter_ranks),
        }

    base, fine = evaluation["baseline"], evaluation["finetuned"]

    # -- 1. Metrik utama ------------------------------------------------------
    _title("1. Metrik retrieval")
    metric_rows: list[list[object]] = []
    for name, key in (("Top-1 section", "top1"), ("Top-3 section", "top3"),
                      ("Top-5 section", "top5"), ("MRR section", "mrr")):
        before = base["metrics"][key]
        after = fine["metrics"][key]
        metric_rows.append([name, f"{before:.4f}", f"{after:.4f}", f"{after - before:+.4f}"])
    for name, key in (("Top-1 chapter", "top1"), ("Top-3 chapter", "top3")):
        before = base["chapter_metrics"][key]
        after = fine["chapter_metrics"][key]
        metric_rows.append([name, f"{before:.4f}", f"{after:.4f}", f"{after - before:+.4f}"])
    print(_table(["metrik", "pretrained", "fine-tuned", "delta"], metric_rows,
                 [True, False, False, False]))
    print(f"\nn = {base['metrics']['n']} query test. Delta = fine-tuned - pretrained (poin persentase untuk Top-k).")

    # -- 2. Kesepakatan rute --------------------------------------------------
    _title("2. Kesepakatan rute antar model")
    same = base["top1_labels"] == fine["top1_labels"]
    right_b = base["ranks"] == 1
    right_f = fine["ranks"] == 1
    rows = [
        ["Top-1 sama", int(same.sum()), f"{same.mean() * 100:.1f}%"],
        ["Top-1 berbeda", int((~same).sum()), f"{(~same).mean() * 100:.1f}%"],
        ["Dua-duanya benar", int((right_b & right_f).sum()), ""],
        ["Dua-duanya salah", int((~right_b & ~right_f).sum()), ""],
        ["WIN (pretrained salah -> FT benar)", int((~right_b & right_f).sum()), ""],
        ["LOSS (pretrained benar -> FT salah)", int((right_b & ~right_f).sum()), ""],
    ]
    print(_table(["kondisi", "jumlah", "proporsi"], rows, [True, False, False]))

    # -- 3. Per kategori ------------------------------------------------------
    _title("3. Top-1 per kategori query")
    category_rows: list[list[object]] = []
    for category in sorted(frame["category"].unique()):
        mask = (frame["category"] == category).to_numpy()
        before = float((base["ranks"][mask] <= 1).mean())
        after = float((fine["ranks"][mask] <= 1).mean())
        win = int(((base["ranks"][mask] > 1) & (fine["ranks"][mask] == 1)).sum())
        loss = int(((base["ranks"][mask] == 1) & (fine["ranks"][mask] > 1)).sum())
        category_rows.append([category, f"{before:.3f}", f"{after:.3f}",
                              f"{after - before:+.3f}", int(mask.sum()), win, loss])
    print(_table(["kategori", "pretrained", "fine-tuned", "delta", "n", "win", "loss"],
                 category_rows, [True, False, False, False, False, False, False]))

    # -- 4. Per bab -----------------------------------------------------------
    _title("4. Top-1 per bab (section-level)")
    chapter_rows: list[list[object]] = []
    for chapter in sorted(frame["chapter_slug"].unique()):
        mask = (frame["chapter_slug"] == chapter).to_numpy()
        before = float((base["ranks"][mask] <= 1).mean())
        after = float((fine["ranks"][mask] <= 1).mean())
        chapter_rows.append([chapter, f"{before:.3f}", f"{after:.3f}",
                             f"{after - before:+.3f}", int(mask.sum())])
    print(_table(["bab", "pretrained", "fine-tuned", "delta", "n"],
                 chapter_rows, [True, False, False, False, False]))

    # -- 5. Kasus win/loss ----------------------------------------------------
    _title("5. Kasus WIN — pretrained salah, fine-tuned benar")
    wins = np.where((base["ranks"] > 1) & (fine["ranks"] == 1))[0]
    losses = np.where((base["ranks"] == 1) & (fine["ranks"] > 1))[0]

    if len(wins) == 0:
        print("(tidak ada)")
    for i in wins:
        print(f"\n[{frame['category'][i]}] {frame['query'][i]}")
        print(f"    benar      : {frame['label'][i]}")
        print(f"    pretrained : {base['top1_labels'][i]}  (rank {base['ranks'][i]})")
        print(f"    fine-tuned : {fine['top1_labels'][i]}  (rank 1)")

    _title("6. Kasus LOSS — pretrained benar, fine-tuned salah")
    if len(losses) == 0:
        print("(tidak ada)")
    for i in losses:
        print(f"\n[{frame['category'][i]}] {frame['query'][i]}")
        print(f"    benar      : {frame['label'][i]}")
        print(f"    pretrained : {base['top1_labels'][i]}  (rank 1)")
        print(f"    fine-tuned : {fine['top1_labels'][i]}  (rank {fine['ranks'][i]})")

    # -- 7. Skor --------------------------------------------------------------
    _title("7. Sebaran skor Top-1 (bukan confidence)")
    rows = [
        ["pretrained", f"{base['top1_scores'].mean():.4f}",
         f"{base['top1_scores'].min():.4f}", f"{base['top1_scores'].max():.4f}"],
        ["fine-tuned", f"{fine['top1_scores'].mean():.4f}",
         f"{fine['top1_scores'].min():.4f}", f"{fine['top1_scores'].max():.4f}"],
    ]
    print(_table(["model", "rata-rata", "min", "maks"], rows, [True, False, False, False]))
    print("Skor tidak dikalibrasi: jangan jadikan ambang 'yakin/tidak yakin'.")

    # -- 8. Export ------------------------------------------------------------
    if args.export:
        export_path = Path(args.export)
        if not export_path.is_absolute():
            export_path = ROOT / export_path
        outcome = np.where(
            (~right_b) & right_f, "win",
            np.where(right_b & (~right_f), "loss",
                     np.where(right_b & right_f, "both_right", "both_wrong")),
        )
        exported = pd.DataFrame({
            "query": frame["query"],
            "category": frame["category"],
            "true_label": frame["label"],
            "true_url": frame["url"],
            "baseline_top1_label": base["top1_labels"],
            "baseline_top1_url": base["top1_urls"],
            "baseline_rank": base["ranks"],
            "baseline_score": base["top1_scores"],
            "finetuned_top1_label": fine["top1_labels"],
            "finetuned_top1_url": fine["top1_urls"],
            "finetuned_rank": fine["ranks"],
            "finetuned_score": fine["top1_scores"],
            "same_route": same,
            "outcome": outcome,
        })
        exported.to_csv(export_path, index=False)
        print(f"\nCSV per-query ditulis: {export_path}")

    if args.markdown:
        markdown_path = Path(args.markdown)
        if not markdown_path.is_absolute():
            markdown_path = ROOT / markdown_path
        blocks = [
            "## Metrik retrieval\n",
            _markdown_table(
                ["Metrik", "Pretrained", "Fine-tuned", "Delta"],
                [[row[0], row[1], row[2], row[3]] for row in metric_rows],
            ),
            "\n## Top-1 per bab\n",
            _markdown_table(
                ["Bab", "Pretrained", "Fine-tuned", "Delta", "n"],
                chapter_rows,
            ),
            "\n## Top-1 per kategori\n",
            _markdown_table(
                ["Kategori", "Pretrained", "Fine-tuned", "Delta", "n", "Win", "Loss"],
                category_rows,
            ),
        ]
        markdown_path.write_text("\n".join(blocks) + "\n", encoding="utf-8")
        print(f"Ringkasan markdown ditulis: {markdown_path}")


# ------------------------------------------------------------- mode: cards ---


def cmd_cards(args) -> None:
    from transformers import AutoTokenizer

    documents = load_documents()
    tokenizer = AutoTokenizer.from_pretrained(
        args.baseline if args.baseline else DEFAULT_BASELINE
    )

    rows = []
    truncated = 0
    for doc in documents:
        tokens = len(tokenizer(doc["text"], truncation=False)["input_ids"])
        is_truncated = tokens > MAX_SEQ_LENGTH
        truncated += int(is_truncated)
        rows.append([
            doc["label"],
            len(doc["text"]),
            tokens,
            min(tokens, MAX_SEQ_LENGTH),
            "terpotong" if is_truncated else "utuh",
        ])

    _title(f"Statistik section card (max_seq_length={MAX_SEQ_LENGTH})")
    print(_table(["label", "karakter", "token", "token terbaca", "status"],
                 rows, [True, False, False, False, True]))
    print(f"\n{truncated}/{len(rows)} card terpotong di {MAX_SEQ_LENGTH} token.")
    print("Info paling diskriminatif (judul, poin kunci, tujuan) ditaruh di awal card,")
    print("jadi pemotongan ini disengaja dan dialami kedua model secara setara.")


# ------------------------------------------------------------------- main ---


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Bandingkan retriever pretrained vs fine-tuned tanpa memanggil LLM.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Contoh:\n"
            '  python compare_retrieval.py "gimana sih cara kerja loop"\n'
            "  python compare_retrieval.py --test\n"
            "  python compare_retrieval.py --test --export hasil.csv --markdown ringkasan.md\n"
            "  python compare_retrieval.py --cards\n"
        ),
    )
    parser.add_argument("query", nargs="?", help="Query tunggal yang ingin dibandingkan.")
    parser.add_argument("--test", nargs="?", const=str(DEFAULT_TEST), default=None,
                        help="Evaluasi batch. Tanpa nilai memakai dataset_v2/test.csv.")
    parser.add_argument("--cards", action="store_true",
                        help="Tampilkan tabel statistik section card.")
    parser.add_argument("--top-k", type=int, default=3, help="Jumlah section per model (default 3).")
    parser.add_argument("--baseline", default=DEFAULT_BASELINE,
                        help="Nama/path model pretrained.")
    parser.add_argument("--finetuned", default=str(DEFAULT_FINETUNED),
                        help="Path model fine-tuned.")
    parser.add_argument("--export", nargs="?", const="hasil_perbandingan.csv", default=None,
                        help="Tulis CSV per-query (default: hasil_perbandingan.csv).")
    parser.add_argument("--markdown", nargs="?", const="ringkasan_perbandingan.md", default=None,
                        help="Tulis ringkasan tabel markdown.")
    args = parser.parse_args()

    if args.cards:
        cmd_cards(args)
    elif args.test:
        cmd_test(args)
    elif args.query:
        cmd_query(args)
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
