#!/usr/bin/env python3
"""CLI: generate dataset query sintetis v2.

Contoh:
    .venv/bin/python scripts/run_generate.py
    .venv/bin/python scripts/run_generate.py --force --workers 1
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline.generate import run_generation  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="abaikan cache, generate ulang")
    parser.add_argument("--workers", type=int, default=1, help="jumlah worker paralel (1 = aman untuk API gratis)")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    result = run_generation(
        root=ROOT,
        force=args.force,
        max_workers=args.workers,
        seed=args.seed,
    )
    summary = {
        "sections": result["stats"]["sections"],
        "selected": result["stats"]["selected"],
        "total_calls": result["stats"]["total_calls"],
        "failed_calls": result["stats"]["failed_calls"],
        "final_missing": result["stats"]["final_missing"],
        "paths": result["paths"],
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
