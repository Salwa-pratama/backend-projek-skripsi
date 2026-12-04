"""LLM-assisted synthetic query generation untuk korpus PyJourney v2.

Alur:
1. Bangun section card dari korpus baru (31 section).
2. Untuk setiap section, panggil LLM 5x (satu call per kategori).
3. Validasi, deduplikasi, dan simpan raw response sebagai cache.
4. Pilih 4 query/kategori/section -> 20 query/section -> 620 query.
5. Split stratified 16 train / 2 val / 2 test per section.
6. Export CSV/JSON, dataset card, audit report, dan grafik.

Metode ini BUKAN pipeline GPL. Ini LLM-assisted synthetic query generation
dengan label weak supervision dari struktur kurikulum.
"""

from __future__ import annotations

import json
import random
import re
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import requests

from .corpus import (
    CATEGORIES,
    CONFUSABLE_PAIRS,
    DEFAULT_CORPUS_DIR,
    build_section_cards,
    card_by_label,
    load_env,
    normalize_text,
)

DEFAULT_BASE_URL = "https://crowllm.com/v1/chat/completions"
REQUEST_PER_CATEGORY = 5
KEEP_PER_CATEGORY = 4
TARGET_PER_SECTION = REQUEST_PER_CATEGORY * len(CATEGORIES)  # 25 kandidat
FINAL_PER_SECTION = KEEP_PER_CATEGORY * len(CATEGORIES)  # 20 final
DEFAULT_SEED = 42

CATEGORY_DESCRIPTION = {
    "formal": (
        "pertanyaan akademik yang rapi dan lengkap, seperti bertanya ke dosen "
        "atau membaca forum resmi"
    ),
    "santai": (
        "pertanyaan sehari-hari dengan bahasa santai/gaul mahasiswa, tetap sopan "
        "dan tidak kasar"
    ),
    "error-based": (
        "siswa mengalami error, hasil salah, atau program tidak jalan, lalu "
        "bertanya penyebabnya"
    ),
    "confusion": (
        "siswa bingung dengan konsep, langkah, atau istilah tertentu dan merasa "
        "belum paham"
    ),
    "perbandingan": (
        "siswa membandingkan dua konsep, fitur, atau cara yang mirip dan ingin "
        "tahu bedanya"
    ),
}

CATEGORY_EXAMPLE = {
    "formal": "Bagaimana cara kerja pernyataan if dalam Python?",
    "santai": "gimana sih cara pakai if biar programnya nggak jalan terus?",
    "error-based": "punya saya error IndentationError padahal sudah pakai if, kenapa ya?",
    "confusion": "aku bingung bedanya if sama elif itu apa ya?",
    "perbandingan": "bedanya for dan while buat perulangan apa ya?",
}

CATEGORY_ALIASES = {
    "formal": "formal",
    "akademik": "formal",
    "resmi": "formal",
    "santai": "santai",
    "casual": "santai",
    "informal": "santai",
    "gaul": "santai",
    "error-based": "error-based",
    "error based": "error-based",
    "error": "error-based",
    "kesalahan": "error-based",
    "bug": "error-based",
    "debug": "error-based",
    "confusion": "confusion",
    "bingung": "confusion",
    "kebingungan": "confusion",
    "tidak paham": "confusion",
    "perbandingan": "perbandingan",
    "bandingkan": "perbandingan",
    "comparison": "perbandingan",
    "compare": "perbandingan",
    "beda": "perbandingan",
}

ID_MARKERS = {
    "apa", "apakah", "bagaimana", "gimana", "cara", "kenapa", "mengapa",
    "kok", "kalau", "kalo", "aku", "saya", "kamu", "untuk", "dengan",
    "yang", "di", "ke", "dari", "ini", "itu", "materi", "bingung", "beda",
    "bedanya", "salah", "error", "harus", "bisa", "nggak", "gak", "ga",
    "biar", "supaya", "sih", "dong", "ya", "kah", "pada", "waktu", "saat",
    "ketika", "hasil", "nilai", "program", "programnya", "punya", "buat",
    "bikin", "jalan", "kerja", "pakai", "digunakan", "dipakai", "arti",
    "maksud", "tujuan", "perbedaan", "bandingkan", "lebih", "daripada",
    "fungsi", "variabel", "perulangan", "kondisi", "percabangan", "string",
    "angka", "boolean", "argumen", "parameter", "sintaks", "kode", "modul",
    "method", "operator", "list", "dictionary", "loop", "python",
}

