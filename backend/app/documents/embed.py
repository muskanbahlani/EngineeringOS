"""Turns text into embeddings: lists of numbers that stand for its meaning.

Texts with a similar meaning get similar numbers. The model runs in the "embeddings"
container on this computer.
"""

from typing import Any

import httpx

from app.config import settings
from app.connectors.http import ApiClient, SourceError

# Saved with every chunk, because numbers from two models cannot be compared.
EMBEDDING_MODEL = "embeddinggemma-300m-q8_0"
DIMENSIONS = 768
BATCH = 16  # texts in one request


class EmbeddingClient(ApiClient):
    request_seconds = 90
    total_seconds = 120

    def _explain(self, response: httpx.Response) -> str | None:
        if response.is_success:
            return None
        return f"{self.name} has a problem (error {response.status_code})."


def embed_question(text: str) -> list[float]:
    # The model was trained with these exact words in front of the text.
    return embed([f"task: search result | query: {text}"])[0]


def embed_chunks(about: str, texts: list[str]) -> list[list[float]]:
    return embed([f"title: {about or 'none'} | text: {text}" for text in texts])


def embed(texts: list[str]) -> list[list[float]]:
    vectors: list[list[float]] = []
    for start in range(0, len(texts), BATCH):
        batch = texts[start : start + BATCH]
        with EmbeddingClient(
            "The document search", base_url=settings.embeddings_url
        ) as api:
            answer = api.post_json("/v1/embeddings", {"input": batch})
        vectors += read_vectors(answer, len(batch))
    return vectors


def read_vectors(answer: Any, expected: int) -> list[list[float]]:
    try:
        items = sorted(answer["data"], key=lambda item: item["index"])
        vectors = [item["embedding"] for item in items]
        ok = len(vectors) == expected and all(len(v) == DIMENSIONS for v in vectors)
    except (KeyError, TypeError):
        ok = False
    if not ok:
        raise SourceError("The document search gave an answer of the wrong shape.")
    return vectors
