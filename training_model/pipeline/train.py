"""Fine-tuning dan evaluasi Sentence-Transformers untuk dataset v2.

Desain:
- Dokumen positif = section card (bukan passage lepas), sehingga model belajar
  memetakan pertanyaan ke section yang tepat.
- Loss = MultipleNegativesRankingLoss (MNRL) dengan triplet
  (query, section card positif, section card hard negative).
- Hard negative diambil dari CONFUSABLE_PAIRS, lalu sibling chapter, lalu acak.
- Evaluasi section-level: Top-1/Top-3/Top-5/MRR.
- Evaluasi chapter-level disediakan agar bisa dibandingkan dengan eksperimen lama.
"""

from __future__ import annotations

import json
import random
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .corpus import (
    CATEGORIES,
    CONFUSABLE_PAIRS,
    DEFAULT_CORPUS_DIR,
    build_section_cards,
    card_by_label,
)

DEFAULT_BASE_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
DEFAULT_SEED = 42
MAX_SEQ_LENGTH = 256


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def load_split(path: str | Path) -> pd.DataFrame:
    return pd.read_csv(path)


def build_documents(cards: list[dict[str, Any]]) -> list[dict[str, Any]]:
    documents: list[dict[str, Any]] = []
    for card in cards:
        documents.append(
            {
                "label": card["label"],
                "chapter_slug": card["chapter_slug"],
                "chapter_title": card["chapter_title"],
                "chapter_order": card["chapter_order"],
                "section_id": card["section_id"],
                "section_title": card["section_title"],
                "url": card["section_url"],
                "doc_url": card["doc_url"],
                "text": card["card_text"],
            }
        )
    return documents


def _cosine_scores(model, queries: list[str], documents: list[dict[str, Any]], batch_size: int = 64):
    query_embeddings = model.encode(
        queries,
        batch_size=batch_size,
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=False,
    )
    doc_embeddings = model.encode(
        [document["text"] for document in documents],
        batch_size=batch_size,
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=False,
    )
    return query_embeddings @ doc_embeddings.T, doc_embeddings


def evaluate_model(
    model,
    frame: pd.DataFrame,
    documents: list[dict[str, Any]],
    batch_size: int = 64,
) -> dict[str, Any]:
    """Evaluasi retrieval section-level dan chapter-level."""
    labels = [document["label"] for document in documents]
    chapters = [document["chapter_slug"] for document in documents]
    label_to_index = {label: index for index, label in enumerate(labels)}

    chapter_names = sorted(set(chapters))
    chapter_index = {name: index for index, name in enumerate(chapter_names)}
    doc_chapter_index = np.array([chapter_index[name] for name in chapters])

    scores, _ = _cosine_scores(model, frame["query"].tolist(), documents, batch_size)
    order = np.argsort(-scores, axis=1)

    section_ranks: list[int] = []
    chapter_ranks: list[int] = []
    predictions: list[dict[str, Any]] = []

    # Skor chapter = skor maksimum di antara section pada chapter tersebut.
    chapter_scores = np.full((len(frame), len(chapter_names)), -np.inf, dtype=np.float32)
    for chapter_idx in range(len(chapter_names)):
        mask = doc_chapter_index == chapter_idx
        if mask.any():
            chapter_scores[:, chapter_idx] = scores[:, mask].max(axis=1)
    chapter_order = np.argsort(-chapter_scores, axis=1)

    for row_index, row in enumerate(frame.itertuples(index=False)):
        true_label = row.label
        true_chapter = row.chapter_slug
        true_index = label_to_index[true_label]

        ranked_labels = [labels[index] for index in order[row_index]]
        rank = ranked_labels.index(true_label) + 1
        section_ranks.append(rank)

        ranked_chapters = [chapter_names[index] for index in chapter_order[row_index]]
        chapter_rank = ranked_chapters.index(true_chapter) + 1
        chapter_ranks.append(chapter_rank)

        top_indices = order[row_index][:5]
        predictions.append(
            {
                "query": row.query,
                "category": row.category,
                "true_label": true_label,
                "true_url": row.url,
                "pred_label": labels[top_indices[0]],
                "pred_url": documents[top_indices[0]]["url"],
                "pred_score": float(scores[row_index, top_indices[0]]),
                "true_score": float(scores[row_index, true_index]),
                "rank": rank,
                "chapter_rank": chapter_rank,
                "top3_labels": " | ".join(labels[index] for index in top_indices[:3]),
                "top3_scores": " | ".join(f"{float(scores[row_index, index]):.4f}" for index in top_indices[:3]),
            }
        )

    section_ranks_array = np.array(section_ranks)
    chapter_ranks_array = np.array(chapter_ranks)

    section_metrics = {
        "top1": float(np.mean(section_ranks_array <= 1)),
        "top3": float(np.mean(section_ranks_array <= 3)),
        "top5": float(np.mean(section_ranks_array <= 5)),
        "mrr": float(np.mean(1.0 / section_ranks_array)),
        "n": int(len(section_ranks_array)),
    }
    chapter_metrics = {
        "top1": float(np.mean(chapter_ranks_array <= 1)),
        "top3": float(np.mean(chapter_ranks_array <= 3)),
        "top5": float(np.mean(chapter_ranks_array <= 5)),
        "mrr": float(np.mean(1.0 / chapter_ranks_array)),
        "n": int(len(chapter_ranks_array)),
    }

    predictions_frame = pd.DataFrame(predictions)

    per_chapter: dict[str, Any] = {}
    for chapter in chapter_names:
        subset = predictions_frame[
            predictions_frame["true_label"].str.startswith(f"{chapter}::")
        ]
        if subset.empty:
            continue
        per_chapter[chapter] = {
            "top1": float((subset["rank"] <= 1).mean()),
            "top3": float((subset["rank"] <= 3).mean()),
            "mrr": float((1.0 / subset["rank"]).mean()),
            "n": int(len(subset)),
        }

    per_category: dict[str, Any] = {}
    for category in CATEGORIES:
        subset = predictions_frame[predictions_frame["category"] == category]
        if subset.empty:
            continue
        per_category[category] = {
            "top1": float((subset["rank"] <= 1).mean()),
            "top3": float((subset["rank"] <= 3).mean()),
            "mrr": float((1.0 / subset["rank"]).mean()),
            "n": int(len(subset)),
        }

    return {
        "section": section_metrics,
        "chapter": chapter_metrics,
        "per_chapter": per_chapter,
        "per_category": per_category,
        "predictions": predictions_frame,
    }


