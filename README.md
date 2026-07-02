# Resume-to-Job Matching Engine (PRD v4.0 — MVP)

Enterprise AI-powered internal mobility platform. An HR user uploads a Job
Description; the system finds the **Top 5** internal employees using a
Retrieval-Augmented Generation (RAG) pipeline **orchestrated by LangChain**:
deterministic local vector retrieval in **ChromaDB**, a locally-computed
weighted **Vector Score**, and **Gemini** for the Final Score + structured,
card-based summary. **MongoDB Atlas** is the source of truth for users, jobs,
and match results.

```
Employee Resume / Job Description
   → LangChain Document Loader (PDF/DOC/DOCX → normalized text)
   → LangChain Text Splitter (5 categories: Skills, Experience, Role, Technology, Education)
   → HuggingFace embeddings (never Gemini)
   → ChromaDB (cosine similarity search via the LangChain retriever)
   → weighted Vector Score (0–10, local, deterministic)
   → Top-K shortlist → Top-K chunk retrieval
   → Gemini (evaluation + Final Score + structured summary, via LangChain)
   → MongoDB Atlas (employee_matches) → rank by Final Score → Top 5 → HR dashboard
```

> ### ⚠️ Authentication is intentionally omitted for this build phase
> There is **no password verification, no JWT/session token, and no RBAC**.
> `POST /auth/login` only *looks up* the user by `user_id` and returns their
> role. The frontend routes by that role as a **UX convenience only** — it is
> not a security boundary. Employee-scoped requests pass `employee_id`
> explicitly. **Real password hashing + session tokens + server-side RBAC MUST
> be added back before any production or multi-user-trust deployment.**

---

## Tech stack

| Layer            | Technology                                                        |
|------------------|-------------------------------------------------------------------|
| Frontend         | ReactJS (JavaScript only), Vite, React Router, Axios              |
| Backend          | FastAPI, Python 3.11+, Uvicorn                                    |
| AI orchestration | LangChain (loaders, splitters, retriever, prompts, parsers, compression) |
| Vector DB        | ChromaDB (persistent), via LangChain's Chroma retriever           |
| Database         | MongoDB Atlas (motor async driver)                                |
| Embeddings       | `sentence-transformers/all-MiniLM-L6-v2` (dedicated — never Gemini) |
| LLM              | Gemini via `langchain-google-genai` (evaluation + summary only)   |

No Docker / containerization — runs directly via `uvicorn` and `npm run dev`.

---

## Prerequisites

- **Python 3.11+**
- **Node.js 18+** and npm
- A **MongoDB Atlas** cluster + connection string (free tier is fine)
- A **Gemini API key** — https://aistudio.google.com/apikey

---

## 1. Backend setup

```powershell
cd backend

# create & activate a virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1          # Windows PowerShell
# source .venv/bin/activate           # macOS / Linux

# install dependencies (declared in pyproject.toml)
pip install -e .

# configure environment
copy .env.example .env                # Windows
# cp .env.example .env                # macOS / Linux
#   → then edit .env and fill in MONGODB_URI and GEMINI_API_KEY
```

### Seed demo data

```powershell
# demo users (employee 123456@cognizant.com, hr 900142@cognizant.com, + extras)
python -m scripts.seed_users

# OPTIONAL but recommended for a full Top-5 demo: index synthetic resumes for
# the extra employees straight into ChromaDB (same LangChain path as the app)
python -m scripts.seed_sample_resumes
```

### Generate sample upload fixtures (optional)

Create ready-to-upload `.docx` resumes + a job description under `backend/fixtures/`
so you can click through the upload flow without hunting for test files:

```powershell
python -m scripts.make_fixtures
```

This writes `resume_<name>.docx` (upload in the Employee Portal) and
`jd_senior_backend_engineer.docx` (upload in the HR Portal). Their content
mirrors the seeded resumes so the ranked Top 5 comes out sensibly.

> The first run downloads the embedding model (~90 MB) and may take a minute.

### Verify the install (no credentials / no network needed)

```powershell
python -m scripts.import_check      # imports the whole app; asserts all 12 routes register
python -m scripts.chroma_api_check  # exercises vector_store against real ChromaDB (dummy embeddings)
python -m scripts.smoke_test        # full local RAG path — downloads the embedding model on first run
```

