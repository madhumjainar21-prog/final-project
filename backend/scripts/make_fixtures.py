"""Generate ready-to-upload sample .docx fixtures (resumes + a job description).

Run from the backend/ directory:  python -m scripts.make_fixtures

Creates files under backend/fixtures/ that you can drag into the app:
  * resume_<name>.docx  -> upload in the Employee Portal
  * jd_senior_backend_engineer.docx -> upload in the HR Portal

The resume content mirrors scripts/seed_sample_resumes.py so the Top-5 ranking
is sensible when you demo the matching flow.
"""
from __future__ import annotations

import os

from docx import Document

FIXTURE_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "fixtures")

# Section headings help the LangChain category splitter assign chunks correctly.
RESUMES: list[dict] = [
    {
        "file": "resume_john_smith.docx",
        "name": "John Smith",
        "title": "Senior Backend Engineer",
        "sections": {
            "Professional Summary": "Senior Backend Engineer with 6.5 years building "
            "high-throughput services and RAG retrieval systems.",
            "Skills": "Python, FastAPI, ChromaDB, MongoDB, REST API design, vector databases, "
            "retrieval-augmented generation.",
            "Experience": "Backend Engineer (3 years) then Senior Backend Engineer (3.5 years). "
            "Led design of RAG retrieval services and scaled APIs to millions of requests per day.",
            "Role": "Senior Backend Engineer leading backend architecture and mentoring engineers.",
            "Technology": "Docker, Kubernetes, AWS, PostgreSQL, Redis, CI/CD pipelines, GitHub Actions.",
            "Education": "B.Tech in Computer Science, Anna University.",
        },
    },
    {
        "file": "resume_alice_brown.docx",
        "name": "Alice Brown",
        "title": "Backend Engineer",
        "sections": {
            "Summary": "Backend Engineer with 5 years across API platforms and data pipelines.",
            "Skills": "FastAPI, MongoDB, Python, REST APIs, with some ChromaDB exposure on one project.",
            "Experience": "5 years as a Backend Engineer delivering microservices and data pipelines.",
            "Role": "Backend Engineer with a clear upward trajectory toward senior scope.",
            "Technology": "Docker, PostgreSQL, limited Kubernetes, GitHub Actions.",
            "Education": "B.Sc in Information Technology.",
        },
    },
    {
        "file": "resume_david_wilson.docx",
        "name": "David Wilson",
        "title": "Backend Engineer",
        "sections": {
            "Summary": "Backend Engineer with 7 years, strong in Python and REST API design.",
            "Skills": "Python, REST API design, SQL, some exposure to vector databases.",
            "Experience": "7 years, mostly on monolithic architectures, with cross-team leadership.",
            "Role": "Backend Engineer with cross-team leadership responsibilities.",
            "Technology": "AWS, PostgreSQL, minimal ChromaDB and containerization exposure.",
            "Education": "B.E in Computer Science.",
        },
    },
    {
        "file": "resume_emma_white.docx",
        "name": "Emma White",
        "title": "Backend Developer",
        "sections": {
            "Summary": "Backend Developer with 4 years and fast-growing scope.",
            "Skills": "Python, MongoDB, Flask (more than FastAPI), API development.",
            "Experience": "4 years building web backends, slightly below the ideal range but growing fast.",
            "Role": "Backend Developer, one step below the target senior role.",
            "Technology": "Docker; newer to Kubernetes and cloud-native patterns.",
            "Education": "M.Sc in Computer Applications.",
        },
    },
    {
        "file": "resume_michael_lee.docx",
        "name": "Michael Lee",
        "title": "Full Stack Engineer",
        "sections": {
            "Summary": "Full Stack Engineer with 8 years across web and services.",
            "Skills": "Python, API design; ChromaDB and FastAPI are not part of the toolkit.",
            "Experience": "8 years, the most senior in the pool, largely in adjacent full-stack roles.",
            "Role": "Full Stack Engineer, adjacent to a backend-specialist opening.",
            "Technology": "AWS, Docker, SQL databases, JavaScript frontends.",
            "Education": "B.Tech in Electronics and Communication.",
        },
    },
]

JOB_DESCRIPTION = {
    "file": "jd_senior_backend_engineer.docx",
    "title": "Senior Backend Engineer",
    "sections": {
        "Role": "Senior Backend Engineer to own the design of retrieval-augmented "
        "backend services for an internal AI platform.",
        "Skills": "Strong Python, FastAPI, REST API design, and hands-on experience with "
        "vector databases such as ChromaDB and document stores like MongoDB.",
        "Experience": "5+ years of backend engineering experience, including time at a "
        "senior level designing and scaling production APIs.",
        "Technology": "Docker, Kubernetes, AWS, PostgreSQL, and modern CI/CD pipelines.",
        "Education": "Bachelor's degree in Computer Science or a related field.",
    },
}


def _write_doc(path: str, heading: str, sections: dict[str, str]) -> None:
    doc = Document()
    doc.add_heading(heading, level=0)
    for title, body in sections.items():
        doc.add_heading(title, level=1)
        doc.add_paragraph(body)
    doc.save(path)


def main() -> None:
    os.makedirs(FIXTURE_DIR, exist_ok=True)
    for r in RESUMES:
        path = os.path.join(FIXTURE_DIR, r["file"])
        _write_doc(path, f"{r['name']} — {r['title']}", r["sections"])
        print(f"  wrote {path}")
    jd_path = os.path.join(FIXTURE_DIR, JOB_DESCRIPTION["file"])
    _write_doc(jd_path, JOB_DESCRIPTION["title"], JOB_DESCRIPTION["sections"])
    print(f"  wrote {jd_path}")
    print(f"Done. Fixtures are in {FIXTURE_DIR}")


if __name__ == "__main__":
    main()