def _pick_hard_negative(
    label: str,
    chapter_slug: str,
    all_labels: list[str],
    rng: random.Random,
) -> str:
    candidates = [item for item in CONFUSABLE_PAIRS.get(label, []) if item in all_labels]
    if not candidates:
        candidates = [
            item
            for item in all_labels
            if item.split("::")[0] == chapter_slug and item != label
        ]
    if not candidates:
        candidates = [item for item in all_labels if item != label]
    return rng.choice(candidates)


def build_train_examples(
    frame: pd.DataFrame,
    documents_by_label: dict[str, dict[str, Any]],
    seed: int = DEFAULT_SEED,
):
    from sentence_transformers import InputExample

    rng = random.Random(seed)
    all_labels = list(documents_by_label)
    examples = []
    for row in frame.itertuples(index=False):
        positive = documents_by_label[row.label]["text"]
        negative_label = _pick_hard_negative(
            row.label, row.chapter_slug, all_labels, rng
        )
        negative = documents_by_label[negative_label]["text"]
        examples.append(InputExample(texts=[row.query, positive, negative]))
    return examples


def _get_evaluator_class():
    try:
        from sentence_transformers.base.evaluation.evaluator import SentenceEvaluator
    except ImportError:  # kompatibilitas versi lama
        from sentence_transformers.evaluation import SentenceEvaluator

    class SectionRetrievalEvaluator(SentenceEvaluator):
        def __init__(
            self,
            frame: pd.DataFrame,
            documents: list[dict[str, Any]],
            name: str = "val",
            batch_size: int = 64,
        ):
            self.frame = frame.reset_index(drop=True)
            self.documents = documents
            self.name = name
            self.batch_size = batch_size
            self.history: list[dict[str, Any]] = []

        def __call__(self, model, output_path=None, epoch=-1, steps=-1):
            metrics = evaluate_model(
                model, self.frame, self.documents, batch_size=self.batch_size
            )
            section = metrics["section"]
            self.history.append(
                {
                    "epoch": int(epoch),
                    "steps": int(steps),
                    "top1": section["top1"],
                    "top3": section["top3"],
                    "top5": section["top5"],
                    "mrr": section["mrr"],
                }
            )
            print(
                f"[{self.name}] epoch={epoch} steps={steps} "
                f"Top-1={section['top1']:.4f} Top-3={section['top3']:.4f} "
                f"Top-5={section['top5']:.4f} MRR={section['mrr']:.4f}"
            )
            return section["top1"]

    return SectionRetrievalEvaluator


