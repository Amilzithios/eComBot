"""
retriever.py — RAG retrieval layer over ChromaDB.

Provides:
    retrieve_products(query, top_k) → list of product context strings
    retrieve_faq(query, top_k) → list of FAQ answer strings
    retrieve(query, top_k) → combined results with source tags
"""
from __future__ import annotations

import chromadb
from chromadb.utils import embedding_functions

from src.config.settings import settings
from src.rag.embed_catalog import (
    FAQ_COLLECTION,
    PRODUCTS_COLLECTION,
    _get_client,
    _embedding_fn,
    run as index_all,
)

_client: chromadb.Client | None = None

FALLBACK_RESPONSE = (
    "I'm sorry, I don't have enough information in my knowledge base to answer that accurately. "
    "Please contact our support team at support@ecombot.in for assistance."
)

SIMILARITY_THRESHOLD = 1.2  # cosine distance; lower = more similar


def _ensure_client() -> chromadb.Client:
    global _client
    if _client is None:
        _client = _get_client()
        # Auto-index if collections don't exist
        try:
            _client.get_collection(PRODUCTS_COLLECTION)
        except Exception:
            index_all()
    return _client


def retrieve_products(query: str, top_k: int | None = None) -> list[dict]:
    """Return top-k product matches for a query."""
    k = top_k or settings.rag_top_k
    client = _ensure_client()
    try:
        col = client.get_collection(
            name=PRODUCTS_COLLECTION, embedding_function=_embedding_fn()
        )
        results = col.query(query_texts=[query], n_results=min(k, col.count()))
        hits = []
        for doc, meta, dist in zip(
            results["documents"][0],
            results["metadatas"][0],
            results["distances"][0],
        ):
            if dist <= SIMILARITY_THRESHOLD:
                hits.append({"content": doc, "metadata": meta, "distance": dist, "source": "product_catalog"})
        return hits
    except Exception as e:
        return []


def retrieve_faq(query: str, top_k: int | None = None) -> list[dict]:
    """Return top-k FAQ matches for a query."""
    k = top_k or settings.rag_top_k
    client = _ensure_client()
    try:
        col = client.get_collection(
            name=FAQ_COLLECTION, embedding_function=_embedding_fn()
        )
        results = col.query(query_texts=[query], n_results=min(k, col.count()))
        hits = []
        for doc, meta, dist in zip(
            results["documents"][0],
            results["metadatas"][0],
            results["distances"][0],
        ):
            if dist <= SIMILARITY_THRESHOLD:
                hits.append({"content": doc, "metadata": meta, "distance": dist, "source": "faq"})
        return hits
    except Exception as e:
        return []


def retrieve(query: str, top_k: int | None = None) -> dict:
    """
    Combined retrieval from both products and FAQ.

    Returns:
        {
            "context": str,           # formatted context for the LLM prompt
            "sources": list[str],     # source tags: ["product_catalog", "faq"]
            "has_results": bool,      # False if no relevant hits found
            "fallback": str | None,   # graceful fallback message if no results
        }
    """
    product_hits = retrieve_products(query, top_k)
    faq_hits = retrieve_faq(query, top_k)
    all_hits = product_hits + faq_hits

    if not all_hits:
        return {
            "context": "",
            "sources": [],
            "has_results": False,
            "fallback": FALLBACK_RESPONSE,
        }

    # Build context block
    context_parts = []
    sources = set()
    for hit in sorted(all_hits, key=lambda h: h["distance"]):
        context_parts.append(f"[Source: {hit['source']}]\n{hit['content']}")
        sources.add(hit["source"])

    return {
        "context": "\n\n---\n\n".join(context_parts),
        "sources": list(sources),
        "has_results": True,
        "fallback": None,
    }
