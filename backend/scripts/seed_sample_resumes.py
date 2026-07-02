"""OPTIONAL: index synthetic resumes for the demo employees straight into
ChromaDB, so HR matching returns a full Top-5 without manually uploading five
files. Real employee uploads go through /employee/resume in the app.

Run from backend/ (after seed_users.py):  python -m scripts.seed_sample_resumes

This uses the SAME LangChain split + embedding + Chroma store path as the app.
"""
from __future__ import annotations

from app.services.langchain_pipeline import split_into_categories
from app.services.vector_store import store_employee_chunks

SAMPLE_RESUMES: list[dict] = [
    {
        "employee_id": "123456", "employee_name": "John Smith",
        "text": """Professional Summary
Senior Backend Engineer with 6.5 years building high-throughput services.

Skills
Python, FastAPI, ChromaDB, MongoDB, REST API design, vector databases.

Experience
Backend Engineer (3 years) then Senior Backend Engineer (3.5 years). Led design of
RAG retrieval services and scaled APIs to millions of requests.

Role
Senior Backend Engineer, directly leading backend architecture.

Technology
Docker, Kubernetes, AWS, PostgreSQL, Redis, CI/CD pipelines.

Education
B.Tech in Computer Science, Anna University.""",
    },
    {
        "employee_id": "234567", "employee_name": "Alice Brown",
        "text": """Summary
Backend Engineer with 5 years of experience across API platforms.

Skills
FastAPI, MongoDB, Python, REST APIs, some ChromaDB exposure on one project.

Experience
5 years as Backend Engineer delivering microservices and data pipelines.

Role
Backend Engineer with a clear upward trajectory toward senior scope.

Technology
Docker, PostgreSQL, limited Kubernetes, GitHub Actions.

Education
B.Sc in Information Technology.""",
    },
    {
        "employee_id": "345678", "employee_name": "David Wilson",
        "text": """Summary
Backend Engineer with 7 years, strong in Python and REST API design.

Skills
Python, REST API design, SQL, some exposure to vector databases.

Experience
7 years, mostly on monolithic architectures, with cross-team leadership.

Role
Backend Engineer with cross-team leadership responsibilities.

Technology
AWS, PostgreSQL, minimal ChromaDB and containerization exposure.

Education
B.E in Computer Science.""",
    },
    {
        "employee_id": "456789", "employee_name": "Emma White",
        "text": """Summary
Backend Developer with 4 years and fast-growing scope.

Skills
Python, MongoDB, Flask (more than FastAPI), API development.

Experience
4 years building web backends, slightly below the ideal range but growing.

Role
Backend Developer, one step below the target senior role.

Technology
Docker; newer to Kubernetes and cloud-native patterns.

Education
M.Sc in Computer Applications.""",
    },
    {
        "employee_id": "567890", "employee_name": "Michael Lee",
        "text": """Summary
Full Stack Engineer with 8 years across web and services.

Skills
Python, API design; ChromaDB and FastAPI are not part of the toolkit.

Experience
8 years, the most senior in the pool, largely in adjacent full-stack roles.

Role
Full Stack Engineer, adjacent to a backend-specialist opening.

Technology
AWS, Docker, SQL databases, JavaScript frontends.

Education
B.Tech in Electronics and Communication.""",
    },
]


def main() -> None:
    for r in SAMPLE_RESUMES:
        cats = split_into_categories(r["text"])
        n = store_employee_chunks(r["employee_id"], r["employee_name"], cats)
        print(f"  indexed {r['employee_name']:14s} ({r['employee_id']}) -> {n} chunks")
    print("Done. Sample resumes indexed into ChromaDB.")


if __name__ == "__main__":
    main()
