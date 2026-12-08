# TalentMatch AI

TalentMatch AI is a full-stack, AI-powered recruitment platform. Job seekers upload a CV, get
explainable job matches with skill gaps, and receive course recommendations grounded in a real
catalog. Employers post jobs, see only their own listings, and review a ranked candidate pool.

> Scope: the platform supports recruitment decisions only. It does not hire automatically,
> guarantee a job, or issue certificates. Employers make the final hiring decision.

---

## 1. Features

### Public
- Marketing home page with product explanation, features and how-it-works.
- Public job board: all open roles, required skills and company details are visible without an account.
- Register as **job seeker** or **employer**; login redirects to the correct dashboard.
- Public course catalog with search and level filters.

### Job seeker
- Upload / replace a **PDF or DOCX** CV (max 5 MB, signature + size validated).
- Automatic extraction of skills, education, experience and job titles.
- Structured CV snapshot plus a stored embedding.
- Editable profile, links and extra manual skills.
- Recommended jobs with **match %**, matched skills, missing skills and an explanation.
- Per-job **“Courses to qualify for this job”** RAG advice.
- Apply to jobs only when the match score is at least **50%** (configurable); jobs below the
  threshold stay visible with disabled apply and a course plan to close the gaps.
- Apply with an optional note, duplicate protection and application tracking.

### Employer
- Post jobs with title, description, required skills, location, type, salary, currency, deadline.
- Automatic skill extraction from the description (merged with manually provided skills).
- View and manage **only their own** jobs; close/reopen or delete (cascades applications).
- Ranked candidates for each job with semantic score, skill overlap, matched/missing skills,
  explanation and an “Applied” indicator.
- Company profile editing.

### AI / RAG
- CV extraction and match explanations use **Claude** when `ANTHROPIC_API_KEY` is set.
- Skills are canonicalised through a large alias dictionary (e.g. `postgres` → `PostgreSQL`).
- Courses are embedded with `all-MiniLM-L6-v2` and stored in **ChromaDB**.
- RAG pipeline: CV skills vs job skills → gaps → top-k per gap → LLM advice restricted to
  retrieved courses only.
- Graceful offline fallbacks: deterministic hashing embeddings, heuristic CV extraction, template
  explanations/advice, JSON-backed vector index. The product still works without API keys.

---

## 2. Architecture

```
Job seeker / Employer
        │
        ▼
React + Vite + Tailwind + React Router      frontend/
        │  REST + JWT
        ▼
FastAPI server                              backend/app/
  ├─ routers: auth, seeker, employer, courses
  ├─ services: cv_parser, ai, embeddings, matching, course_advisor, vector_store
  └─ deps/security: JWT, bcrypt, role guards
        │
        ├──────────────► PostgreSQL (SQLAlchemy models)
        └──────────────► ChromaDB (course vectors)
```

### Tech stack
| Layer | Technology |
|---|---|
| Frontend | React 18, Vite 5, Tailwind CSS 3, React Router 6, lucide-react |
| Backend | Python 3.11, FastAPI, SQLAlchemy 2 |
| Database | PostgreSQL (SQLite fallback for zero-setup demos) |
| Vector store | ChromaDB (JSON cosine fallback) |
| Auth | JWT (PyJWT), bcrypt |
| CV parsing | pdfplumber (PDF), python-docx (DOCX) |
| Embeddings | Sentence Transformers `all-MiniLM-L6-v2` (384-d) |
| LLM | Claude via the Anthropic SDK |

---

## 3. Repository layout

```
TalentMatch/
├─ backend/
│  ├─ app/
│  │  ├─ main.py                 # FastAPI app, CORS, lifespan, health
│  │  ├─ config.py               # .env configuration
│  │  ├─ database.py             # engine, session, Base
│  │  ├─ models.py               # users, profiles, cvs, jobs, applications, courses, recommendations
│  │  ├─ schemas.py              # Pydantic request/response models
│  │  ├─ security.py             # bcrypt + JWT
│  │  ├─ deps.py                 # current user + role guards
│  │  ├─ routers/
│  │  │  ├─ auth.py              # register, login, me
│  │  │  ├─ jobs.py              # public open-job board
│  │  │  ├─ seeker.py            # CV, profile, matches, apply, courses
│  │  │  ├─ employer.py          # jobs, candidates, company profile
│  │  │  └─ courses.py           # catalog + /courses/recommend
│  │  └─ services/
│  │     ├─ cv_parser.py         # validation + PDF/DOCX text extraction
│  │     ├─ ai.py                # Claude calls + deterministic fallbacks
│  │     ├─ skills.py            # lexicon, aliases, extraction, overlap
│  │     ├─ embeddings.py        # MiniLM + hashing fallback
│  │     ├─ vector_store.py      # Chroma + JSON fallback
│  │     ├─ matching.py          # 60/40 hybrid score
│  │     └─ course_advisor.py    # gap retrieval, RAG advice, persistence
│  ├─ tests/                     # pytest suite
│  ├─ seed.py                    # demo users, 10 jobs, 50 courses
│  ├─ requirements.txt
│  ├─ pytest.ini
│  └─ .env.example
├─ frontend/
│  ├─ src/
│  │  ├─ pages/                  # Home, Jobs, Login, Register, Courses, dashboards
│  │  ├─ components/             # Navbar, cards, modals, loaders, skill tags…
│  │  ├─ context/AuthContext.jsx
│  │  ├─ lib/api.js              # fetch client + error normalisation
│  │  ├─ lib/utils.js
│  │  ├─ App.jsx                 # routes
│  │  ├─ main.jsx
│  │  └─ index.css
│  ├─ package.json
│  ├─ vite.config.js
│  ├─ tailwind.config.js
│  └─ .env.example
└─ README.md
```

