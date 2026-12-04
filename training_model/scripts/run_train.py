#!/usr/bin/env python3
"""CLI: fine-tune + evaluasi model SBERT untuk dataset v2.

Contoh:
    .venv/bin/python scripts/run_train.py
    .venv/bin/python scripts/run_train.py --epochs 5 --batch-size 32
    .venv/bin/python scripts/run_train.py --no-retrain
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline.train import DEFAULT_BASE_MODEL, run_training  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-model", default=DEFAULT_BASE_MODEL)
    parser.add_argument("--epochs", type=int, default=5)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--lr", type=float, default=2e-5)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--no-retrain", action="store_true", help="muat model yang sudah ada")
    args = parser.parse_args()

    result = run_training(
        root=ROOT,
        base_model=args.base_model,
        retrain=not args.no_retrain,
        epochs=args.epochs,
        batch_size=args.batch_size,
        learning_rate=args.lr,
        seed=args.seed,
    )
    summary = {
        "baseline_section": result["baseline"]["section"],
        "finetuned_section": result["finetuned"]["section"],
        "baseline_chapter": result["baseline"]["chapter"],
        "finetuned_chapter": result["finetuned"]["chapter"],
        "artifacts": result["artifacts"],
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
