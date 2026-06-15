"""
embed_catalog.py — Index product catalog and FAQ into ChromaDB.

Usage:
    python -m src.rag.embed_catalog          # index both collections
    python -m src.rag.embed_catalog --reset  # drop + re-index

Collections created:
    ecombot_products  — product catalog
    ecombot_faq       — FAQ knowledge base
"""
import argparse
import json
import os
from pathlib import Path

import chromadb
from chromadb.utils import embedding_functions

from src.config.settings import settings

DATA_DIR = Path(__file__).parent / "data"
PRODUCTS_FILE = DATA_DIR / "products.json"
FAQ_FILE = DATA_DIR / "faq.json"

PRODUCTS_COLLECTION = "ecombot_products"
FAQ_COLLECTION = "ecombot_faq"


def _get_client() -> chromadb.Client:
    if settings.vector_backend == "persistent":
        return chromadb.PersistentClient(path=settings.chroma_persist_dir)
    return chromadb.EphemeralClient()


def _embedding_fn():
    return embedding_functions.DefaultEmbeddingFunction()


def index_products(client: chromadb.Client, reset: bool = False) -> int:
    if reset:
        try:
            client.delete_collection(PRODUCTS_COLLECTION)
        except Exception:
            pass

    col = client.get_or_create_collection(
        name=PRODUCTS_COLLECTION,
        embedding_function=_embedding_fn(),
        metadata={"hnsw:space": "cosine"},
    )

    with open(PRODUCTS_FILE, "r") as f:
        products = json.load(f)

    documents, ids, metadatas = [], [], []
    for p in products:
        specs_text = " | ".join(f"{k}: {v}" for k, v in p.get("specs", {}).items())
        doc = (
            f"{p['name']} — {p['category']} — ₹{p['price']:.0f}\n"
            f"Description: {p['description']}\n"
            f"Specs: {specs_text}"
        )
        documents.append(doc)
        ids.append(p["product_id"])
        metadatas.append(
            {
                "product_id": p["product_id"],
                "name": p["name"],
                "price": p["price"],
                "category": p["category"],
                "in_stock": str(p.get("in_stock", True)),
            }
        )

    col.upsert(documents=documents, ids=ids, metadatas=metadatas)
    print(f"[embed_catalog] ✅ Indexed {len(documents)} products → '{PRODUCTS_COLLECTION}'")
    return len(documents)


def index_faq(client: chromadb.Client, reset: bool = False) -> int:
    if reset:
        try:
            client.delete_collection(FAQ_COLLECTION)
        except Exception:
            pass

    col = client.get_or_create_collection(
        name=FAQ_COLLECTION,
        embedding_function=_embedding_fn(),
        metadata={"hnsw:space": "cosine"},
    )

    with open(FAQ_FILE, "r") as f:
        faqs = json.load(f)

    documents, ids, metadatas = [], [], []
    for faq in faqs:
        doc = f"Q: {faq['question']}\nA: {faq['answer']}"
        documents.append(doc)
        ids.append(faq["id"])
        metadatas.append({"id": faq["id"], "category": faq.get("category", "general")})

    col.upsert(documents=documents, ids=ids, metadatas=metadatas)
    print(f"[embed_catalog] ✅ Indexed {len(documents)} FAQs → '{FAQ_COLLECTION}'")
    return len(documents)


def run(reset: bool = False):
    client = _get_client()
    index_products(client, reset=reset)
    index_faq(client, reset=reset)
    return client


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Index eComBot knowledge base into ChromaDB")
    parser.add_argument("--reset", action="store_true", help="Drop and re-create collections")
    args = parser.parse_args()
    run(reset=args.reset)