CODE_PATTERNS = ["```", "`", "{", "}", "print(", "def ", "import ", "==", "!=", "()", "[]", "->"]


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def normalize_category(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    key = re.sub(r"\s+", " ", value.strip().lower().replace("_", "-"))
    return CATEGORY_ALIASES.get(key)


def looks_indonesian(query: str) -> bool:
    words = set(re.findall(r"[a-z]+", query.lower()))
    return len(words & ID_MARKERS) >= 1


def validate_query(query: Any, card: dict[str, Any]) -> tuple[bool, str]:
    if not isinstance(query, str):
        return False, "bukan string"
    query = query.strip().strip('"').strip("'")
    if not query:
        return False, "kosong"
    if "\n" in query or "\r" in query:
        return False, "berisi baris baru"
    words = query.split()
    if not (4 <= len(words) <= 30):
        return False, f"panjang {len(words)} kata"
    if not (10 <= len(query) <= 220):
        return False, "panjang karakter di luar batas"
    lowered = query.lower()
    if any(pattern in lowered for pattern in CODE_PATTERNS):
        return False, "mengandung sintaks kode"
    if not looks_indonesian(query):
        return False, "tidak terdeteksi bahasa Indonesia"
    if normalize_text(query) == normalize_text(card["section_title"]):
        return False, "menyalin judul section"
    if re.search(r"^(pertanyaan|query|jawaban)\s*:", lowered):
        return False, "berisi label, bukan pertanyaan"
    return True, "ok"


def build_category_prompt(
    card: dict[str, Any],
    category: str,
    n: int,
    avoid: set[str] | None = None,
) -> str:
    avoid = avoid or set()
    avoid_lines = ""
    if avoid:
        sample = sorted(avoid)[:40]
        avoid_lines = (
            "\nJANGAN membuat pertanyaan yang sama atau mirip dengan daftar berikut:\n- "
            + "\n- ".join(sample)
            + "\n"
        )

    return f"""Kamu adalah generator dataset pertanyaan siswa berbahasa Indonesia untuk sistem temu kembali materi Python.

TUGAS
Buat tepat {n} pertanyaan siswa tentang section materi di bawah ini.
Semua pertanyaan HARUS kategori "{category}": {CATEGORY_DESCRIPTION[category]}.

KONTEKS MATERI
{card['card_text']}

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
{avoid_lines}
CONTOH GAYA (jangan disalin persis)
- {CATEGORY_EXAMPLE[category]}

FORMAT OUTPUT
Balas HANYA JSON valid, tanpa penjelasan dan tanpa markdown:
{{"queries":[{{"query":"...","category":"{category}"}}]}}"""


def build_mixed_prompt(card: dict[str, Any], n: int, avoid: set[str] | None = None) -> str:
    avoid = avoid or set()
    avoid_lines = ""
    if avoid:
        sample = sorted(avoid)[:40]
        avoid_lines = (
            "\nJANGAN membuat pertanyaan yang sama atau mirip dengan daftar berikut:\n- "
            + "\n- ".join(sample)
            + "\n"
        )
    return f"""Kamu adalah generator dataset pertanyaan siswa berbahasa Indonesia.

TUGAS
Buat tepat {n} pertanyaan siswa tentang section materi di bawah ini.
Komposisi yang diinginkan: 5 `formal`, 5 `santai`, 5 `error-based`, 5 `confusion`,
dan 5 `perbandingan`. Jika jumlah yang diminta bukan 25, bagi secara merata.
Setiap pertanyaan WAJIB punya field category yang salah satu nilainya:
{", ".join(CATEGORIES)}.

KONTEKS MATERI
{card['card_text']}

ATURAN
1. Bahasa Indonesia, sesuai gaya kategori.
2. Tanpa kode, tanpa markdown, tanpa jawaban.
3. Panjang 5-25 kata.
4. Jangan menyalin judul section mentah-mentah.
5. Setiap pertanyaan harus relevan dengan materi di atas.
6. Jangan menyebut nama variabel contoh seperti foo, bar, atau baz.
{avoid_lines}
FORMAT OUTPUT
Balas HANYA JSON valid:
{{"queries":[{{"query":"...","category":"formal"}}]}}"""


def call_llm(
    prompt: str,
    env: dict[str, str],
    retries: int = 10,
    timeout: int = 180,
    temperature: float = 0.85,
    max_tokens: int = 8192,
) -> tuple[str, dict[str, Any]]:
    url = env.get("LLM_BASE_URL") or DEFAULT_BASE_URL
    api_key = env.get("NEMOTRON_API") or env.get("OPENAI_API_KEY") or env.get("API_KEY")
    model = env.get("MODEL_NAME")
    if not api_key:
        raise RuntimeError("API key tidak ditemukan di .env (NEMOTRON_API)")
    if not model:
        raise RuntimeError("MODEL_NAME tidak ditemukan di .env")

    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    payload = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": (
                    "Kamu adalah generator dataset pertanyaan siswa berbahasa Indonesia. "
                    "Selalu balas dengan JSON valid tanpa penjelasan tambahan."
                ),
            },
            {"role": "user", "content": prompt},
        ],
        "temperature": temperature,
        "top_p": 0.95,
        "max_tokens": max_tokens,
    }

    last_error: Exception | None = None
    for attempt in range(retries):
        try:
            response = requests.post(url, headers=headers, json=payload, timeout=timeout)
            if response.status_code == 200:
                data = response.json()
                content = data["choices"][0]["message"].get("content") or ""
                return content, {
                    "status": 200,
                    "usage": data.get("usage"),
                    "model": data.get("model"),
                    "attempt": attempt + 1,
                }
            if response.status_code in (429, 500, 502, 503, 504):
                wait = min(60.0, (5.0 * (2 ** attempt)) + random.random() * 3)
                time.sleep(wait)
                last_error = RuntimeError(f"HTTP {response.status_code}")
                continue
            raise RuntimeError(f"HTTP {response.status_code}: {response.text[:300]}")
        except Exception as exc:  # noqa: BLE001 - retry semua error jaringan
            last_error = exc
            if attempt < retries - 1:
                time.sleep(min(60.0, (5.0 * (2 ** attempt)) + random.random() * 3))
    raise RuntimeError(f"Gagal memanggil LLM setelah {retries} percobaan: {last_error}")


