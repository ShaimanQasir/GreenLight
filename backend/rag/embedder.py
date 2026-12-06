"""Deterministic semantic/lexical 384-d embedder, chunker, and pluggable EmbeddingProvider."""

from __future__ import annotations

import hashlib
import math
import re
from collections import Counter
from typing import Any

import httpx

from backend.shared.config import BaseServiceSettings, get_settings
from backend.shared.logging import debug_log

_TOKEN_RE = re.compile(r"[a-z0-9_+#.-]+")

# Lightweight semantic concept bridges so paraphrased queries recall canonical cards cleanly offline
_SEMANTIC_BRIDGES: list[tuple[frozenset[str], str]] = [
    (
        frozenset(
            {
                "k8s",
                "kubernetes",
                "networkpolicy",
                "calico",
                "packets",
                "packet",
                "cluster",
                "egress",
                "pod",
            }
        ),
        "__sem_k8s_net__",
    ),
    (
        frozenset(
            {
                "pytest",
                "grader",
                "grading",
                "rubric",
                "assertions",
                "assertion",
                "assignment",
                "lab",
            }
        ),
        "__sem_code_grader__",
    ),
    (
        frozenset(
            {"docker", "compose", "container", "containers", "memory", "ram", "cpu", "profiler"}
        ),
        "__sem_container_prof__",
    ),
    (
        frozenset(
            {"indexeddb", "offline", "local-first", "flashcard", "flashcards", "study", "sync"}
        ),
        "__sem_offline_study__",
    ),
    (
        frozenset({"prompt", "injection", "sanitize", "sanitizer", "firewall", "html", "xss"}),
        "__sem_prompt_sec__",
    ),
    (
        frozenset(
            {"latex", "bibtex", "bibliography", "doi", "dois", "citation", "citations", "pdf"}
        ),
        "__sem_citation_lint__",
    ),
    (
        frozenset({"escrow", "textbook", "textbooks", "book", "books", "peer", "swap", "exchange"}),
        "__sem_peer_escrow__",
    ),
    (
        frozenset({"openapi", "swagger", "contract", "contracts", "schema", "drift", "dto"}),
        "__sem_api_contract__",
    ),
    (
        frozenset({"sqlite", "wasm", "browser", "sql", "playground", "sandbox"}),
        "__sem_wasm_sql__",
    ),
]


def tokenize(text: str) -> list[str]:
    """Tokenize text into normalized lowercase search terms."""
    return _TOKEN_RE.findall(text.lower())


def chunk_text(text: str, *, max_words: int = 80, overlap_words: int = 16) -> list[str]:
    """Split text into overlapping word-boundary chunks preserving meaning."""
    words = text.split()
    if not words:
        return []
    if len(words) <= max_words:
        return [" ".join(words)]
    chunks: list[str] = []
    step = max(1, max_words - overlap_words)
    for start in range(0, len(words), step):
        part = words[start : start + max_words]
        chunks.append(" ".join(part))
        if start + max_words >= len(words):
            break
    return chunks


def _add_hashed_feature(vec: list[float], feat: str, weight: float, dims: int) -> None:
    digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
    idx = int.from_bytes(digest[:4], "little") % dims
    sign = 1.0 if (digest[4] & 1) == 0 else -1.0
    vec[idx] += sign * weight


def hash_embed(text: str, dims: int = 384) -> list[float]:
    """Generate L2-normalized 384-d semantic+subword hybrid vector (pgvector VECTOR(384)).

    Combines token unigrams, word bigrams, character 4-grams for morphology resilience,
    and concept cluster anchors so paraphrased queries match cleanly without GPU dependencies.
    """
    vec = [0.0] * dims
    tokens = tokenize(text)
    if not tokens:
        return vec

    for tok in tokens:
        _add_hashed_feature(vec, tok, 1.0, dims)
        if len(tok) >= 5:
            for i in range(len(tok) - 3):
                _add_hashed_feature(vec, f"c4:{tok[i : i + 4]}", 0.35, dims)

    for i in range(len(tokens) - 1):
        _add_hashed_feature(vec, f"{tokens[i]}_{tokens[i + 1]}", 1.2, dims)

    tok_set = set(tokens)
    for bridge_terms, tag in _SEMANTIC_BRIDGES:
        if tok_set & bridge_terms:
            _add_hashed_feature(vec, tag, 0.75, dims)

    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0:
        vec = [round(v / norm, 6) for v in vec]
    return vec