def finetune(
    root: str | Path,
    base_model: str = DEFAULT_BASE_MODEL,
    epochs: int = 5,
    batch_size: int = 32,
    learning_rate: float = 2e-5,
    seed: int = DEFAULT_SEED,
    corpus_dir: str | Path = DEFAULT_CORPUS_DIR,
) -> tuple[Any, list[dict[str, Any]], dict[str, Any]]:
    from sentence_transformers import SentenceTransformer
    try:
        from sentence_transformers.sentence_transformer.losses import (
            MultipleNegativesRankingLoss,
        )
    except ImportError:  # kompatibilitas versi lama
        from sentence_transformers.losses import MultipleNegativesRankingLoss
    from torch.utils.data import DataLoader

    root = Path(root)
    dataset_dir = root / "dataset_v2"
    train_frame = load_split(dataset_dir / "train.csv")
    val_frame = load_split(dataset_dir / "val.csv")

    cards = build_section_cards(corpus_dir)
    documents = build_documents(cards)
    documents_by_label = {document["label"]: document for document in documents}

    train_examples = build_train_examples(train_frame, documents_by_label, seed=seed)
    print(f"Jumlah training examples: {len(train_examples)}")

    model = SentenceTransformer(base_model)
    model.max_seq_length = MAX_SEQ_LENGTH
    train_loader = DataLoader(train_examples, shuffle=True, batch_size=batch_size)
    loss = MultipleNegativesRankingLoss(model)

    Evaluator = _get_evaluator_class()
    evaluator = Evaluator(val_frame, documents, name="val", batch_size=64)

    output_dir = root / "output_artifacts" / "finetuned_sbert"
    output_dir.mkdir(parents=True, exist_ok=True)

    config = {
        "base_model": base_model,
        "epochs": epochs,
        "batch_size": batch_size,
        "learning_rate": learning_rate,
        "loss": "MultipleNegativesRankingLoss",
        "input": "triplet (query, positive section card, hard negative section card)",
        "max_seq_length": MAX_SEQ_LENGTH,
        "seed": seed,
        "train_size": int(len(train_frame)),
        "val_size": int(len(val_frame)),
    }

    model.fit(
        train_objectives=[(train_loader, loss)],
        evaluator=evaluator,
        epochs=epochs,
        warmup_steps=max(1, int(len(train_loader) * epochs * 0.1)),
        optimizer_params={"lr": learning_rate},
        output_path=str(output_dir),
        save_best_model=True,
        show_progress_bar=True,
        use_amp=False,
    )

    best_model = SentenceTransformer(str(output_dir)) if output_dir.exists() else model
    return best_model, evaluator.history, config