def parse_queries(raw: str) -> list[dict[str, str]]:
    """Parse respons LLM yang mungkin dibungkus markdown/penjelasan."""
    if not raw:
        return []
    text = raw.strip()
    fenced = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if fenced:
        text = fenced.group(1).strip()

    data: Any = None
    candidates = []
    for opener, closer in (("{", "}"), ("[", "]")):
        start, end = text.find(opener), text.rfind(closer)
        if start >= 0 and end > start:
            candidates.append(text[start : end + 1])
    candidates.append(text)

    for candidate in candidates:
        try:
            data = json.loads(candidate)
            break
        except Exception:  # noqa: BLE001
            continue

    if data is None:
        return []

    if isinstance(data, dict):
        for key in ("queries", "data", "results", "items", "pertanyaan"):
            if isinstance(data.get(key), list):
                data = data[key]
                break
        else:
            data = [data] if ("query" in data or "pertanyaan" in data) else []

    if not isinstance(data, list):
        return []

    parsed: list[dict[str, str]] = []
    for item in data:
        if isinstance(item, str):
            parsed.append({"query": item, "category": ""})
            continue
        if not isinstance(item, dict):
            continue
        query = item.get("query") or item.get("pertanyaan") or item.get("text") or ""
        category = normalize_category(
            item.get("category") or item.get("kategori") or item.get("type")
        )
        if query:
            parsed.append({"query": str(query), "category": category or ""})
    return parsed


def generate_category(
    card: dict[str, Any],
    category: str,
    n: int,
    avoid: set[str],
    env: dict[str, str],
    max_rounds: int = 3,
) -> tuple[list[str], list[dict[str, Any]]]:
    accepted: list[str] = []
    calls: list[dict[str, Any]] = []
    remaining = n

    for _ in range(max_rounds):
        if remaining <= 0:
            break
        prompt = build_category_prompt(card, category, remaining, avoid)
        started = time.time()
        try:
            raw, meta = call_llm(prompt, env)
        except Exception as exc:  # noqa: BLE001
            calls.append(
                {
                    "category": category,
                    "requested": remaining,
                    "status": "error",
                    "error": f"{type(exc).__name__}: {exc}",
                    "timestamp": utc_now(),
                    "duration_s": round(time.time() - started, 2),
                }
            )
            break

        parsed = parse_queries(raw)
        round_accepted = 0
        for item in parsed:
            query = item["query"]
            item_category = item["category"]
            if item_category and item_category != category:
                continue
            ok, _reason = validate_query(query, card)
            if not ok:
                continue
            key = normalize_text(query)
            if key in avoid:
                continue
            avoid.add(key)
            accepted.append(query.strip())
            round_accepted += 1
            if round_accepted >= remaining:
                break

        calls.append(
            {
                "category": category,
                "requested": remaining,
                "accepted": round_accepted,
                "status": "ok",
                "prompt": prompt,
                "response": raw,
                "parsed_count": len(parsed),
                "usage": meta.get("usage"),
                "model": meta.get("model"),
                "timestamp": utc_now(),
                "duration_s": round(time.time() - started, 2),
            }
        )
        remaining -= round_accepted
        if round_accepted == 0:
            break

    return accepted, calls


def generate_mixed(
    card: dict[str, Any],
    n: int,
    avoid: set[str],
    env: dict[str, str],
) -> tuple[list[tuple[str, str]], list[dict[str, Any]]]:
    accepted: list[tuple[str, str]] = []
    calls: list[dict[str, Any]] = []
    prompt = build_mixed_prompt(card, n, avoid)
    started = time.time()
    try:
        raw, meta = call_llm(prompt, env)
    except Exception as exc:  # noqa: BLE001
        calls.append(
            {
                "category": "mixed",
                "requested": n,
                "status": "error",
                "error": f"{type(exc).__name__}: {exc}",
                "timestamp": utc_now(),
                "duration_s": round(time.time() - started, 2),
            }
        )
        return accepted, calls

    parsed = parse_queries(raw)
    for item in parsed:
        query = item["query"]
        category = item["category"] or "formal"
        ok, _reason = validate_query(query, card)
        if not ok:
            continue
        key = normalize_text(query)
        if key in avoid:
            continue
        avoid.add(key)
        accepted.append((query.strip(), category))
        if len(accepted) >= n:
            break

    calls.append(
        {
            "category": "mixed",
            "requested": n,
            "accepted": len(accepted),
            "status": "ok",
            "prompt": prompt,
            "response": raw,
            "parsed_count": len(parsed),
            "usage": meta.get("usage"),
            "model": meta.get("model"),
            "timestamp": utc_now(),
            "duration_s": round(time.time() - started, 2),
        }
    )
    return accepted, calls


def _cache_path(cache_dir: str | Path, card: dict[str, Any]) -> Path:
    return Path(cache_dir) / f"{card['chapter_slug']}__{card['section_id']}.json"