`import_check` and `chroma_api_check` need neither the internet nor MongoDB/Gemini.
`smoke_test` additionally downloads the embedding model (see the 403 note under
Troubleshooting if you're behind a corporate proxy).

### Run the API

```powershell
uvicorn app.main:app --reload
```

- API root: http://localhost:8000
- Interactive docs: http://localhost:8000/docs
- Health check: http://localhost:8000/health

---

## 2. Frontend setup

```powershell
cd frontend
npm install

# optional — only if the backend is not on http://localhost:8000
copy .env.example .env                # then edit VITE_API_BASE

npm run dev
```

Open http://localhost:5173.

---

## 3. Demo the full flow end to end

1. **Log in as an employee** — click the `123456@cognizant.com` demo row (any
   password), press **Log in**. You land on the Employee Portal.
2. **Upload a resume** — drag a PDF/DOC/DOCX (or click to browse) → **Parse and
   extract resume**. Watch the progress, then check **Extracted information**.
   (Uploading again replaces the old ChromaDB chunks — delete-before-insert.)
3. **Log out**, then **log in as HR** — click `900142@cognizant.com`.
4. **Upload a job description** → **Upload & parse job description** → **Trigger
   candidate matching**. A progress bar polls the async pipeline.
5. **Candidate matches** — the Top 5 appear, ranked by Final Score. Click a row
   for the **Structured summary**, then the **View scoring** tab for the
   per-category progress bars + Vector Score + Final Score.

> If you only uploaded one resume, you'll see one candidate. Run
> `python -m scripts.seed_sample_resumes` to get a full ranked Top 5.

---

## Environment variables (`backend/.env`)

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `MONGODB_URI` | ✅ | — | MongoDB Atlas connection string |
| `MONGODB_DB_NAME` | | `resume_matching` | Database name |
| `GEMINI_API_KEY` | ✅ | — | Gemini API key (evaluation/summary only) |
| `GEMINI_MODEL` | | `gemini-2.0-flash` | Gemini model id |
| `EMBEDDING_MODEL` | | `sentence-transformers/all-MiniLM-L6-v2` | HF embedding model (never Gemini) |
| `CHROMA_PERSIST_DIR` | | `./chroma_store` | ChromaDB persistence dir |
| `CHROMA_COLLECTION` | | `resume_chunks` | Chroma collection name |
| `FILE_STORAGE_DIR` | | `./file_storage` | Original uploaded files only |
| `WEIGHT_SKILLS` | | `0.35` | Skills weight |
| `WEIGHT_EXPERIENCE` | | `0.25` | Experience weight |
| `WEIGHT_TECHNOLOGY` | | `0.20` | Technology weight |
| `WEIGHT_ROLE` | | `0.15` | Role weight |
| `WEIGHT_EDUCATION` | | `0.05` | Education weight |
| `TOP_K_CANDIDATES` | | `20` | Shortlist size sent to Gemini |
| `TOP_N_RESULTS` | | `5` | Final ranked results returned |
| `TOP_K_CHUNKS_PER_CATEGORY` | | `1` | Chunks per category in the Gemini payload |
| `MAX_CHUNK_CHARS` | | `600` | Context-compression cap per chunk |
| `MAX_UPLOAD_MB` | | `10` | Upload size limit |
| `PARSE_MAX_RETRIES` | | `2` | Parse retries before erroring |
| `FRONTEND_ORIGIN` | | `http://localhost:5173` | CORS origin |

Frontend (`frontend/.env`): `VITE_API_BASE` (default `http://localhost:8000`).

Matching weights are read from env at request time, so scoring is configurable
without a code redeploy.

---

## API endpoints (all open — no auth guards)

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/auth/login` | POST | Look up user by `user_id`, return `{ role, employee_id, user_name }` |
| `/employee/resume` | POST | Upload resume (first time); `employee_id` in form |
| `/employee/resume` | PUT | Update/replace resume (delete-before-insert in ChromaDB) |
| `/employee/profile` | GET | Profile + resume status (`?employee_id=`) |
| `/employee/resume/details` | GET | Extracted per-category info (`?employee_id=`) |
| `/hr/jobs` | POST | Upload a JD; `uploaded_by` in form |
| `/hr/jobs` | GET | List uploaded jobs |
| `/hr/jobs/{job_id}/match` | POST | Trigger the async matching pipeline |
| `/hr/jobs/{job_id}/status` | GET | Poll status: `processing` / `completed` / `failed` |
| `/hr/jobs/{job_id}/results` | GET | Top 5 ranked candidates |
| `/hr/jobs/{job_id}/results/{employee_id}` | GET | One candidate's detail |
| `/hr/jobs/{job_id}/scores` | GET | Per-category breakdown (powers "View Scoring") |
| `/hr/dashboard` | GET | Dashboard statistics |

Every response uses the envelope `{ status, data, error }`. Upload endpoints
return distinct error codes: `UNSUPPORTED_FORMAT` (415), `OVERSIZED_FILE` (413),
`PARSING_FAILURE` (422).

---

## Architectural guarantees enforced in code

- **ChromaDB does all retrieval / similarity search** (via the LangChain Chroma
  retriever). Gemini never retrieves, embeds, computes the Vector Score, or
  receives a full resume — only Top-K category chunks.
- **Vector Score** is computed locally & deterministically from cosine
  similarities using the weighted formula, *before* any Gemini call.
- **MongoDB Atlas never stores** PDFs, embeddings, or resume chunks. **ChromaDB
  never stores** original files or Final Scores.
- **Re-indexing on update**: prior chunks for an `employee_id` are deleted
  before new chunks are inserted.
- **Token efficiency**: chunked + category-scoped + Top-K retrieval + context
  compression + concise versioned prompt templates.

---

## Project layout

```
final-project/
├── backend/
│   ├── pyproject.toml            # backend deps (version-locked)
│   ├── .env.example
│   ├── app/
│   │   ├── main.py               # FastAPI app + CORS + lifespan
│   │   ├── config.py             # env-driven settings (weights, Top-K, …)
│   │   ├── logging_config.py     # structured logs at every stage
│   │   ├── db/mongo.py           # Atlas connection + indexes
│   │   ├── models/schemas.py     # envelopes + Gemini output contract
│   │   ├── routers/              # auth / employee / hr
│   │   └── services/
│   │       ├── file_processing.py    # validation + loaders + normalization
│   │       ├── langchain_pipeline.py # 5-category splitter + embeddings
│   │       ├── vector_store.py       # ChromaDB via LangChain (retriever)
│   │       ├── scoring.py            # weighted Vector Score
│   │       ├── gemini_eval.py        # prompt template + parser + retry
│   │       └── matching.py           # end-to-end orchestration + status
│   └── scripts/
│       ├── seed_users.py
│       └── seed_sample_resumes.py
└── frontend/
    ├── package.json
    └── src/
        ├── main.jsx / App.jsx
        ├── api/client.js
        ├── context/AuthContext.jsx
        ├── components/            # Shell, UploadDropzone, common (shared)
        └── pages/                 # Login, EmployeePortal, HRPortal
```

---

## Troubleshooting

- **"Cannot reach the backend"** — start uvicorn (port 8000) before the frontend.
- **MongoDB not reachable at startup** — check `MONGODB_URI`; whitelist your IP in
  Atlas (Network Access).
- **First resume upload is slow** — the embedding model downloads once, then caches.
- **`SSL: CERTIFICATE_VERIFY_FAILED` on the model download** — a corporate TLS
  proxy is intercepting HTTPS. This build includes `truststore` (auto-enabled in
  `app/__init__.py`) so Python uses the Windows certificate store where your
  corporate root CA lives. If you still see it, confirm `truststore` is installed
  (`pip install truststore`).
- **`403 Forbidden` from `huggingface.co`** — your network is blocking the model
  download (common on corporate VPNs/proxies). Fixes, in order of preference:
  1. **Pre-cache the model** on a machine/network with access, then copy the HF
     cache over:
     ```
     # where you HAVE access:
     pip install huggingface_hub
     huggingface-cli download sentence-transformers/all-MiniLM-L6-v2
     # then copy  %USERPROFILE%\.cache\huggingface  to the same path on this box
     ```
     After that, set `HF_HUB_OFFLINE=1` (or just re-run — it uses the cache).
  2. **Use an internal/allowed mirror**: set `HF_ENDPOINT` (env var) to your
     org's Hugging Face mirror before starting uvicorn.
  3. **Point at a local model folder**: download the model files anywhere and set
     `EMBEDDING_MODEL=/absolute/path/to/all-MiniLM-L6-v2` in `.env`.
  4. Ask IT to allowlist `huggingface.co` and `cdn-lfs.huggingface.co`.
- **Gemini errors during matching** — verify `GEMINI_API_KEY` and that
  `GEMINI_MODEL` is available to your key. Each candidate retries once, then
  fails cleanly and is skipped.