---

## 4. Quick start

Prerequisites: **Python 3.11+**, **Node.js 18+**, npm. PostgreSQL 14+ is recommended, but SQLite
works out of the box.

### 4.1 Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `backend/.env`:

- **PostgreSQL:** create the DB with `createdb talentmatch`, then use
  `DATABASE_URL=postgresql+psycopg2://postgres:postgres@localhost:5432/talentmatch`.
- **SQLite quick demo:** use `DATABASE_URL=sqlite:///./talentmatch.db`.

Optional but recommended for a fast first run:

```env
EMBEDDING_BACKEND=hashing   # skip the MiniLM download; still 384-d and deterministic
ANTHROPIC_API_KEY=          # empty = local fallback explanations/advice
```

For production-quality semantics, set `EMBEDDING_BACKEND=auto` and provide an Anthropic key.
The first embedding call downloads `all-MiniLM-L6-v2` (~90 MB) once.

Seed demo data and run:

```powershell
python seed.py
uvicorn app.main:app --reload --port 8000
```

- API: http://localhost:8000
- Swagger docs: http://localhost:8000/docs
- Health: http://localhost:8000/health

`python seed.py --reset` drops all tables first (asks for confirmation).

### 4.2 Frontend

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

Open http://localhost:5173. `VITE_API_URL` defaults to `http://localhost:8000`.
Netlify uses `frontend` as its base directory and builds only this frontend; deploy the API
separately using the dependencies in `backend/requirements.txt`.

### 4.3 Demo accounts

| Role | Email | Password |
|---|---|---|
| Job seeker | `alex@talentmatch.ai` | `Password123!` |
| Job seeker | `priya@talentmatch.ai` | `Password123!` |
| Job seeker | `marcus@talentmatch.ai` | `Password123!` |
| Employer | `employer+northstar@talentmatch.ai` | `Password123!` |
| Employer | `employer+cobalt@talentmatch.ai` | `Password123!` |

---

## 5. Environment variables

| Variable | Default | Purpose |
|---|---|---|
| `SECRET_KEY` | dev value | JWT signing key — **change in production** |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `1440` | Token lifetime |
| `DATABASE_URL` | SQLite | SQLAlchemy connection URL |
| `CORS_ORIGINS` | localhost:5173, 127.0.0.1:5173, production Netlify URL | Comma-separated allowed origins |
| `UPLOAD_DIR` | `uploads` | Validated CV storage directory |
| `MAX_UPLOAD_MB` | `5` | Upload size limit |
| `MIN_APPLY_MATCH_SCORE` | `50` | Minimum match % required to apply to a job |
| `ANTHROPIC_API_KEY` | empty | Enables Claude extraction/explanations/advice |
| `ANTHROPIC_MODEL` | `claude-sonnet-4-5-20250929` | Model ID |
| `EMBEDDING_MODEL` | `all-MiniLM-L6-v2` | Sentence Transformers model |
| `EMBEDDING_BACKEND` | `auto` | `auto` or `hashing` |
| `CHROMA_DIR` | `./chroma_data` | Chroma persistence (or JSON fallback) |
| `VECTOR_COLLECTION` | `courses` | Chroma collection name |
| `RAG_TOP_K` | `4` | Retrieval depth per gap |

Frontend: `VITE_API_URL` (default `http://localhost:8000`) and `VITE_MIN_APPLY_MATCH_SCORE`
(default `50`, keep aligned with the backend).

---

## 6. Demo flow

### Job seeker
1. Open **Jobs** (or `/jobs`) to browse open roles before signing up; the listing is public.
2. Log in as `alex@talentmatch.ai` (or register a new seeker).
3. **Overview** → replace the seeded CV with your own PDF/DOCX (≤ 5 MB) and review extracted
   skills, job titles, education and experience.
