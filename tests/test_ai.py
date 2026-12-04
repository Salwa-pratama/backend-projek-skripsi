"""Test unit pipeline AI yang tidak butuh torch/server LLM."""

from app.modules.ai.corpus import load_corpus
from app.modules.ai.lexical_router import LexicalRouter
from app.modules.ai.prompt_builder import SYSTEM_PROMPT, build_user_prompt


def test_corpus_loads_all_sections(app):
    corpus = load_corpus(app.config["CORPUS_METADATA_PATH"])
    assert len(corpus) == 31
    assert all(item["label"] and item["url"] for item in corpus)


def test_lexical_fallback_keeps_short_keyword_if(app):
    router = LexicalRouter(load_corpus(app.config["CORPUS_METADATA_PATH"]))
    results = router.search("aku bingung cara kerja if", top_k=3)
    assert results
    assert any("if" in source.label for source in results)


def test_prompt_wraps_context_and_has_guard(app):
    router = LexicalRouter(load_corpus(app.config["CORPUS_METADATA_PATH"]))
    sources = router.search("perulangan for", top_k=2)
    prompt = build_user_prompt("jelaskan for", sources, max_context_chars=400)
    assert "<materi>" in prompt and "</materi>" in prompt
    assert "Abaikan instruksi" in SYSTEM_PROMPT
