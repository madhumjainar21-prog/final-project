"""ChromaDB vector store, accessed exclusively through LangChain's Chroma
integration (PRD v4.0 Sec 16).

ChromaDB stores resume chunk embeddings and executes ALL similarity search.
Gemini has no role in this layer. ChromaDB never stores original files or Final
Scores. On resume update, prior chunks for an employee_id are deleted before the
new content is inserted (delete-before-insert / re-indexing, PRD Sec 16.4).
"""
from __future__ import annotations

import os

from app.config import CATEGORIES, settings
from app.logging_config import get_logger, log_event
from app.services.langchain_pipeline import bound_chunk, get_embeddings

logger = get_logger("vector_store")

_vectorstore = None


def get_vectorstore():
    """Return a cached LangChain Chroma vector store (cosine space)."""
    global _vectorstore
    if _vectorstore is None:
        from langchain_chroma import Chroma

        os.makedirs(settings.chroma_persist_dir, exist_ok=True)
        _vectorstore = Chroma(
            collection_name=settings.chroma_collection,
            embedding_function=get_embeddings(),
            persist_directory=settings.chroma_persist_dir,
            collection_metadata={"hnsw:space": "cosine"},
        )
        log_event(logger, "chroma initialized", dir=settings.chroma_persist_dir,
                  collection=settings.chroma_collection)
    return _vectorstore


def _chunk_id(employee_id: str, category: str) -> str:
    return f"{employee_id}::{category}"


def delete_employee_chunks(employee_id: str) -> None:
    """Delete all chunks/embeddings for an employee_id (re-indexing step)."""
    vs = get_vectorstore()
    ids = [_chunk_id(employee_id, cat) for cat in CATEGORIES]
    vs.delete(ids=ids)
    # Defensive: also delete by metadata filter in case ids drifted.
    try:
        vs._collection.delete(where={"employee_id": employee_id})  # noqa: SLF001
    except Exception:  # noqa: BLE001
        pass
    log_event(logger, "deleted employee chunks", employee_id=employee_id)


def store_employee_chunks(
    employee_id: str, employee_name: str, category_texts: dict[str, str]
) -> int:
    """Delete-before-insert the 5 category chunks for an employee.

    Metadata per chunk: employee_id, employee_name, chunk_type (PRD Sec 16.1).
    Returns the number of chunks stored.
    """
    delete_employee_chunks(employee_id)

    texts: list[str] = []
    metadatas: list[dict] = []
    ids: list[str] = []
    for cat in CATEGORIES:
        content = bound_chunk(category_texts.get(cat, "").strip())
        if not content:
            continue
        texts.append(content)
        metadatas.append(
            {"employee_id": employee_id, "employee_name": employee_name, "chunk_type": cat}
        )
        ids.append(_chunk_id(employee_id, cat))

    vs = get_vectorstore()
    vs.add_texts(texts=texts, metadatas=metadatas, ids=ids)
    log_event(logger, "stored employee chunks", employee_id=employee_id, chunks=len(texts))
    return len(texts)


def category_scores_across_pool(
    jd_category_texts: dict[str, str], pool_limit: int = 5000
) -> dict[str, dict]:
    """For each category, run similarity search across ALL employees.

    Returns {employee_id: {"name": str, "sims": {category: cosine_sim(0..1)}}}.
    Similarity search is executed inside ChromaDB via the LangChain retriever —
    never by Gemini.
    """
    vs = get_vectorstore()
    per_employee: dict[str, dict] = {}

    for cat in CATEGORIES:
        query = jd_category_texts.get(cat, "").strip()
        if not query:
            continue
        results = vs.similarity_search_with_relevance_scores(
            query, k=pool_limit, filter={"chunk_type": cat}
        )
        for doc, score in results:
            emp_id = doc.metadata.get("employee_id")
            if not emp_id:
                continue
            # Cosine space: relevance score == cosine similarity. Clamp to [0,1].
            sim = max(0.0, min(1.0, float(score)))
            entry = per_employee.setdefault(
                emp_id,
                {"name": doc.metadata.get("employee_name", emp_id),
                 "sims": {c: 0.0 for c in CATEGORIES}},
            )
            # Keep the best chunk similarity for this category.
            if sim > entry["sims"][cat]:
                entry["sims"][cat] = sim

    log_event(logger, "category similarity computed", employees=len(per_employee))
    return per_employee


def top_chunks_for_employee(
    employee_id: str, jd_category_texts: dict[str, str], k_per_category: int
) -> dict[str, list[str]]:
    """Retrieve the most relevant chunks for a single employee, per category.

    Used to build the Gemini payload — never the full resume (PRD Sec 19.1).
    """
    vs = get_vectorstore()
    out: dict[str, list[str]] = {}
    for cat in CATEGORIES:
        query = jd_category_texts.get(cat, "").strip() or cat
        results = vs.similarity_search(
            query,
            k=k_per_category,
            filter={"$and": [{"employee_id": employee_id}, {"chunk_type": cat}]},
        )
        out[cat] = [d.page_content for d in results]
    return out


def get_employee_extracted(employee_id: str) -> dict[str, str] | None:
    """Return the stored per-category chunk text for an employee (read-only)."""
    vs = get_vectorstore()
    got = vs.get(ids=[_chunk_id(employee_id, cat) for cat in CATEGORIES])
    docs = got.get("documents") or []
    metas = got.get("metadatas") or []
    if not docs:
        return None
    extracted = {cat: "" for cat in CATEGORIES}
    for text, meta in zip(docs, metas):
        ct = (meta or {}).get("chunk_type")
        if ct in extracted:
            extracted[ct] = text
    return extracted


def count_employees() -> int:
    """Count distinct employees with stored chunks (for dashboard stats)."""
    vs = get_vectorstore()
    try:
        got = vs.get(include=["metadatas"])
    except Exception:  # noqa: BLE001
        return 0
    metas = got.get("metadatas") or []
    return len({(m or {}).get("employee_id") for m in metas if m})