def save_artifacts(
    root: str | Path,
    baseline_model_name: str,
    baseline_metrics: dict[str, Any],
    finetuned_metrics: dict[str, Any],
    finetuned_model,
    documents: list[dict[str, Any]],
    training_history: list[dict[str, Any]],
    config: dict[str, Any],
    dataset_stats: dict[str, Any],
) -> dict[str, str]:
    root = Path(root)
    artifacts_dir = root / "output_artifacts"
    figures_dir = artifacts_dir / "figures"
    figures_dir.mkdir(parents=True, exist_ok=True)

    # Metadata dokumen + URL
    metadata_path = artifacts_dir / "corpus_metadata_v2.json"
    metadata_path.write_text(
        json.dumps(documents, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # Embeddings
    from sentence_transformers import SentenceTransformer

    baseline_model = SentenceTransformer(baseline_model_name)
    baseline_model.max_seq_length = MAX_SEQ_LENGTH
    baseline_embeddings = np.asarray(
        baseline_model.encode(
            [document["text"] for document in documents],
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
    )
    finetuned_embeddings = np.asarray(
        finetuned_model.encode(
            [document["text"] for document in documents],
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
    )
    np.save(artifacts_dir / "corpus_embeddings_baseline.npy", baseline_embeddings)
    np.save(artifacts_dir / "corpus_embeddings_finetuned.npy", finetuned_embeddings)

    # Prediksi test
    predictions_path = artifacts_dir / "predictions_test.csv"
    finetuned_metrics["predictions"].to_csv(predictions_path, index=False)

    # Metrik
    delta = {
        key: float(finetuned_metrics["section"][key] - baseline_metrics["section"][key])
        for key in ("top1", "top3", "top5", "mrr")
    }
    metrics = {
        "timestamp": utc_now(),
        "config": config,
        "dataset": dataset_stats,
        "baseline": {
            "model": baseline_model_name,
            "section": baseline_metrics["section"],
            "chapter": baseline_metrics["chapter"],
            "per_chapter": baseline_metrics["per_chapter"],
            "per_category": baseline_metrics["per_category"],
        },
        "finetuned": {
            "model": str(artifacts_dir / "finetuned_sbert"),
            "section": finetuned_metrics["section"],
            "chapter": finetuned_metrics["chapter"],
            "per_chapter": finetuned_metrics["per_chapter"],
            "per_category": finetuned_metrics["per_category"],
        },
        "delta_section": delta,
        "training_history": training_history,
    }
    metrics_path = artifacts_dir / "metrics.json"
    metrics_path.write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    make_evaluation_figures(
        baseline_metrics, finetuned_metrics, documents, figures_dir
    )

    return {
        "metadata": str(metadata_path),
        "metrics": str(metrics_path),
        "predictions": str(predictions_path),
        "baseline_embeddings": str(artifacts_dir / "corpus_embeddings_baseline.npy"),
        "finetuned_embeddings": str(artifacts_dir / "corpus_embeddings_finetuned.npy"),
        "model": str(artifacts_dir / "finetuned_sbert"),
        "figures": str(figures_dir),
    }


def make_evaluation_figures(
    baseline: dict[str, Any],
    finetuned: dict[str, Any],
    documents: list[dict[str, Any]],
    figures_dir: Path,
) -> None:
    plt.style.use("seaborn-v0_8-whitegrid")

    # 1. Perbandingan metrik section-level
    metrics = ["top1", "top3", "top5", "mrr"]
    labels = ["Top-1", "Top-3", "Top-5", "MRR"]
    base_values = [baseline["section"][metric] for metric in metrics]
    fine_values = [finetuned["section"][metric] for metric in metrics]
    x = np.arange(len(metrics))
    width = 0.36
    fig, ax = plt.subplots(figsize=(9, 5))
    bars_base = ax.bar(x - width / 2, base_values, width, label="Baseline", color="#94a3b8")
    bars_fine = ax.bar(x + width / 2, fine_values, width, label="Fine-tuned", color="#2563eb")
    for bars in (bars_base, bars_fine):
        for bar in bars:
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                bar.get_height() + 0.01,
                f"{bar.get_height():.3f}",
                ha="center",
                va="bottom",
                fontsize=8,
            )
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("Skor")
    ax.set_title("Perbandingan Baseline vs Fine-tuned (Section-Level)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(figures_dir / "perbandingan_metrik_section.png", dpi=160)
    plt.close(fig)

    # 2. Top-1 per chapter
    chapters = sorted(set(baseline["per_chapter"]) | set(finetuned["per_chapter"]))
    base_chapter = [baseline["per_chapter"].get(chapter, {}).get("top1", 0) for chapter in chapters]
    fine_chapter = [finetuned["per_chapter"].get(chapter, {}).get("top1", 0) for chapter in chapters]
    x = np.arange(len(chapters))
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.bar(x - width / 2, base_chapter, width, label="Baseline", color="#94a3b8")
    ax.bar(x + width / 2, fine_chapter, width, label="Fine-tuned", color="#2563eb")
    ax.set_xticks(x)
    ax.set_xticklabels(chapters, rotation=20, ha="right")
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("Top-1")
    ax.set_title("Top-1 Section-Level per Bab")
    ax.legend()
    fig.tight_layout()
    fig.savefig(figures_dir / "top1_per_chapter.png", dpi=160)
    plt.close(fig)

    # 3. Top-1 per category
    categories = [category for category in CATEGORIES if category in finetuned["per_category"]]
    base_category = [baseline["per_category"].get(category, {}).get("top1", 0) for category in categories]
    fine_category = [finetuned["per_category"].get(category, {}).get("top1", 0) for category in categories]
    x = np.arange(len(categories))
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.bar(x - width / 2, base_category, width, label="Baseline", color="#94a3b8")
    ax.bar(x + width / 2, fine_category, width, label="Fine-tuned", color="#2563eb")
    ax.set_xticks(x)
    ax.set_xticklabels(categories, rotation=15, ha="right")
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("Top-1")
    ax.set_title("Top-1 Section-Level per Kategori Query")
    ax.legend()
    fig.tight_layout()
    fig.savefig(figures_dir / "top1_per_category.png", dpi=160)
    plt.close(fig)

    # 4. Confusion matrix section-level
    from sklearn.metrics import confusion_matrix

    predictions = finetuned["predictions"]
    label_order = [document["label"] for document in documents]
    matrix = confusion_matrix(
        predictions["true_label"], predictions["pred_label"], labels=label_order
    )
    fig, ax = plt.subplots(figsize=(16, 14))
    image = ax.imshow(matrix, cmap="Blues", aspect="auto")
    ax.set_xticks(range(len(label_order)))
    ax.set_yticks(range(len(label_order)))
    short_labels = [
        label.replace("::", "\n") for label in label_order
    ]
    ax.set_xticklabels(short_labels, rotation=90, fontsize=6)
    ax.set_yticklabels(short_labels, fontsize=6)
    ax.set_xlabel("Prediksi")
    ax.set_ylabel("Label sebenarnya")
    ax.set_title("Confusion Matrix Section-Level (Fine-tuned, Test Set)")
    fig.colorbar(image, ax=ax, fraction=0.046, pad=0.04)
    fig.tight_layout()
    fig.savefig(figures_dir / "confusion_matrix_section.png", dpi=160)
    plt.close(fig)


def run_training(
    root: str | Path,
    base_model: str = DEFAULT_BASE_MODEL,
    retrain: bool = True,
    epochs: int = 5,
    batch_size: int = 32,
    learning_rate: float = 2e-5,
    seed: int = DEFAULT_SEED,
    corpus_dir: str | Path = DEFAULT_CORPUS_DIR,
) -> dict[str, Any]:
    from sentence_transformers import SentenceTransformer

    root = Path(root)
    dataset_dir = root / "dataset_v2"
    train_frame = load_split(dataset_dir / "train.csv")
    val_frame = load_split(dataset_dir / "val.csv")
    test_frame = load_split(dataset_dir / "test.csv")

    cards = build_section_cards(corpus_dir)
    documents = build_documents(cards)

    baseline = SentenceTransformer(base_model)
    baseline.max_seq_length = MAX_SEQ_LENGTH
    baseline_metrics = evaluate_model(baseline, test_frame, documents)

    model_path = root / "output_artifacts" / "finetuned_sbert"
    if retrain or not model_path.exists():
        finetuned, training_history, config = finetune(
            root=root,
            base_model=base_model,
            epochs=epochs,
            batch_size=batch_size,
            learning_rate=learning_rate,
            seed=seed,
            corpus_dir=corpus_dir,
        )
    else:
        finetuned = SentenceTransformer(str(model_path))
        training_history = []
        config = {
            "base_model": base_model,
            "epochs": None,
            "batch_size": None,
            "learning_rate": None,
            "loss": "MultipleNegativesRankingLoss",
            "note": "model dimuat dari artefak, tidak dilatih ulang",
        }

    finetuned_metrics = evaluate_model(finetuned, test_frame, documents)

    dataset_stats = {
        "train": int(len(train_frame)),
        "val": int(len(val_frame)),
        "test": int(len(test_frame)),
        "sections": int(test_frame["label"].nunique()),
        "categories": sorted(test_frame["category"].unique().tolist()),
    }
    artifacts = save_artifacts(
        root=root,
        baseline_model_name=base_model,
        baseline_metrics=baseline_metrics,
        finetuned_metrics=finetuned_metrics,
        finetuned_model=finetuned,
        documents=documents,
        training_history=training_history,
        config=config,
        dataset_stats=dataset_stats,
    )

    return {
        "baseline": {
            "section": baseline_metrics["section"],
            "chapter": baseline_metrics["chapter"],
            "per_chapter": baseline_metrics["per_chapter"],
            "per_category": baseline_metrics["per_category"],
        },
        "finetuned": {
            "section": finetuned_metrics["section"],
            "chapter": finetuned_metrics["chapter"],
            "per_chapter": finetuned_metrics["per_chapter"],
            "per_category": finetuned_metrics["per_category"],
        },
        "training_history": training_history,
        "config": config,
        "artifacts": artifacts,
    }