4. **Recommended jobs** → open the top match. Note the score, matched skills, gaps and explanation.
5. Click **Courses to qualify** → the RAG advisor shows gaps, retrieved catalog courses and advice.
6. Click **Apply now**, add a note, and confirm. Check **Applications** for the status snapshot.

### Employer
1. Log in as `employer+northstar@talentmatch.ai`.
2. **My jobs** → inspect seeded roles and application counts.
3. **Post a job** → enter a description; publish and verify auto-extracted skills in the success panel.
4. **View candidates** → see the ranked pool with semantic/skill split, matched/missing skills,
   explanations and an **Applied** badge.
5. **Close job** blocks new applications. **Delete** removes the job and its applications; other
   employers cannot access it.

### RAG grounding check
The LLM prompt only receives courses retrieved from ChromaDB. The fallback advisor writes the same
catalog-only list. No course is invented in either mode; the API returns `generated_by` as
`claude` or `fallback`.

---

## 7. Matching logic

```
semantic = clamp(cosine(cv_embedding, job_embedding), 0, 1)
overlap  = |matched required skills| / |required skills|
score    = round(100 × (0.6 × semantic + 0.4 × overlap), 1)
```

- If a job has no required skills, the score falls back to semantic similarity.
- Applications are blocked below `MIN_APPLY_MATCH_SCORE` (default 50%); the API returns `403`
  with the candidate's score and the UI disables the apply action.
- Matched/missing skills use canonical aliases.
- **Fairness:** scoring never uses name, gender, age, nationality or photo.
- Job seeks with no active CV receive a clear `400` instead of a fabricated score.
- Only top explanations are generated by Claude; remaining items use a deterministic template to
  control latency and cost.

---

## 8. Database

| Table | Key relationships |
|---|---|
| `users` | unique email, role enum, hashed password |
| `job_seeker_profiles` | 1:1 user, CVs, applications |
| `cvs` | N:1 seeker, structured JSON + embedding, one active CV |
| `employer_profiles` | 1:1 user, jobs |
| `jobs` | N:1 employer, applications, required skills + embedding |
| `applications` | unique `(job_id, seeker_id)`, score snapshot |
| `courses` | catalog used by the RAG advisor |
| `recommendations` | persisted match/course advice snapshots |

Tables are created automatically on startup; the app also adds the `qualifications` column to
older `jobs` tables. Use Alembic in a real production deployment for versioned migrations.

### Move existing SQLite data to PostgreSQL

The app uses SQLite locally by default and connects to PostgreSQL when `DATABASE_URL` is set.
To preserve records, first create a new, empty PostgreSQL database. Stop the backend while
migrating so new SQLite writes are not missed. Set `POSTGRES_DATABASE_URL` to the PostgreSQL
connection URL in the environment where the migration will run, then run this from `backend/`:

```powershell
python migrate_sqlite_to_postgres.py --source .\talentmatch.db
```

The script refuses to overwrite a PostgreSQL database that already contains application records,
copies the application tables in dependency order, preserves IDs, and prints row counts. Use the
PostgreSQL external URL when running locally; for a SQLite file on Render, run the script in the
backend service's Shell with the database URL stored as `POSTGRES_DATABASE_URL` and use the exact
SQLite file path. After verifying the counts, set Render's `DATABASE_URL` to the PostgreSQL URL and
restart the backend. Keep the SQLite file unchanged until the PostgreSQL deployment is verified.

CV files are stored outside the database. Copy the files under `backend/uploads` separately to
persistent storage and configure `UPLOAD_DIR` accordingly if those files must remain available.

---

## 9. API reference

| Method | Endpoint | Access | Purpose |
|---|---|---|---|
| POST | `/auth/register` | public | Create account, returns JWT |
| POST | `/auth/login` | public | Login |
| GET | `/auth/me` | authenticated | Current user |
| GET | `/jobs` | public | Open job listings (`q`, `job_type`, `location`, pagination) |
| GET | `/seeker/profile` | seeker | Profile + effective skills |
| PUT | `/seeker/profile` | seeker | Update profile/manual skills |
| POST | `/seeker/cv` | seeker | Upload + analyse CV |
| GET | `/seeker/cv` | seeker | Latest active CV |
| GET | `/seeker/jobs/recommended` | seeker | Ranked jobs |
| GET | `/seeker/applications` | seeker | Application history |
| POST | `/seeker/jobs/{id}/apply` | seeker | Apply (requires match ≥ `MIN_APPLY_MATCH_SCORE`) |
| GET | `/seeker/courses/recommended` | seeker | RAG advice (optional `job_id`) |
| GET | `/employer/profile` | employer | Company profile |
| PUT | `/employer/profile` | employer | Update company profile |
| POST | `/employer/jobs` | employer | Create job |
| GET | `/employer/jobs` | employer | Own jobs |
| PATCH | `/employer/jobs/{id}` | employer (owner) | Close/reopen |
| DELETE | `/employer/jobs/{id}` | employer (owner) | Delete job |
| GET | `/employer/jobs/{id}/candidates` | employer (owner) | Ranked candidates |
| GET | `/courses` | public | Catalog search/filter |
| POST | `/courses/recommend` | seeker/employer | RAG advice for gaps or a job |