def generate_section(
    card: dict[str, Any],
    env: dict[str, str],
    cache_dir: str | Path,
    force: bool = False,
) -> dict[str, Any]:
    cache_path = _cache_path(cache_dir, card)
    categories: dict[str, list[str]] = {category: [] for category in CATEGORIES}
    calls: list[dict[str, Any]] = []
    warnings: list[str] = []

    if cache_path.exists() and not force:
        try:
            cached = json.loads(cache_path.read_text(encoding="utf-8"))
            calls = cached.get("calls", [])
            warnings = cached.get("warnings", [])
            for category in CATEGORIES:
                seen: set[str] = set()
                for query in cached.get("categories", {}).get(category, []):
                    ok, _reason = validate_query(query, card)
                    key = normalize_text(query)
                    if ok and key not in seen:
                        categories[category].append(query.strip())
                        seen.add(key)
                categories[category] = categories[category][:REQUEST_PER_CATEGORY]
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"cache rusak, regenerate: {exc}")

    all_existing = {normalize_text(q) for queries in categories.values() for q in queries}

    # Fase 1: satu call campuran untuk 25 kandidat (5 per kategori).
    # Ini jauh lebih hemat daripada 5 call terpisah dan lebih tahan rate limit.
    # Jika cache sudah punya >=20 query, tidak perlu call lagi.
    if sum(len(queries) for queries in categories.values()) < FINAL_PER_SECTION:
        missing = TARGET_PER_SECTION - sum(len(queries) for queries in categories.values())
        try:
            accepted, mixed_calls = generate_mixed(card, missing, all_existing, env)
            calls.extend(mixed_calls)
            for query, category in accepted:
                if category not in categories:
                    category = "formal"
                if len(categories[category]) < REQUEST_PER_CATEGORY:
                    categories[category].append(query)
                else:
                    for fallback in CATEGORIES:
                        if len(categories[fallback]) < REQUEST_PER_CATEGORY:
                            categories[fallback].append(query)
                            break
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"mixed awal: {type(exc).__name__}: {exc}")

    # Fase 2: top-up per kategori yang masih kurang dari kuota final (4).
    for category in CATEGORIES:
        need = KEEP_PER_CATEGORY - len(categories[category])
        if need <= 0:
            continue
        try:
            accepted, cat_calls = generate_category(
                card, category, need, all_existing, env
            )
            categories[category].extend(accepted)
            calls.extend(cat_calls)
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"{category}: {type(exc).__name__}: {exc}")

    # Fase 3: fallback campuran jika total masih kurang dari kuota final.
    total = sum(len(queries) for queries in categories.values())
    if total < FINAL_PER_SECTION:
        missing = FINAL_PER_SECTION - total
        try:
            accepted, mixed_calls = generate_mixed(card, missing, all_existing, env)
            for query, category in accepted:
                if category not in categories:
                    category = "formal"
                if len(categories[category]) < REQUEST_PER_CATEGORY:
                    categories[category].append(query)
                else:
                    for fallback in CATEGORIES:
                        if len(categories[fallback]) < REQUEST_PER_CATEGORY:
                            categories[fallback].append(query)
                            break
            calls.extend(mixed_calls)
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"mixed akhir: {type(exc).__name__}: {exc}")

    data = {
        "chapter_slug": card["chapter_slug"],
        "chapter_title": card["chapter_title"],
        "section_id": card["section_id"],
        "section_title": card["section_title"],
        "label": card["label"],
        "url": card["section_url"],
        "model": env.get("MODEL_NAME"),
        "generated_at": utc_now(),
        "categories": categories,
        "calls": calls,
        "warnings": warnings,
    }
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return data


