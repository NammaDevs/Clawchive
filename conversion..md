Here's the build sequence, broken into prompts you feed to Codex one at a time — wait for each one to finish and verify the acceptance check before pasting the next. Every prompt assumes Codex can see `AGENTS.md` at the repo root; the first prompt tells it explicitly to read it first, and I'd repeat "follow AGENTS.md conventions" in each one since agents don't reliably re-read context on their own between turns.

A couple of real-world notes before you start: Instagram's official APIs don't give you an easy bot-webhook path in hackathon time, so prompt 4 below has Telegram as the real webhook and a "paste a link" fallback for WhatsApp/Instagram — swap that in your pitch messaging if judges ask. Everything else matches the architecture in AGENTS.md (Vercel for frontend+API, separate worker for anything slow).

---

## Phase 0 — Bootstrap

**Prompt 1**
```
Read AGENTS.md at the repo root before doing anything else and follow its
conventions for the rest of this session.

Scaffold the repo structure exactly as described in AGENTS.md:
- frontend/  (empty Vite React+TS app will go here later — just create the folder)
- api/       (empty FastAPI app will go here later — just create the folder)
- worker/    (empty worker process will go here later — just create the folder)
- db/migrations/  (for raw SQL migration files)
- .gitignore covering Python, Node, .env files, and yt-dlp/gallery-dl temp output
- .env.example at the root listing every env var mentioned in AGENTS.md
  (DATABASE_URL, GEMINI_API_KEY, MOONDREAM_API_KEY, INFERENCE_ADAPTER,
  TELEGRAM_BOT_TOKEN) with placeholder values and one-line comments
- README.md with just a project title, one-sentence description, and a
  "Setup" section with empty subheadings for Frontend/API/Worker (fill in later)

Do not write any application code yet. Definition of done: the folder
structure exists, .env.example is complete, and `git status` is clean.
```

**Prompt 2**
```
Following AGENTS.md, write the initial Postgres schema as raw SQL files in
db/migrations/ (numbered, e.g. 0001_init.sql — no Alembic, keep it simple
per AGENTS.md).

Create:
- extension: pgvector
- table `media`: id (uuid pk), source_platform (text), source_url (text),
  local_path (text), media_type (text: video/image/audio), caption (text),
  transcript (text), created_at (timestamptz default now())
- table `jobs`: id (uuid pk), media_id (uuid fk -> media, nullable until
  media row exists), status (text: pending/processing/done/failed),
  payload (jsonb), error (text, nullable), created_at, updated_at
- table `embeddings`: id (uuid pk), media_id (uuid fk -> media),
  chunk_text (text), embedding (vector(768) — match Gemini embedding
  dimension), created_at
- HNSW index on embeddings.embedding using vector_cosine_ops

Also write db/apply_migrations.py — a small script with no external
migration framework that connects via DATABASE_URL and applies any .sql
files in db/migrations/ not yet recorded in a `schema_migrations` tracking
table, in filename order.

Definition of done: running `python db/apply_migrations.py` against a
fresh local Postgres with pgvector installed succeeds with no errors.
```

## Phase 1 — API skeleton

**Prompt 3**
```
Following AGENTS.md, build the FastAPI skeleton in api/.

- api/main.py: FastAPI app instance named `app`, CORS middleware allowing
  the frontend origin from an env var FRONTEND_ORIGIN, a GET /health
  endpoint returning {"status": "ok"}.
- api/config.py: pydantic-settings BaseSettings class loading all env vars
  from .env.example, with sensible types (no raw os.environ calls anywhere
  else in api/).
- api/db.py: an async Postgres connection pool (asyncpg) built from
  settings.DATABASE_URL, exposed as a FastAPI dependency `get_db`.
- api/requirements.txt pinned to the versions in AGENTS.md.

Follow the Google Python Style Guide (type hints, docstrings on public
functions). Do not add any business logic yet — just app plumbing.

Definition of done: `uvicorn main:app --reload` starts cleanly from api/
and GET /health returns 200.
```

**Prompt 4**
```
Following AGENTS.md, add the ingestion entry points to api/. These are the
ONLY things allowed to touch: api/routers/ingest.py, api/main.py (to
register the router), and api/schemas.py for request/response models.

Do not add any downloading, model calls, or embedding logic here — every
endpoint's only job is to validate input, INSERT a row into `jobs` with
status='pending', and return immediately. The worker (built later) does
the rest.

Endpoints:
1. POST /webhooks/telegram — accepts a Telegram Bot API webhook payload,
   extracts any video/photo/document file_id and the chat's text caption
   if present, creates a job row with payload = {"platform": "telegram",
   "file_id": ..., "caption": ...}. Verify the request using a shared
   secret token from settings (Telegram's secret_token header), reject
   with 401 if missing/wrong.
2. POST /ingest/link — accepts {"url": str, "platform": "whatsapp" |
   "instagram" | "manual"} in the body. This is the fallback path for
   WhatsApp/Instagram where we don't have a real-time bot webhook in
   scope for this MVP — the user or a lightweight forwarding step submits
   a URL directly. Creates a job row with payload = {"platform": ...,
   "url": ...}.

Both endpoints must return within milliseconds — assert in a code comment
that no blocking I/O beyond the single INSERT happens here, per AGENTS.md.

Definition of done: both endpoints are covered by a pytest test using
FastAPI's TestClient and a test database, asserting a job row is created
with status='pending'.
```