Interactive schemas: `/docs`.

---

## 10. Testing

### Backend automated tests

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
pytest
```

The suite forces SQLite, hashing embeddings, an empty Anthropic key and temporary upload/vector
directories, so it runs offline. It covers:

- registration, login, duplicate email, JWT `/auth/me`;
- role guards and ownership (employer cannot delete another employer's job);
- 60/40 score math, alias extraction, overlap normalization;
- job skill auto-extraction and close-job behaviour;
- CV validation (wrong type, fake PDF, oversize) and DOCX ingestion;
- end-to-end CV → recommended match → RAG courses → apply → duplicate block → employer candidates;
- manual skills profile updates and catalog-only RAG grounding.

### Frontend build

```powershell
cd frontend
npm run build
npm run preview
```

### Manual checks
1. Try uploading a `.txt`, a renamed non-PDF and a >5 MB file — each should be rejected with a
   readable message.
2. Try opening an employer endpoint with a seeker token (Swagger or REST client) — expect `403`.
3. Apply twice to the same job — the second attempt returns `409`.
4. Open candidate rankings after applying — the candidate shows the **Applied** badge.

---

## 11. Security, reliability and limits

- Passwords hashed with bcrypt; JWT bearer auth; `sub` is the user ID.
- Role-based dependencies on every seeker/employer route.
- Ownership checks for employer job mutation and candidate access; others receive `404`.
- Uploads: extension + magic-byte validation, 5 MB limit, DOCX zip-body check, 30-page PDF limit,
  UUID filenames, no public serving of stored CVs.
- Pydantic validation for all request bodies; clear `4xx` errors.
- CORS restricted via `.env`.
- SQLAlchemy sessions closed per request; unique application constraint prevents duplicates.
- Anthropic failures never break a request — deterministic fallbacks are returned.
- No admin role; training providers do not log in.
- No automatic hiring, no job guarantees, no certificates.
- Production hardening still recommended: Alembic migrations, object storage for CVs, rate
  limiting, refresh tokens, rotating secrets, observability, and a managed vector database.

---

## 12. Troubleshooting

| Symptom | Fix |
|---|---|
| `psycopg2` cannot connect | Ensure PostgreSQL is running and `DATABASE_URL` matches; or switch to SQLite. |
| First request is slow / model download | Set `EMBEDDING_BACKEND=hashing`, or pre-download MiniLM. |
| `torch` / `onnxruntime` DLL blocked or missing | Set `EMBEDDING_BACKEND=hashing`; Chroma automatically uses the JSON fallback. Install the Visual C++ redistributable to enable MiniLM/Chroma. |
| Chroma errors | Delete `backend/chroma_data` and rerun `python seed.py`. A JSON fallback is used automatically if Chroma is unavailable. |
| CORS error in browser | Add the exact frontend origin (scheme + hostname, no path or trailing slash) to `CORS_ORIGINS` and restart the API. |
| 401 after changing `SECRET_KEY` | Log in again; old tokens are invalid. |
| “No readable text found” on CV | Use a text-based PDF or DOCX; image-only scans are not supported. |
| No course recommendations | Run the seed script, or add courses and restart to rebuild the index. |

---

## 13. Deploy the frontend on Netlify

The React/Vite frontend is configured for Netlify in the repository-root `netlify.toml`. It uses
`frontend` as the base directory, runs the frontend's npm install/build there, publishes `dist/`,
and routes SPA paths back to `index.html`. The frontend API URL is set to the deployed Render
service: `https://talentmatch-d1n2.onrender.com`.

1. Push this repository to GitHub.
2. In Netlify, choose **Add new site → Import an existing project** and select the repository.
3. Use the build settings from `netlify.toml` (base directory `frontend`), then deploy.
4. In the Render backend service's environment settings, set `CORS_ORIGINS` to
   `https://talentmatch-76e8.netlify.app`. Include any custom domain as another comma-separated
   origin, then restart/redeploy the backend.

If the Render API URL changes, update `VITE_API_URL` in `netlify.toml` and trigger a new Netlify
deployment. Keep the backend's `DATABASE_URL` pointed at persistent PostgreSQL for durable user
and application data.


