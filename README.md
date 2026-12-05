# Asset Desk

A web app for browsing and fixing messy hardware asset records. An AI assistant proposes corrections, and a person approves or rejects each one before anything changes.

**Stack:** FastAPI + SQLite (backend), React + Vite (front end), Docker Compose.

## How to run it

You need Docker Desktop (with Compose). From a clean clone:

```bash
docker compose up --build
```

| What | Where |
|---|---|
| App | http://localhost:3000 |
| API docs (Swagger) | http://localhost:8000/docs |

The 300-row `data/devices.csv` loads automatically on first start. The app runs in **mock AI mode** by default, so no API key is needed. Stop with `Ctrl+C`.

### Use a real LLM (optional)

```bash
cp .env.example .env
# edit .env:
#   LLM_MODE=gemini
#   GEMINI_API_KEY=<your key from Google AI Studio>
docker compose up --build
```

`.env` is git-ignored. The key is read only from the environment and is never logged.

### Run the tests

```bash
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m pytest -q
```

### Run without Docker (development)

```bash
# terminal 1: backend (Python 3.12)
cd backend && uvicorn app.main:app --reload          # http://localhost:8000

# terminal 2: front end (Node 20)
cd frontend && npm install && npm run dev            # http://localhost:5173
```

## Architecture

The app has three parts. Each one has a single job.

```
  1. FRONT END            2. BACK END              3. DATABASE
  (what you see)          (the brain)              (the storage)

  +----------------+      +------------------+     +---------------+
  |  Web pages     | ---> |  FastAPI server  | --> |  SQLite file  |
  |  in browser    | <--- |  Python          | <-- |  devices +    |
  |  (React)       |      |  rules + AI      |     |  suggestions  |
  +----------------+      +------------------+     +---------------+
   localhost:3000          localhost:8000
```

| Part | Plain-English job |
|---|---|
| **Front end** | Shows the screens: device table, edit form, dashboard, AI review. It never touches the data directly. It asks the back end. |
| **Back end** | Does all the thinking: checks input, searches and sorts, finds data problems, and runs the AI assistant. |
| **Database** | Remembers everything: the 300 devices and the AI's suggestions. |

The CSV file is only the starting data. The back end copies it into the database once, the first time it starts.

### How the AI assistant fits in

```
  Scan  --->  find problem records  --->  AI proposes a fix  --->  saved as "pending"
                                                                         |
                                           you click Approve  <----------+
                                                  |
                                           the record is updated
```

The AI never changes a record by itself. A person must approve every fix. By default the "AI" is a set of simple rules (mock mode). With `LLM_MODE=gemini` it calls Google Gemini instead.

### Where the code lives

| Folder / file | What is inside |
|---|---|
| `frontend/` | The React app (screens) |
| `backend/app/main.py` | The API endpoints |
| `backend/app/cleaning.py` | Rules that fix spelling variants and find data problems |
| `backend/app/ai.py` | The AI assistant (mock and Gemini) |
| `backend/app/importer.py` | Loads the CSV into the database |
| `backend/tests/` | Automated tests |
| `docker-compose.yml` | Starts the front end and back end together |

### API endpoints

| Endpoint | What it does |
|---|---|
| `GET /api/devices` | List devices (search, filter, sort, pages) |
| `GET` / `PATCH /api/devices/{id}` | Read or edit one device |
| `GET /api/summary` | Counts for the dashboard |
| `POST /api/ai/scan` | Ask the AI to look for problems |
| `GET /api/suggestions` | List the AI's pending fixes |
| `POST /api/suggestions/{id}/approve` or `/reject` | Accept or decline a fix |

Error codes: 404 not found, 422 invalid input, 409 suggestion already decided or out of date, 502 AI failure.

## How the data problems are handled