## Phase 2 — Worker

**Prompt 5**
```
Following AGENTS.md, build the worker skeleton in worker/.

- worker/main.py: an infinite polling loop (sleep interval from
  WORKER_POLL_SECONDS env var, default 5s) that:
  1. Claims one pending job using `SELECT ... FOR UPDATE SKIP LOCKED`,
     sets status='processing'.
  2. Calls a `process_job(job)` function (stub for now — just log the
     job and mark it status='done').
  3. On any exception, sets status='failed' and writes the exception
     string to jobs.error, then continues the loop (never crash the
     whole process on one bad job).
- worker/db.py: a synchronous psycopg connection (worker is a simple
  long-running script, no need for async here) built from DATABASE_URL.
- worker/requirements.txt pinned per AGENTS.md.

Follow the Google Python Style Guide. Add structured logging (job id,
status transitions) to stdout — this is what you'll watch during the
live demo.

Definition of done: inserting a test row into `jobs` with status='pending'
and running `python worker/main.py` picks it up, logs it, and marks it
done within one poll interval.
```

**Prompt 6**
```
Following AGENTS.md, implement the media download step inside
worker/process_job.py. Only touch files under worker/ — do not modify
api/ or frontend/ in this step.

- For jobs where payload.platform == "telegram": resolve the file_id via
  the Telegram Bot API getFile call, download it to a temp dir under
  worker/tmp/{job_id}/.
- For jobs with a payload.url pointing to a video (youtube, instagram
  reel, tiktok, etc.): call yt-dlp with --write-subs --write-auto-subs
  --sub-lang en, output to worker/tmp/{job_id}/. Capture whatever .vtt
  subtitle file it produces, if any.
- For jobs with a payload.url pointing to an image post/carousel: call
  gallery-dl, output to the same temp dir.
- After processing (success or failure), delete worker/tmp/{job_id}/ —
  never leave temp files behind, per AGENTS.md disk cleanup rule.
- Insert a row into `media` with local_path, media_type, source_platform,
  source_url once the file is downloaded, and set jobs.media_id to it.

Definition of done: a manual test job with a public YouTube URL in
payload.url produces a media row with a populated local_path and, if
subtitles existed, a non-null transcript is at least logged (embedding
comes in a later step).
```

**Prompt 7**
```
Following AGENTS.md, build the pluggable inference adapter layer in
worker/inference/.

- worker/inference/base.py: a `MediaDescriber` Protocol exactly as
  specified in AGENTS.md, with a `describe(media_path: str) ->
  MediaDescription` method. MediaDescription is a dataclass with fields:
  caption (str), tags (list[str]), transcript (str | None).
- worker/inference/gemini_adapter.py: GeminiFlashAdapter using the
  google-genai SDK and the gemini-2.5-flash model. Pass the existing
  .vtt transcript as context if one exists; otherwise ask the model to
  describe the image/video frame directly. Include basic retry with
  exponential backoff (max 3 attempts) since the free tier rate-limits.
- worker/inference/moondream_adapter.py: MoondreamCloudAdapter calling
  the Moondream Cloud API for captioning, same interface.
- worker/inference/__init__.py: a `get_adapter()` factory that reads
  INFERENCE_ADAPTER from settings and returns the right instance. Default
  to GeminiFlashAdapter if unset.

Wire this into process_job.py: after download, call
get_adapter().describe(local_path) and update the media row's caption
and transcript columns.

Definition of done: swapping INFERENCE_ADAPTER=moondream in .env and
rerunning the same test job produces a caption via the Moondream path
with no other code changes required.
```

**Prompt 8**
```
Following AGENTS.md, add the embedding + indexing step to
worker/process_job.py (or a new worker/embed.py if that's cleaner).

- After a media row has a caption/transcript, chunk the combined text
  (simple sentence-boundary chunking, ~500 chars per chunk with slight
  overlap is fine for an MVP — don't overengineer).
- Call the Gemini embedding model to embed each chunk (768-dim, matching
  the migration in db/migrations).
- Insert each chunk + its vector into the `embeddings` table linked by
  media_id.
- After each job's inserts, do NOT rebuild the HNSW index per row —
  instead add a separate worker/reindex.py script that runs
  `REINDEX INDEX ...` and can be invoked periodically or manually, per
  the AGENTS.md note about not rebuilding per-row.

Definition of done: after processing one test job end to end, querying
`SELECT count(*) FROM embeddings WHERE media_id = ...` returns > 0 rows.
```