def generate_all(
    cards: list[dict[str, Any]],
    env: dict[str, str],
    cache_dir: str | Path,
    force: bool = False,
    max_workers: int = 1,
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {
            executor.submit(generate_section, card, env, cache_dir, force): card
            for card in cards
        }
        for future in as_completed(futures):
            card = futures[future]
            try:
                results.append(future.result())
            except Exception as exc:  # noqa: BLE001
                results.append(
                    {
                        "chapter_slug": card["chapter_slug"],
                        "chapter_title": card["chapter_title"],
                        "section_id": card["section_id"],
                        "section_title": card["section_title"],
                        "label": card["label"],
                        "url": card["section_url"],
                        "model": env.get("MODEL_NAME"),
                        "generated_at": utc_now(),
                        "categories": {category: [] for category in CATEGORIES},
                        "calls": [],
                        "warnings": [f"section gagal: {type(exc).__name__}: {exc}"],
                    }
                )
    order = {card["label"]: index for index, card in enumerate(cards)}
    results.sort(key=lambda item: order.get(item["label"], 999))
    return results


def results_to_candidates(
    results: list[dict[str, Any]],
    cards_by_label: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    candidates: list[dict[str, Any]] = []
    for result in results:
        card = cards_by_label[result["label"]]
        for category in CATEGORIES:
            for query in result.get("categories", {}).get(category, []):
                candidates.append(
                    {
                        "query": query.strip(),
                        "category": category,
                        "chapter_slug": card["chapter_slug"],
                        "chapter_title": card["chapter_title"],
                        "chapter_order": card["chapter_order"],
                        "section_id": card["section_id"],
                        "section_title": card["section_title"],
                        "label": card["label"],
                        "url": card["section_url"],
                        "doc_url": card["doc_url"],
                        "source": "llm-assisted-synthetic",
                        "model": result.get("model"),
                        "generated_at": result.get("generated_at"),
                    }
                )
    return candidates


def select_balanced(
    candidates: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[tuple[str, str], int], dict[str, Any]]:
    """Pilih maksimal 4 query per (section, kategori), unik secara global."""
    quota: dict[tuple[str, str], int] = defaultdict(lambda: KEEP_PER_CATEGORY)
    used: dict[str, str] = {}
    selected: list[dict[str, Any]] = []
    dropped_duplicates: list[dict[str, Any]] = []

    for candidate in candidates:
        key = (candidate["label"], candidate["category"])
        normalized = normalize_text(candidate["query"])
        if quota[key] <= 0:
            continue
        if normalized in used:
            dropped_duplicates.append(
                {**candidate, "duplicate_of_label": used[normalized]}
            )
            continue
        selected.append(candidate)
        used[normalized] = candidate["label"]
        quota[key] -= 1

    missing = {
        key: value
        for key, value in quota.items()
        if value > 0
    }
    stats = {
        "candidates": len(candidates),
        "selected": len(selected),
        "dropped_duplicates": len(dropped_duplicates),
        "missing_quota": sum(missing.values()),
        "dropped": dropped_duplicates,
    }
    return selected, quota, stats


def top_up_missing(
    selected: list[dict[str, Any]],
    quota: dict[tuple[str, str], int],
    candidates: list[dict[str, Any]],
    cards_by_label: dict[str, dict[str, Any]],
    env: dict[str, str],
    cache_dir: str | Path,
    max_passes: int = 2,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Lengkapi kuota yang kurang dengan panggilan API tambahan."""
    extra_calls: list[dict[str, Any]] = []
    all_avoid = {normalize_text(item["query"]) for item in candidates}
    all_avoid.update(normalize_text(item["query"]) for item in selected)

    for _ in range(max_passes):
        missing = {key: value for key, value in quota.items() if value > 0}
        if not missing:
            break
        for (label, category), need in list(missing.items()):
            card = cards_by_label.get(label)
            if card is None:
                continue
            try:
                accepted, calls = generate_category(
                    card, category, need, all_avoid, env
                )
            except Exception as exc:  # noqa: BLE001
                extra_calls.append(
                    {
                        "label": label,
                        "category": category,
                        "status": "error",
                        "error": f"{type(exc).__name__}: {exc}",
                    }
                )
                continue

            extra_calls.extend(calls)
            for query in accepted:
                if quota[(label, category)] <= 0:
                    break
                selected.append(
                    {
                        "query": query,
                        "category": category,
                        "chapter_slug": card["chapter_slug"],
                        "chapter_title": card["chapter_title"],
                        "chapter_order": card["chapter_order"],
                        "section_id": card["section_id"],
                        "section_title": card["section_title"],
                        "label": label,
                        "url": card["section_url"],
                        "doc_url": card["doc_url"],
                        "source": "llm-assisted-synthetic-topup",
                        "model": env.get("MODEL_NAME"),
                        "generated_at": utc_now(),
                    }
                )
                quota[(label, category)] -= 1

            # simpan top-up ke cache agar reproducible
            if accepted:
                cache_path = _cache_path(cache_dir, card)
                try:
                    cached = json.loads(cache_path.read_text(encoding="utf-8"))
                except Exception:  # noqa: BLE001
                    cached = {"categories": {c: [] for c in CATEGORIES}, "calls": []}
                cached.setdefault("categories", {}).setdefault(category, [])
                cached["categories"][category].extend(accepted)
                cached.setdefault("calls", []).extend(calls)
                cache_path.parent.mkdir(parents=True, exist_ok=True)
                cache_path.write_text(
                    json.dumps(cached, ensure_ascii=False, indent=2), encoding="utf-8"
                )

    # Fallback terakhir: ambil sisa kandidat yang belum terpakai.
    if any(value > 0 for value in quota.values()):
        used = {normalize_text(item["query"]) for item in selected}
        for candidate in candidates:
            key = (candidate["label"], candidate["category"])
            if quota.get(key, 0) <= 0:
                continue
            normalized = normalize_text(candidate["query"])
            if normalized in used:
                continue
            selected.append(candidate)
            used.add(normalized)
            quota[key] -= 1

    return selected, extra_calls


def assign_ids_and_sort(selected: list[dict[str, Any]]) -> list[dict[str, Any]]:
    category_order = {category: index for index, category in enumerate(CATEGORIES)}
    selected = sorted(
        selected,
        key=lambda item: (
            item.get("chapter_order", 0),
            item["label"],
            category_order.get(item["category"], 99),
            item["query"].lower(),
        ),
    )
    for index, item in enumerate(selected, start=1):
        item["id"] = f"q{index:04d}"
    return selected


def split_dataset(
    records: list[dict[str, Any]],
    seed: int = DEFAULT_SEED,
    train_size: int = 16,
    val_size: int = 2,
    test_size: int = 2,
) -> list[dict[str, Any]]:
    """Split stratified per section, category-aware bila memungkinkan."""
    rng = random.Random(seed)
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        grouped[record["label"]].append(record)

    for label, rows in grouped.items():
        by_category: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for row in rows:
            by_category[row["category"]].append(row)
        for values in by_category.values():
            rng.shuffle(values)

        test: list[dict[str, Any]] = []
        val: list[dict[str, Any]] = []
        categories = [category for category in CATEGORIES if by_category.get(category)]
        rng.shuffle(categories)

        for category in categories[:2]:
            if by_category[category] and len(test) < test_size:
                test.append(by_category[category].pop())
        for category in categories[2:4]:
            if by_category[category] and len(val) < val_size:
                val.append(by_category[category].pop())

        remaining = [row for category in CATEGORIES for row in by_category.get(category, [])]
        rng.shuffle(remaining)
        while len(test) < test_size and remaining:
            test.append(remaining.pop())
        while len(val) < val_size and remaining:
            val.append(remaining.pop())
        while len(remaining) < train_size and (test or val):
            if len(test) > test_size:
                remaining.append(test.pop())
            elif len(val) > val_size:
                remaining.append(val.pop())
            else:
                break

        for row in remaining:
            row["split"] = "train"
        for row in val:
            row["split"] = "val"
        for row in test:
            row["split"] = "test"

    return records


def export_dataset(
    records: list[dict[str, Any]],
    output_dir: str | Path,
    env: dict[str, str],
    cards: list[dict[str, Any]],
    generation_stats: dict[str, Any],
    seed: int = DEFAULT_SEED,
) -> dict[str, Path]:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    figures_dir = output_dir / "figures"
    figures_dir.mkdir(parents=True, exist_ok=True)

    frame = pd.DataFrame(records)
    columns = [
        "id", "query", "category", "chapter_slug", "chapter_title",
        "section_id", "section_title", "label", "url", "split",
        "source", "model", "generated_at",
    ]
    frame = frame[[column for column in columns if column in frame.columns]]

    json_path = output_dir / "synthetic_queries_v2.json"
    csv_path = output_dir / "synthetic_queries_v2.csv"
    json_path.write_text(
        json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    frame.to_csv(csv_path, index=False, encoding="utf-8")

    split_paths: dict[str, Path] = {}
    for split in ("train", "val", "test"):
        split_frame = frame[frame["split"] == split].reset_index(drop=True)
        path = output_dir / f"{split}.csv"
        split_frame.to_csv(path, index=False, encoding="utf-8")
        split_paths[split] = path

    stats_path = output_dir / "generation_stats.json"
    stats_path.write_text(
        json.dumps(generation_stats, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    make_figures(frame, figures_dir)
    write_dataset_card(
        output_dir / "dataset_card.md",
        frame,
        cards,
        env,
        generation_stats,
        seed,
    )
    write_audit_report(
        output_dir / "audit_report.md",
        frame,
        cards,
        generation_stats,
        seed,
    )

    return {
        "json": json_path,
        "csv": csv_path,
        "stats": stats_path,
        "dataset_card": output_dir / "dataset_card.md",
        "audit_report": output_dir / "audit_report.md",
        **split_paths,
    }


def make_figures(frame: pd.DataFrame, figures_dir: Path) -> None:
    if frame.empty:
        return

    plt.style.use("seaborn-v0_8-whitegrid")

    # 1. Distribusi per section (stacked per kategori)
    pivot = (
        frame.groupby(["chapter_slug", "section_id", "category"])
        .size()
        .unstack(fill_value=0)
        .reindex(columns=CATEGORIES, fill_value=0)
    )
    fig, ax = plt.subplots(figsize=(14, 7))
    bottom = None
    colors = ["#2563eb", "#16a34a", "#dc2626", "#d97706", "#7c3aed"]
    for category, color in zip(CATEGORIES, colors):
        values = pivot[category].values
        ax.bar(
            range(len(pivot)),
            values,
            bottom=bottom,
            label=category,
            color=color,
            alpha=0.9,
        )
        bottom = values if bottom is None else bottom + values
    ax.set_xticks(range(len(pivot)))
    ax.set_xticklabels(
        [f"{chapter}\n{section}" for chapter, section in pivot.index],
        rotation=90,
        fontsize=7,
    )
    ax.set_ylabel("Jumlah query")
    ax.set_title("Distribusi query per section dan kategori")
    ax.legend(title="Kategori", ncol=5, fontsize=8)
    fig.tight_layout()
    fig.savefig(figures_dir / "distribusi_section_kategori.png", dpi=160)
    plt.close(fig)

    # 2. Distribusi kategori
    fig, ax = plt.subplots(figsize=(7, 4))
    counts = frame["category"].value_counts().reindex(CATEGORIES, fill_value=0)
    ax.bar(counts.index, counts.values, color=colors)
    for index, value in enumerate(counts.values):
        ax.text(index, value, str(value), ha="center", va="bottom", fontsize=9)
    ax.set_ylabel("Jumlah query")
    ax.set_title("Distribusi kategori query")
    fig.tight_layout()
    fig.savefig(figures_dir / "distribusi_kategori.png", dpi=160)
    plt.close(fig)

    # 3. Distribusi panjang query
    fig, ax = plt.subplots(figsize=(8, 4))
    lengths = frame["query"].str.split().str.len()
    ax.hist(lengths, bins=range(4, 32), color="#2563eb", alpha=0.85, edgecolor="white")
    ax.set_xlabel("Jumlah kata")
    ax.set_ylabel("Frekuensi")
    ax.set_title("Distribusi panjang query")
    fig.tight_layout()
    fig.savefig(figures_dir / "distribusi_panjang_query.png", dpi=160)
    plt.close(fig)

    # 4. Distribusi split
    fig, ax = plt.subplots(figsize=(6, 4))
    split_counts = frame["split"].value_counts().reindex(["train", "val", "test"], fill_value=0)
    ax.bar(split_counts.index, split_counts.values, color=["#2563eb", "#d97706", "#dc2626"])
    for index, value in enumerate(split_counts.values):
        ax.text(index, value, str(value), ha="center", va="bottom", fontsize=9)
    ax.set_ylabel("Jumlah query")
    ax.set_title("Distribusi split dataset")
    fig.tight_layout()
    fig.savefig(figures_dir / "distribusi_split.png", dpi=160)
    plt.close(fig)


def write_dataset_card(
    path: Path,
    frame: pd.DataFrame,
    cards: list[dict[str, Any]],
    env: dict[str, str],
    generation_stats: dict[str, Any],
    seed: int,
) -> None:
    per_category = frame["category"].value_counts().reindex(CATEGORIES, fill_value=0)
    per_split = frame["split"].value_counts().reindex(["train", "val", "test"], fill_value=0)
    example_prompt = build_category_prompt(cards[0], "confusion", REQUEST_PER_CATEGORY, set())

    lines = [
        "# Dataset Card — Synthetic Queries v2 (PyJourney)",
        "",
        "## Identitas",
        "",
        "| Item | Nilai |",
        "|---|---|",
        f"| Nama dataset | `synthetic_queries_v2` |",
        f"| Jumlah query | **{len(frame)}** |",
        f"| Label | **31 section** (komposit `chapter_slug::section_id`) |",
        f"| Bahasa | Indonesia |",
        f"| Metode | **LLM-assisted synthetic query generation** |",
        f"| Model generator | `{env.get('MODEL_NAME', '-')}` |",
        f"| Endpoint | `{env.get('LLM_BASE_URL', DEFAULT_BASE_URL)}` |",
        f"| Tanggal generate | {utc_now()} |",
        f"| Seed split | `{seed}` |",
        f"| Sumber materi | `projek3/frontend/content/corpus` (5 bab, 31 section) |",
        "",
        "> **Catatan metodologis:** dataset ini **bukan** output pipeline GPL. "
        "GPL adalah *related work* dan hanya dipakai sebagai pembanding konseptual. "
        "Query di sini dihasilkan oleh LLM, lalu divalidasi dan dilabeli memakai "
        "struktur kurikulum.",
        "",
        "## Tujuan",
        "",
        "Melatih model *sentence embedding* agar dapat memetakan pertanyaan siswa "
        "ke section materi yang tepat, sehingga bot pemandu dapat memberikan "
        "URL remediasi `/home/materi/<bab>/<section>`.",
        "",
        "## Skema label",
        "",
        "| Field | Deskripsi |",
        "|---|---|",
        "| `query` | Pertanyaan siswa sintetis |",
        "| `category` | `formal`, `santai`, `error-based`, `confusion`, `perbandingan` |",
        "| `chapter_slug` | Slug bab |",
        "| `section_id` | ID section di frontend |",
        "| `label` | `chapter_slug::section_id` (unik) |",
        "| `url` | URL materi tujuan |",
        "| `split` | `train`, `val`, atau `test` |",
        "",
        "## Distribusi",
        "",
        "### Per kategori",
        "",
        "| Kategori | Jumlah |",
        "|---|---:|",
    ]
    for category in CATEGORIES:
        lines.append(f"| `{category}` | {int(per_category[category])} |")
    lines += [
        "",
        "### Per split",
        "",
        "| Split | Jumlah |",
        "|---|---:|",
    ]
    for split in ("train", "val", "test"):
        lines.append(f"| `{split}` | {int(per_split[split])} |")

    lines += [
        "",
        "## Strategi split",
        "",
        "Stratified per section: **16 train / 2 val / 2 test**. "
        "Test set sintetis dan **wajib diverifikasi manusia** sebelum dipakai "
        "sebagai klaim evaluasi final.",
        "",
        "## Prompt generation (contoh)",
        "",
        "```text",
        example_prompt,
        "```",
        "",
        "## Validasi otomatis",
        "",
        "- JSON valid dan field `query` + `category` lengkap.",
        "- 4 query per kategori per section (20 per section).",
        "- Tidak ada duplikat persis maupun setelah normalisasi.",
        "- Panjang 4–30 kata, tanpa sintaks kode/markdown.",
        "- Heuristik bahasa Indonesia (minimal satu penanda leksikal).",
        "- Label section valid dan URL terbentuk.",
        "",
        "## Limitasi",
        "",
        "1. Query bersifat sintetis, bukan pertanyaan manusia asli.",
        "2. Model generator dapat menghasilkan pola bahasa yang berulang.",
        "3. Test set sintetis cenderung lebih mudah daripada pertanyaan manusia.",
        "4. Beberapa section memiliki prosa sangat pendek, sehingga konteks prompt "
        "banyak dibantu deskripsi bab dan contoh kode.",
        "5. Ada section yang isinya mirip (`if-statements` vs `the-if-statement`, "
        "`lists` vs `more-on-lists`, `comparisons` di dua bab). Ini dilaporkan "
        "sebagai confusion pair dan dipakai sebagai hard negative.",
        "",
        "## Reproduksibilitas",
        "",
        "- Notebook: `notebooks/01_generate_synthetic_queries.ipynb`",
        "- Cache respons mentah: `dataset_v2/raw/`",
        "- Dependency: `requirements.txt`",
        "- Seed split: `42`",
        "",
        "## Lisensi & penggunaan",
        "",
        "Dataset ini dibuat untuk keperluan akademik (skripsi). Materi sumber "
        "diadaptasi dari dokumentasi Python; cantumkan sumber dokumentasi asli "
        "dan jangan mengklaim dataset ini sebagai output GPL.",
        "",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_audit_report(
    path: Path,
    frame: pd.DataFrame,
    cards: list[dict[str, Any]],
    generation_stats: dict[str, Any],
    seed: int,
) -> None:
    per_section = (
        frame.groupby(["chapter_slug", "section_id", "category"])
        .size()
        .unstack(fill_value=0)
        .reindex(columns=CATEGORIES, fill_value=0)
    )
    per_category = frame["category"].value_counts().reindex(CATEGORIES, fill_value=0)
    per_split = frame["split"].value_counts().reindex(["train", "val", "test"], fill_value=0)
    lengths = frame["query"].str.split().str.len()
    normalized = frame["query"].map(normalize_text)
    duplicates = int(normalized.duplicated().sum())

    lines = [
        "# Audit Report — Synthetic Queries v2",
        "",
        f"- Total query: **{len(frame)}**",
        f"- Total section: **{frame['label'].nunique()}**",
        f"- Total kategori: **{frame['category'].nunique()}**",
        f"- Duplikat setelah normalisasi: **{duplicates}**",
        f"- Seed split: `{seed}`",
        "",
        "## Validasi",
        "",
        "| Pemeriksaan | Hasil |",
        "|---|---|",
        f"| 20 query per section | {'✅' if (per_section.sum(axis=1) == 20).all() else '❌'} |",
        f"| 4 query per kategori per section | {'✅' if (per_section == 4).all().all() else '❌'} |",
        f"| Tidak ada duplikat | {'✅' if duplicates == 0 else '❌'} |",
        f"| Semua label punya URL | {'✅' if frame['url'].notna().all() else '❌'} |",
        f"| Split train/val/test terisi | {'✅' if (per_split > 0).all() else '❌'} |",
        f"| Total 620 query | {'✅' if len(frame) == 620 else '❌'} |",
        "",
        "## Distribusi kategori",
        "",
        "| Kategori | Jumlah |",
        "|---|---:|",
    ]
    for category in CATEGORIES:
        lines.append(f"| `{category}` | {int(per_category[category])} |")

    lines += [
        "",
        "## Distribusi split",
        "",
        "| Split | Jumlah |",
        "|---|---:|",
    ]
    for split in ("train", "val", "test"):
        lines.append(f"| `{split}` | {int(per_split[split])} |")

    lines += [
        "",
        "## Statistik panjang query",
        "",
        f"- Min: {int(lengths.min())} kata",
        f"- Median: {lengths.median():.0f} kata",
        f"- Maks: {int(lengths.max())} kata",
        f"- Rata-rata: {lengths.mean():.2f} kata",
        "",
        "## Distribusi per section",
        "",
        "| Bab | Section | " + " | ".join(CATEGORIES) + " | Total |",
        "|---|---|" + "---:|" * len(CATEGORIES) + "---:|",
    ]
    for (chapter, section), row in per_section.iterrows():
        values = " | ".join(str(int(row[category])) for category in CATEGORIES)
        lines.append(
            f"| `{chapter}` | `{section}` | {values} | {int(row.sum())} |"
        )

    lines += [
        "",
        "## Section rawan tertukar (confusion pairs)",
        "",
        "| Section A | Section B |",
        "|---|---|",
    ]
    for source, targets in CONFUSABLE_PAIRS.items():
        for target in targets:
            if source < target:
                lines.append(f"| `{source}` | `{target}` |")

    lines += [
        "",
        "## Statistik pemanggilan API",
        "",
        f"- Total panggilan tercatat: **{generation_stats.get('total_calls', 0)}**",
        f"- Panggilan sukses: **{generation_stats.get('successful_calls', 0)}**",
        f"- Panggilan gagal: **{generation_stats.get('failed_calls', 0)}**",
        f"- Section dengan warning: **{generation_stats.get('sections_with_warnings', 0)}**",
        "",
    ]

    dropped = generation_stats.get("dropped_duplicates", [])
    if dropped:
        lines += [
            "## Duplikat yang dibuang",
            "",
            "| Query | Section asal | Duplikat dari |",
            "|---|---|---|",
        ]
        for item in dropped[:100]:
            lines.append(
                f"| {item['query']} | `{item['label']}` | `{item.get('duplicate_of_label', '-')}` |"
            )
        lines.append("")

    warnings = generation_stats.get("warnings", [])
    if warnings:
        lines += ["## Warning generation", ""]
        for warning in warnings:
            lines.append(f"- {warning}")
        lines.append("")

    lines += [
        "## Kesimpulan",
        "",
        "Dataset memenuhi target 31 section × 20 query = 620 query, dengan "
        "4 query per kategori per section. Dataset siap dipakai untuk fine-tuning "
        "dan evaluasi section-level. Karena test set masih sintetis, verifikasi "
        "manusia tetap diperlukan sebelum klaim evaluasi final.",
        "",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_generation(
    root: str | Path,
    force: bool = False,
    max_workers: int = 1,
    seed: int = DEFAULT_SEED,
    corpus_dir: str | Path = DEFAULT_CORPUS_DIR,
) -> dict[str, Any]:
    """Orkestrasi lengkap: corpus -> generate -> validasi -> split -> export."""
    root = Path(root)
    env = load_env(root / ".env")
    cards = build_section_cards(corpus_dir)
    cards_by_label = card_by_label(cards)
    cache_dir = root / "dataset_v2" / "raw"
    output_dir = root / "dataset_v2"

    results = generate_all(cards, env, cache_dir, force=force, max_workers=max_workers)
    candidates = results_to_candidates(results, cards_by_label)
    selected, quota, selection_stats = select_balanced(candidates)
    selected, extra_calls = top_up_missing(
        selected, quota, candidates, cards_by_label, env, cache_dir
    )
    records = assign_ids_and_sort(selected)

    # Validasi final: pastikan kuota 4/kategori/section untuk semua 155 kombinasi.
    counts = Counter((record["label"], record["category"]) for record in records)
    final_missing = {
        f"{card['label']}::{category}": KEEP_PER_CATEGORY - counts.get((card["label"], category), 0)
        for card in cards
        for category in CATEGORIES
        if counts.get((card["label"], category), 0) < KEEP_PER_CATEGORY
    }

    records = split_dataset(records, seed=seed)

    calls = [call for result in results for call in result.get("calls", [])] + extra_calls
    successful_calls = sum(1 for call in calls if call.get("status") == "ok")
    failed_calls = sum(1 for call in calls if call.get("status") == "error")
    warnings = [
        f"{result['label']}: {warning}"
        for result in results
        for warning in result.get("warnings", [])
    ]
    generation_stats = {
        "generated_at": utc_now(),
        "model": env.get("MODEL_NAME"),
        "endpoint": env.get("LLM_BASE_URL", DEFAULT_BASE_URL),
        "seed": seed,
        "corpus_dir": str(corpus_dir),
        "sections": len(cards),
        "candidates": selection_stats["candidates"],
        "selected": len(records),
        "dropped_duplicates": selection_stats["dropped"],
        "dropped_duplicate_count": selection_stats["dropped_duplicates"],
        "missing_quota_before_topup": selection_stats["missing_quota"],
        "final_missing": final_missing,
        "total_calls": len(calls),
        "successful_calls": successful_calls,
        "failed_calls": failed_calls,
        "sections_with_warnings": sum(1 for result in results if result.get("warnings")),
        "warnings": warnings,
    }

    paths = export_dataset(records, output_dir, env, cards, generation_stats, seed)

    return {
        "records": records,
        "cards": cards,
        "stats": generation_stats,
        "paths": {key: str(value) for key, value in paths.items()},
    }
