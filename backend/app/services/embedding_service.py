"""Embedding generation with a configurable provider.

Providers:
  * ``openai``  - any OpenAI-compatible /embeddings endpoint (OpenAI, Azure
    compat gateways, self-hosted vLLM, etc.) configured through env vars.
  * ``local``   - deterministic hashed bag-of-words embeddings used when no
    API key is configured, so the retrieval pipeline is fully functional and
    testable offline. Semantic quality is limited and this is surfaced to the
    user through the config endpoint.
"""

import hashlib
import math
import re

import httpx

from app.core.config import settings

_TOKEN_RE = re.compile(r"[a-z0-9]+")


class EmbeddingError(RuntimeError):
    pass


def _local_embedding(text: str) -> list[float]:
    dim = settings.EMBEDDING_DIM
    vec = [0.0] * dim
    tokens = _TOKEN_RE.findall(text.lower())
    grams = tokens + [f"{a} {b}" for a, b in zip(tokens, tokens[1:])]
    for gram in grams:
        digest = hashlib.blake2b(gram.encode("utf-8"), digest_size=8).digest()
        idx = int.from_bytes(digest, "big") % dim
        vec[idx] += 1.0
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


def _openai_embeddings(texts: list[str]) -> list[list[float]]:
    url = f"{settings.EMBEDDING_BASE_URL.rstrip('/')}/embeddings"
    headers = {"Authorization": f"Bearer {settings.embedding_api_key}"}
    payload = {"model": settings.EMBEDDING_MODEL, "input": texts}
    try:
        response = httpx.post(url, json=payload, headers=headers, timeout=60.0)
        response.raise_for_status()
        body = response.json()
    except httpx.HTTPError as exc:  # network / HTTP failures
        raise EmbeddingError(f"Embedding provider request failed: {exc}") from exc
    try:
        data = sorted(body["data"], key=lambda item: item["index"])
        vectors = [item["embedding"] for item in data]
    except (KeyError, TypeError, IndexError) as exc:
        raise EmbeddingError("Malformed embedding provider response") from exc
    for vector in vectors:
        if len(vector) != settings.EMBEDDING_DIM:
            raise EmbeddingError(
                "Provider returned embeddings of dimension "
                f"{len(vector)} but EMBEDDING_DIM is {settings.EMBEDDING_DIM}"
            )
    return vectors


def embed_texts(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    if settings.embedding_provider_effective == "openai":
        return _openai_embeddings(texts)
    return [_local_embedding(text) for text in texts]


def embed_question(question: str) -> list[float]:
    return embed_texts([question])[0]


def provider_status() -> dict:
    return {
        "embedding_provider": settings.embedding_provider_effective,
        "embedding_model": settings.EMBEDDING_MODEL
        if settings.embedding_provider_effective == "openai"
        else "local-hashed-fallback",
        "embedding_dim": settings.EMBEDDING_DIM,
    }
