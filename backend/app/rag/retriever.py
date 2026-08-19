"""Retrieve the most relevant policy sections for a user question."""

from __future__ import annotations

from app.models.schemas import PolicyChunk
from app.rag.embeddings import tokenize
from app.rag.vectorstore import query_chunks

MIN_RELEVANCE = 0.08
STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "by",
    "do",
    "does",
    "for",
    "from",
    "have",
    "how",
    "i",
    "is",
    "my",
    "of",
    "or",
    "the",
    "to",
    "what",
    "with",
}


def retrieve_policy(question: str, k: int = 3) -> list[PolicyChunk]:
    hits = query_chunks(question, k=k)
    if not hits:
        return []

    query_tokens = {token for token in tokenize(question) if token not in STOPWORDS}
    ranked: list[tuple[float, PolicyChunk]] = []
    for hit in hits:
        score = float(hit.get("score") or 0.0)
        text_tokens = set(tokenize(f"{hit['section']} {hit['content']}"))
        lexical = float(len(query_tokens & text_tokens))
        combined = score + 0.35 * lexical
        if combined < MIN_RELEVANCE and lexical < 1:
            continue
        ranked.append(
            (
                combined,
                PolicyChunk(
                    section=hit["section"],
                    content=hit["content"],
                    source=hit["source"],
                    score=combined,
                ),
            )
        )

    ranked.sort(key=lambda item: item[0], reverse=True)
    if not ranked:
        return []

    top_score = ranked[0][0]
    selected = [ranked[0][1]]
    for score, chunk in ranked[1:]:
        if score >= top_score * 0.9 and len(selected) < 2:
            selected.append(chunk)
    return selected
