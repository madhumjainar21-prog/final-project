"""Validate vector_store.py against the INSTALLED chromadb + langchain-chroma,
without any network / model download, by injecting a tiny deterministic local
embedding. This proves the Chroma API surface the code targets (add_texts, get,
delete, per-category similarity_search_with_relevance_scores, metadata filters)
still matches the resolved library versions.

Run from backend/:  python -m scripts.chroma_api_check
"""
from __future__ import annotations

import math
import os
import tempfile

# Point Chroma at a throwaway dir BEFORE importing app (settings is cached).
os.environ["CHROMA_PERSIST_DIR"] = tempfile.mkdtemp(prefix="chroma_apitest_")
os.environ.setdefault("CHROMA_COLLECTION", "apitest_chunks")

from langchain_core.embeddings import Embeddings  # noqa: E402

from app.config import CATEGORIES  # noqa: E402
from app.services import langchain_pipeline, scoring, vector_store  # noqa: E402
from app.services.langchain_pipeline import split_into_categories  # noqa: E402

# A small keyword vocabulary → deterministic bag-of-words embeddings. Enough for
# meaningful cosine similarity so the "strong >= weak" ordering holds, with zero
# external dependencies.
VOCAB = [
    "python", "fastapi", "chromadb", "mongodb", "rest", "api", "vector", "database",
    "docker", "kubernetes", "aws", "postgresql", "redis", "senior", "backend",
    "engineer", "experience", "years", "computer", "science", "bachelor", "javascript",
    "react", "node", "frontend", "flask", "sql",
]


class DummyEmbeddings(Embeddings):
    def _vec(self, text: str) -> list[float]:
        low = text.lower()
        v = [float(low.count(tok)) for tok in VOCAB]
        norm = math.sqrt(sum(x * x for x in v))
        if norm == 0:
            return [1.0 / math.sqrt(len(VOCAB))] * len(VOCAB)
        return [x / norm for x in v]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vec(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vec(text)


RESUME_STRONG = (
    "Skills: Python FastAPI ChromaDB MongoDB REST API vector database. "
    "Experience: senior backend engineer 6 years. Technology: Docker Kubernetes AWS PostgreSQL. "
    "Role: Senior Backend Engineer. Education: Bachelor Computer Science."
)
RESUME_WEAK = (
    "Skills: JavaScript React Node frontend. Experience: 8 years frontend. "
    "Technology: React Node SQL. Role: Frontend Engineer. Education: Bachelor."
)
JD = (
    "Role: Senior Backend Engineer. Skills: Python FastAPI REST API ChromaDB MongoDB vector database. "
    "Experience: senior backend 5 years. Technology: Docker Kubernetes AWS PostgreSQL. "
    "Education: Bachelor Computer Science."
)


def check(cond: bool, label: str) -> None:
    print(f"  [{'PASS' if cond else 'FAIL'}] {label}")
    if not cond:
        raise SystemExit(f"Chroma API check FAILED at: {label}")


def main() -> None:
    # Inject the deterministic embedding so get_vectorstore() uses it.
    langchain_pipeline._embeddings = DummyEmbeddings()

    jd = split_into_categories(JD)
    print("1) store_employee_chunks against real chromadb/langchain-chroma...")
    n1 = vector_store.store_employee_chunks("E-STRONG", "Strong Match", split_into_categories(RESUME_STRONG))
    n2 = vector_store.store_employee_chunks("E-WEAK", "Weak Match", split_into_categories(RESUME_WEAK))
    check(n1 == 5 and n2 == 5, "stored 5 chunks per employee")

    print("2) get_employee_extracted round-trips stored chunks...")
    extracted = vector_store.get_employee_extracted("E-STRONG")
    check(extracted is not None and set(extracted) == set(CATEGORIES), "extracted chunks retrievable")

    print("3) per-category similarity_search_with_relevance_scores across pool...")
    pool = vector_store.category_scores_across_pool(jd)
    check("E-STRONG" in pool and "E-WEAK" in pool, "both employees retrieved")
    all_sims = [s for e in pool.values() for s in e["sims"].values()]
    check(all(0.0 <= s <= 1.0 for s in all_sims), "relevance scores clamped to 0..1")

    print("4) weighted Vector Score ordering...")
    vs_strong = scoring.compute_vector_score(pool["E-STRONG"]["sims"])
    vs_weak = scoring.compute_vector_score(pool["E-WEAK"]["sims"])
    print(f"     Strong={vs_strong}  Weak={vs_weak}")
    check(vs_strong >= vs_weak, "strong candidate outranks weak on Vector Score")

    print("5) metadata-filtered top_chunks_for_employee ($and filter)...")
    chunks = vector_store.top_chunks_for_employee("E-STRONG", jd, 1)
    check(any(chunks[c] for c in CATEGORIES), "retrieved candidate chunks via metadata filter")

    print("6) delete-before-insert re-indexing removes old chunks...")
    vector_store.delete_employee_chunks("E-STRONG")
    check(vector_store.get_employee_extracted("E-STRONG") is None, "chunks deleted on re-index")

    print("\nCHROMA API CHECK PASSED — vector_store works against the installed libs.")


if __name__ == "__main__":
    main()
