"""Network-free smoke test of the local RAG path (no MongoDB / no Gemini).

Run from backend/:  python -m scripts.smoke_test

Exercises: LangChain 5-category splitter -> HuggingFace embeddings -> ChromaDB
store (delete-before-insert) -> per-category cosine similarity retrieval ->
weighted Vector Score -> Top-K chunk retrieval -> re-index delete verification.

The first run downloads the embedding model (~90 MB), then caches it.
"""
from __future__ import annotations

import sys

from app.config import CATEGORIES
from app.services import scoring, vector_store
from app.services.langchain_pipeline import split_into_categories

RESUME_STRONG = """Senior Backend Engineer
Skills: Python, FastAPI, ChromaDB, MongoDB, REST API design, vector databases.
Experience: 6.5 years backend engineering, 3.5 years senior, scaled RAG APIs.
Role: Senior Backend Engineer leading backend architecture.
Technology: Docker, Kubernetes, AWS, PostgreSQL, Redis, CI/CD.
Education: B.Tech Computer Science, Anna University.
"""

RESUME_WEAK = """Full Stack Engineer
Skills: JavaScript, HTML, CSS, some Python.
Experience: 8 years mostly frontend and adjacent full-stack work.
Role: Full Stack Engineer.
Technology: React, Node.js, MySQL.
Education: B.Tech Electronics and Communication.
"""

JD = """Senior Backend Engineer
Role: Senior Backend Engineer owning retrieval-augmented backend services.
Skills: Python, FastAPI, REST API design, ChromaDB, MongoDB, vector databases.
Experience: 5+ years backend, including senior-level API scaling.
Technology: Docker, Kubernetes, AWS, PostgreSQL, CI/CD.
Education: Bachelor's in Computer Science.
"""


def check(cond: bool, label: str) -> None:
    print(f"  [{'PASS' if cond else 'FAIL'}] {label}")
    if not cond:
        raise SystemExit(f"Smoke test FAILED at: {label}")


def main() -> None:
    print("1) Splitting resume/JD into 5 categories via LangChain...")
    strong_cats = split_into_categories(RESUME_STRONG)
    weak_cats = split_into_categories(RESUME_WEAK)
    jd_cats = split_into_categories(JD)
    check(set(strong_cats) == set(CATEGORIES), "resume split yields all 5 categories")
    check(all(jd_cats[c].strip() for c in CATEGORIES), "JD split yields non-empty categories")

    print("2) Embedding + storing 2 employees in ChromaDB (delete-before-insert)...")
    n1 = vector_store.store_employee_chunks("E-STRONG", "Strong Match", strong_cats)
    n2 = vector_store.store_employee_chunks("E-WEAK", "Weak Match", weak_cats)
    check(n1 == 5 and n2 == 5, "each employee stored 5 category chunks")

    print("3) Per-category cosine similarity across the pool...")
    pool = vector_store.category_scores_across_pool(jd_cats)
    check("E-STRONG" in pool and "E-WEAK" in pool, "both employees retrieved")

    print("4) Weighted Vector Score (deterministic, local)...")
    vs_strong = scoring.compute_vector_score(pool["E-STRONG"]["sims"])
    vs_weak = scoring.compute_vector_score(pool["E-WEAK"]["sims"])
    print(f"     Strong={vs_strong}  Weak={vs_weak}")
    check(0 <= vs_weak <= vs_strong <= 10, "strong candidate scores >= weak, both in 0..10")
    cat_scores = scoring.to_category_scores(pool["E-STRONG"]["sims"])
    check(all(0 <= v <= 100 for v in cat_scores.values()), "category_scores scaled 0..100")

    print("5) Top-K chunk retrieval for the Gemini payload...")
    chunks = vector_store.top_chunks_for_employee("E-STRONG", jd_cats, 1)
    check(any(chunks[c] for c in CATEGORIES), "retrieved at least one chunk per candidate")

    print("6) Re-index delete verification...")
    vector_store.delete_employee_chunks("E-STRONG")
    vector_store.delete_employee_chunks("E-WEAK")
    check(vector_store.get_employee_extracted("E-STRONG") is None, "chunks deleted on re-index")

    print("\nSMOKE TEST PASSED — local RAG path (split/embed/Chroma/score) works.")


if __name__ == "__main__":
    try:
        main()
    except SystemExit as e:
        print(e)
        sys.exit(1)