## Phase 3 — Search API

**Prompt 9**
```
Following AGENTS.md, add the search endpoint to api/. Only touch
api/routers/search.py, api/main.py (router registration), and
api/schemas.py.

- POST /search accepting {"query": str, "limit": int = 10}.
- Embed the query text using the same embedding call worker/ uses (extract
  a small shared embedding helper if that avoids duplicating the Gemini
  call logic — put it somewhere both api/ and worker/ can import, or
  duplicate it minimally if a shared package is overkill for this MVP;
  use your judgment and note which you chose in a comment).
- Run a pgvector cosine similarity query against `embeddings`, join back
  to `media` for caption/local_path/source_url/source_platform, dedupe
  by media_id keeping the best-scoring chunk, order by distance, limit
  to the requested count.
- Return a list of {media_id, caption, transcript_snippet, source_url,
  source_platform, media_type, score}.

Definition of done: a pytest test seeds a few embeddings directly and
asserts /search returns them ranked by similarity to a query embedding.
```

## Phase 4 — Frontend

**Prompt 10**
```
Following AGENTS.md, scaffold frontend/ with Vite + React 19 + TypeScript
5.6+. Set up:
- Strict TypeScript config (no implicit any, strict: true).
- ESLint + Prettier configured to match the Google TypeScript Style Guide
  as closely as the standard tooling allows.
- A single env var VITE_API_BASE_URL read via import.meta.env, with a
  .env.example entry.
- A minimal App.tsx that just renders "Clawchive" as a placeholder — no
  feature code yet.

Definition of done: `npm run dev` serves the placeholder page and
`npm run build && npm run lint` both pass with zero errors.
```

**Prompt 11**
```
Following AGENTS.md, build the search page in frontend/src/.

- A SearchBar component: controlled text input + submit button, disabled
  while a request is in flight.
- A ResultsGrid component: renders a card per result (caption snippet,
  source platform badge, a thumbnail/embed for images, a play icon for
  video) using the shape returned by POST /search on the API.
- Loading state (skeleton or spinner) and an explicit empty-results state
  ("No matches — try a different phrase") and error state (fetch failed).
- All API calls go through a single frontend/src/lib/api.ts module using
  fetch and VITE_API_BASE_URL — no inline fetch calls in components.

Functional components only, explicit prop interfaces, no `any`.

Definition of done: typing a query and submitting shows loading then
either results or an empty/error state, verified against the local API
from Phase 3.
```

**Prompt 12**
```
Following AGENTS.md, add a MediaDetail view in frontend/src/ that opens
when a ResultsGrid card is clicked (a simple modal or a route — your
call, keep it simple). It should show the full caption, full transcript
if present, the source platform + a link back to source_url, and an
inline preview (native <img> for images, native <video> for video files
served via local_path through a to-be-added static file route, or just
link out if serving local files isn't wired up yet — note which you did).

Definition of done: clicking a card shows the detail view with all
available fields populated from the /search response.
```

## Phase 5 — Wire-up & deploy

**Prompt 13**
```
Following AGENTS.md, connect frontend and api for local development:
- Confirm CORS in api/main.py allows http://localhost:5173 (Vite's
  default) via FRONTEND_ORIGIN.
- Add a root-level README section "Run locally" with the exact commands
  to start Postgres (or point at a managed one), apply migrations, start
  api/, start worker/, and start frontend/, in that order.
- Add a short root-level `make dev` or `scripts/dev.sh` that starts api/
  and frontend/ together for convenience (worker stays a separate
  terminal since it's meant to be watched during the demo).

Definition of done: following the README from a clean checkout gets a
working local end-to-end flow: submit a link via POST /ingest/link,
watch the worker process it, then find it via the frontend search page.
```

**Prompt 14**
```
Following AGENTS.md, prepare deployment config:
- Add vercel.json (or the equivalent project settings file) configuring
  frontend/ as the Vercel frontend build and api/ as Vercel Python
  serverless functions, per the entrypoint conventions Vercel expects
  (app instance named `app` in api/main.py already satisfies this).
- Add a DEPLOY.md with: the exact list of env vars to set in the Vercel
  dashboard (from .env.example), a note that worker/ is NOT deployed to
  Vercel and must run separately (Fly.io/Railway free tier or a laptop
  for the demo — link to whichever you set up), and the one-time steps
  to point DATABASE_URL at a managed Postgres with pgvector enabled
  (Neon or Supabase).

Definition of done: DEPLOY.md alone is enough for a teammate to deploy
this without asking you questions.
```

---

A couple of tips for actually running these through Codex: keep everything in one repo/session so it retains the AGENTS.md context between prompts rather than starting fresh each time, and after each step ask it to run the relevant test/build command before you move to the next prompt — that's what catches drift early instead of at hour 10.