def _l2_normalize(values: list[float], dims: int = 384) -> list[float]:
    trimmed = [float(v) for v in values[:dims]]
    if len(trimmed) < dims:
        trimmed.extend([0.0] * (dims - len(trimmed)))
    norm = math.sqrt(sum(v * v for v in trimmed))
    if norm <= 0:
        return trimmed
    return [round(v / norm, 6) for v in trimmed]


class EmbeddingProvider:
    """Pluggable 384-d dense embedding provider (local hybrid or hosted Gemini embeddings)."""

    def __init__(
        self,
        *,
        settings: BaseServiceSettings | None = None,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._http = http_client

    @property
    def active_model_name(self) -> str:
        if (
            self._settings.embedding_provider.strip().lower() == "gemini"
            and self._settings.gemini_api_key.strip()
        ):
            return self._settings.gemini_embedding_model
        return self._settings.embedding_model

    async def embed_text(self, text: str, *, is_query: bool = False) -> tuple[list[float], str]:
        vectors, model_used = await self.embed_batch([text], is_query=is_query)
        return vectors[0], model_used

    async def embed_batch(
        self,
        texts: list[str],
        *,
        is_query: bool = False,
    ) -> tuple[list[list[float]], str]:
        if not texts:
            return [], self.active_model_name

        provider = self._settings.embedding_provider.strip().lower()
        api_key = self._settings.gemini_api_key.strip()
        if provider == "gemini" and api_key:
            try:
                vecs = await self._call_gemini_batch(texts, api_key=api_key, is_query=is_query)
                return vecs, self._settings.gemini_embedding_model
            except Exception as exc:
                debug_log(
                    "M6_EMBED",
                    "FALLBACK_LOCAL",
                    "Hosted embedding failed; falling back cleanly to deterministic 384-d vectors",
                    debug=self._settings.debug,
                    error=str(exc),
                )

        return [hash_embed(t) for t in texts], self._settings.embedding_model

    async def _call_gemini_batch(
        self,
        texts: list[str],
        *,
        api_key: str,
        is_query: bool,
    ) -> list[list[float]]:
        model = self._settings.gemini_embedding_model
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model}:batchEmbedContents?key={api_key}"
        )
        task_type = "RETRIEVAL_QUERY" if is_query else "RETRIEVAL_DOCUMENT"
        out: list[list[float]] = []

        # Gemini batchEmbedContents allows up to 100 requests per batch
        for start in range(0, len(texts), 100):
            slice_texts = texts[start : start + 100]
            body: dict[str, Any] = {
                "requests": [
                    {
                        "model": f"models/{model}",
                        "content": {"parts": [{"text": t[:4000]}]},
                        "taskType": task_type,
                        "outputDimensionality": 384,
                    }
                    for t in slice_texts
                ]
            }
            if self._http is not None:
                resp = await self._http.post(url, json=body, timeout=20.0)
            else:
                async with httpx.AsyncClient(timeout=20.0) as client:
                    resp = await client.post(url, json=body)
            resp.raise_for_status()
            embeddings = resp.json().get("embeddings") or []
            if len(embeddings) != len(slice_texts):
                raise RuntimeError("Mismatched Gemini batch embedding count")
            for item in embeddings:
                out.append(_l2_normalize(item.get("values") or [], dims=384))
        return out


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if len(a) != len(b):
        return 0.0
    return sum(x * y for x, y in zip(a, b, strict=True))


def bm25_like_score(query_tokens: list[str], doc_text: str, avg_len: float = 60.0) -> float:
    """Compute crisp BM25-style lexical relevance score for exact product/term hits."""
    if not query_tokens:
        return 0.0
    doc_tokens = tokenize(doc_text)
    if not doc_tokens:
        return 0.0
    tf = Counter(doc_tokens)
    dl = len(doc_tokens)
    k1 = 1.5
    b = 0.75
    score = 0.0
    for qt in set(query_tokens):
        f = tf.get(qt, 0)
        if f > 0:
            score += (f * (k1 + 1.0)) / (f + k1 * (1.0 - b + b * (dl / max(1.0, avg_len))))
    # Exact substring boost for product names
    q_joined = " ".join(query_tokens)
    if q_joined and q_joined in doc_text.lower():
        score += 1.5
    return score
