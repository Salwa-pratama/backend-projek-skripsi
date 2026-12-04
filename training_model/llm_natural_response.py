#!/usr/bin/env python3
"""
llm_natural_response.py — Jawaban natural + referensi URL via SBERT + Qwen 4B Instabox.

Penggunaan:
    python llm_natural_response.py "aku bingung dengan cara kerja if"
    python llm_natural_response.py "aku bingung dengan cara kerja if" --include-section

Catatan:
    Tanpa flag   -> hanya jawaban Qwen 3B.
    Dengan flag  -> jawaban Qwen 3B + section terkait (SBERT) + URL materi.
"""

import json, sys
from pathlib import Path
import requests
import numpy as np
from sentence_transformers import SentenceTransformer

# --- Konfigurasi Instabox (dari llm.sh di VPS Instabox) ---
BASE_URL = "https://8080-agracyjtgdayoqv4qds4fbq4wq.instabox.tech/v1"
API_KEY = "ibp_faP0cFuV-MRlNvkGnO_H50BDqSr3CNzWnY0iHNjRqfs"
MODEL_NAME = "qwen3-4b"

HEADERS = {
    "Authorization": f"Bearer {API_KEY}",
    "Content-Type": "application/json",
}

# --- Load SBERT Section Router ---
ROOT = Path(__file__).resolve().parent
ARTIFACTS = ROOT / "output_artifacts"

print("Loading SBERT Section Router...")
_sbert = SentenceTransformer(str(ARTIFACTS / "finetuned_sbert"))
_sbert.max_seq_length = 256

with open(ARTIFACTS / "corpus_metadata_v2.json", "r", encoding="utf-8") as f:
    _corpus = json.load(f)

_labels = [d["label"] for d in _corpus]
_texts = [d["text"] for d in _corpus]
_urls = [d["url"] for d in _corpus]
_sec_titles = [d["section_title"] for d in _corpus]
_ch_titles = [d["chapter_title"] for d in _corpus]

_corpus_emb = _sbert.encode(
    _texts, batch_size=64, convert_to_numpy=True,
    normalize_embeddings=True, show_progress_bar=False,
)
print(f"Corpus: {len(_corpus)} sections loaded")


def get_top_section(query: str, top_k: int = 1) -> list[dict]:
    """Cari section terbaik dari query pakai SBERT."""
    q_emb = _sbert.encode(
        [query], convert_to_numpy=True,
        normalize_embeddings=True, show_progress_bar=False,
    )
    scores = (_corpus_emb @ q_emb.T).flatten()
    top_idx = np.argsort(-scores)[:top_k]
    return [
        {
            "label": _labels[i],
            "section_title": _sec_titles[i],
            "chapter_title": _ch_titles[i],
            "url": _urls[i],
            "text": _texts[i],
            "score": float(scores[i]),
        }
        for i in top_idx
    ]


def generate_natural_response(query: str, context: str = "", system_prompt: str = ""):
    """Generate jawaban natural pakai Qwen 3B di Instabox."""
    if system_prompt == "":
        system_prompt = (
            "Kamu adalah pembimbing pembelajaran Python untuk pelajar Indonesia. "
            "Jawab hanya dalam bahasa Indonesia. "
            "Gunakan bahasa santai/gaul namun tetap edukatif. "
            "Jawab dalam 3-5 kalimat pendek. "
            "Jangan gunakan emoji, markdown, kode program, atau daftar. "
            "Akhirikan dengan satu pertanyaan atau ajakan singkat supaya pelajar mencoba sendiri. "
            "Jangan pernah menyebut kata konteks, passage, atau peringkat SBERT."
        )

    user_prompt = f"Pertanyaan pelajar: {query}\n\n"
    if context:
        user_prompt += f"Materi yang relevan: {context}\n\n"
    user_prompt += "Tulis respons lisannya sekarang."

    body = {
        "model": MODEL_NAME,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "max_tokens": 400,
        "temperature": 0.7,
        "top_p": 0.9,
        # Qwen3 thinking mode: tanpa flag ini content final bisa kosong
        "chat_template_kwargs": {"enable_thinking": False},
    }

    try:
        r = requests.post(f"{BASE_URL}/chat/completions", headers=HEADERS, json=body, timeout=60)
        r.raise_for_status()
        data = r.json()
        return data["choices"][0]["message"]["content"].strip()
    except Exception as e:
        return f"[Error koneksi LLM: {e}]"


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python llm_natural_response.py \"pertanyaan\" [--include-section]")
        sys.exit(1)

    query = sys.argv[1]
    include_section = "--include-section" in sys.argv

    if include_section:
        top = get_top_section(query, top_k=1)[0]
        context = top["text"][:500]  # potong biar focused

        response = generate_natural_response(query, context=context)

        print(f"🔍 Query: {query}")
        print(f"🤖 Jawaban Qwen 3B:\n{response}\n")
        print(f"📎 Section terkait: {top['label']}")
        print(f"📎 Section title  : {top['section_title']} (Bab: {top['chapter_title']})")
        print(f"📎 URL            : {top['url']}")
    else:
        response = generate_natural_response(query)
        print(f"🔍 Query: {query}")
        print(f"🤖 Jawaban Qwen 3B:\n{response}")