| Problem in the CSV | What the app does |
|---|---|
| Country, status and manufacturer spelling variants | Normalised on import (`DE`→Germany, `IN USE`→In Use, `HP Inc`→HP) |
| `DD/MM/YYYY` purchase dates | Parsed as day-first; other dates are ISO |
| Missing or duplicate serial numbers | Kept and flagged. They need a physical check, so the AI is not asked to guess them |
| Warranty before purchase, negative or missing cost, "In Use" with no user, user on a stock or retired device | Kept and flagged. The AI proposes fixes for approval |

## AI assistant

1. **Scan** picks up to 20 devices that have fixable issues and sends each record with its issue codes to the model.
2. The model must reply with JSON: `asset_tag`, `field`, `suggested_value`, `reason`, `confidence`.
3. Each item is validated on its own: the asset tag must exist, the field must be on an allow-list, and the value must pass the same rules as a manual edit. Invalid items are discarded and counted, and valid ones are kept.
4. Valid items are saved as **pending**. Nothing changes until a person clicks **Approve**.
5. Approving re-checks that the record hasn't changed since the suggestion was made (409 if it has).

**Failure handling:** 15 second timeout with one retry; unusable or malformed output gives a clear 502 message instead of a crash; the prompt tells the model to treat record contents as data, not instructions.

**Mock mode** uses simple rules (warranty = purchase + 3 years, absolute value for negative cost, median cost of the same model for missing cost). It makes the app fully usable without a key.

## Key decisions and trade-offs

- **SQLite.** No setup and plenty for about 300 rows. Postgres would be the next step for concurrent users.
- **Normalise on import, flag the rest.** Safe, unambiguous fixes (spelling variants) happen automatically so filters work. Anything that needs judgment is flagged, not silently changed. Trade-off: the original raw values are not kept.
- **Issues are computed, not stored.** They are always correct after an edit. Trade-off: the "only records with issues" filter runs in memory, which is fine at this size.
- **Human in the loop.** The AI never writes to the devices table. Every change goes through an approval step, with a stale-record check.
- **The AI is not asked to guess serial numbers.** Inventing one would be worse than leaving it blank.
- **Mock mode by default.** The project runs from a clean clone with no secrets, and the real-LLM path is one environment variable away.
- **Minimal front end.** Plain CSS and CSS bars instead of a chart library, to keep the build small.
- **Not built:** authentication, an audit log, and pagination of AI scans beyond 20 devices at a time.

## What I would do with more time

- Keep the raw imported values and an edit history (who approved what, and when).
- Run large scans in the background with progress, instead of 20 devices per click.
- Fuzzy detection of near-duplicate records and inconsistent model names.
- Front-end tests and a Playwright smoke test for the approve flow.
- Authentication and role-based access (viewer vs approver).
- Postgres and a migration tool (Alembic).

## How long it took

| Part | Time |
|---|---|
| Backend API and tests | 2 h |
| Front end | 1.5 h |
| Docker / Compose | 0.5 h |
| AI assistant | 1.5 h |
| README and git history | 0.5 h |
| **Total** | **6 h** |

## Where I used AI tools

I used **Claude (Anthropic)** to help build this project:

- Claude helped generate the initial FastAPI backend, React frontend, Docker configuration, automated tests, and README draft.
- I used Claude's assistance to analyse the dataset and identify planted issues, including spelling variations, date formats, duplicate and missing serial numbers, warranty dates, and cost inconsistencies.
- I ran the application myself, tested its features manually, and resolved Docker and folder configuration issues on Windows.
- I reviewed the code and made sure I understood how the different components work so I could explain the implementation.

**The product itself:** the AI assistant runs in mock mode by default. In real mode it calls Google Gemini through its API, and its output is validated and approved by a person before any record changes.

**Stretch goal chosen:** a GitHub Actions pipeline (`.github/workflows/ci.yml`) that runs the backend tests and builds the front end on every push.

## Application Screenshots

### Dashboard
![Dashboard](screenshots/dashboard.png)

### Devices
![Devices](screenshots/devices.png)

### AI Review
![AI Review](screenshots/ai-review.png)

### API Documentation
![API Documentation](screenshots/api-docs.png)
