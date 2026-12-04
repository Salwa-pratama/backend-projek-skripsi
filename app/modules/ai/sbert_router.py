"""Router SBERT: query -> section materi paling relevan.

Model dimuat lazy (sekali per proses). Kalau dependency/model tidak tersedia,
router melaporkan tidak siap dan pipeline memakai fallback leksikal.
"""

import logging
import threading
from pathlib import Path

from .corpus import load_corpus
from .types import Source

logger = logging.getLogger(__name__)


class SbertRouter:
    def __init__(self, artifacts_dir: str | Path):
        self.artifacts_dir = Path(artifacts_dir)
        self._lock = threading.Lock()
        self._loaded = False
        self._available = False
        self._model = None
        self._embeddings = None
        self._corpus: list[dict] = []

    def load(self) -> bool:
        if self._loaded:
            return self._available
        with self._lock:
            if self._loaded:
                return self._available
            self._loaded = True
            try:
                import numpy as np
                from sentence_transformers import SentenceTransformer

                model_dir = self.artifacts_dir / "finetuned_sbert"
                if not model_dir.exists():
                    raise FileNotFoundError(f"model SBERT tidak ada: {model_dir}")

                corpus = load_corpus(self.artifacts_dir / "corpus_metadata_v2.json")
                if not corpus:
                    raise FileNotFoundError("corpus_metadata_v2.json kosong/tidak ada")

                embeddings_path = self.artifacts_dir / "corpus_embeddings_finetuned.npy"
                if not embeddings_path.exists():
                    embeddings_path = self.artifacts_dir / "corpus_embeddings_baseline.npy"
                if not embeddings_path.exists():
                    raise FileNotFoundError("file embeddings .npy tidak ditemukan")

                embeddings = np.load(embeddings_path)
                if embeddings.shape[0] != len(corpus):
                    raise ValueError(
                        f"jumlah embeddings ({embeddings.shape[0]}) != jumlah corpus ({len(corpus)})"
                    )

                model = SentenceTransformer(str(model_dir))
                model.max_seq_length = 256

                self._model = model
                self._embeddings = embeddings.astype("float32")
                self._corpus = corpus
                self._available = True
                logger.info("SBERT siap: %s section", len(corpus))
            except Exception as exc:  # noqa: BLE001 - degradasi disengaja
                logger.warning("SBERT tidak aktif, pakai fallback leksikal: %s", exc)
                self._available = False
            return self._available

    @property
    def available(self) -> bool:
        return self._available

    def reload(self) -> bool:
        """Paksa muat ulang model + embeddings pada pencarian berikutnya."""
        with self._lock:
            self._loaded = False
            self._available = False
            self._model = None
            self._embeddings = None
            self._corpus = []
        return self.load()

    def search(self, query: str, top_k: int = 3) -> list[Source]:
        if not self.load():
            return []

        import numpy as np

        query_embedding = self._model.encode(
            [query],
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False,
        )[0]
        scores = (self._embeddings @ query_embedding).flatten()
        top_indices = np.argsort(-scores)[:top_k]

        return [
            Source(
                label=self._corpus[index]["label"],
                section_title=self._corpus[index]["section_title"],
                chapter_title=self._corpus[index]["chapter_title"],
                url=self._corpus[index]["url"],
                text=self._corpus[index]["text"],
                score=float(scores[index]),
            )
            for index in top_indices
        ]
