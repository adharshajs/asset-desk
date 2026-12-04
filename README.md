# Asset Desk

A small web app for browsing and fixing hardware asset records, with an AI assistant that proposes corrections for a person to approve.

## Run it

Needs Docker with Compose. From a clean clone:

```bash
docker compose up --build
```

- App: http://localhost:3000
- API docs: http://localhost:8000/docs

The data (`data/devices.csv`, 300 rows) loads automatically on first start. It runs in **mock mode** by default, so no API key is needed.

### Use a real model (optional)

```bash
cp .env.example .env     # then edit .env
# LLM_MODE=gemini
# GEMINI_API_KEY=your-key   (free key from Google AI Studio)
docker compose up --build
```

`.env` is git-ignored. The key is only read from the environment.

### Run without Docker

```bash
# backend (Python 3.12)
cd backend && python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload              # http://localhost:8000
python -m pytest -q                        # tests

# frontend (Node 20), in a second terminal
cd frontend && npm install && npm run dev  # http://localhost:5173
```

## Architecture

```
React (Vite) ──/api──▶ FastAPI ──▶ SQLite
 served by nginx        │   ├─ cleaning.py   normalise values, detect issues (pure Python)
                        │   ├─ importer.py   CSV → database on first start
                        │   └─ ai.py         mock + Gemini suggestions, validation
```

- **Database:** two tables. `devices` and `suggestions` (proposed fixes, status pending / approved / rejected).
- **API:** `GET /api/devices` (search, filters, sorting, pagination), `GET/PATCH /api/devices/{id}`, `GET /api/summary`, `GET /api/meta`, `POST /api/ai/scan`, `GET /api/suggestions`, `POST /api/suggestions/{id}/approve|reject`.
- **Errors:** 404 unknown id, 422 invalid input or broken rule (negative cost, warranty before purchase, unknown status), 409 stale or already-decided suggestion, 502 model failure.

## What happens to the data problems

| Problem | Handling |
|---|---|
| Country, status and manufacturer spelling variants | Normalised on import (`DE`→Germany, `IN USE`→In Use, `HP Inc`→HP). Assumes `Assigned`→In Use, `Spare`→In Stock, `Under repair`→In Repair. |
| `DD/MM/YYYY` purchase dates | Parsed as day-first. The other values in the file are ISO. |
| Missing or duplicate serial numbers | Kept and flagged. Needs a physical check, so the AI is not asked to guess them. |
| Warranty before purchase, negative or missing cost, in use with no user, user on stock or retired device | Kept and flagged. The AI proposes fixes for a person to approve. |

## AI assistant

1. **Scan** collects up to 20 devices with fixable issues and sends the record and issue codes to the model.
2. The model must return JSON: `asset_tag`, `field`, `suggested_value`, `reason`, `confidence`.
3. Every item is validated one by one: known asset tag, allowed field, and the value must pass the same rules as a manual edit. Invalid items are discarded and counted, and the rest are kept.
4. Valid items are stored as **pending**. Nothing changes until a person clicks **Approve**.
5. Approving re-checks that the record has not changed since (409 if it has).

Failure handling: 15 s timeout with one retry, unusable output returns a clear 502 message, the key is never logged or committed, and the model is told to treat record contents as data, not instructions.

Mock mode uses simple rules (warranty = purchase + 3 years, absolute value for negative cost, median cost for the same model, and so on).

## Key decisions and trade-offs

- **SQLite:** zero setup and enough for ~300 rows. Postgres would be the next step for many users.
- **Issues are computed, not stored:** always correct after an edit, but the "only records with issues" filter runs in memory.
- **Normalise on import:** makes filters reliable. The original raw values are not kept.
- **No auth or audit log:** out of scope for the time box.
- **Minimal front end:** plain CSS and CSS bars rather than a chart library, to keep the build small.

## With more time

- Keep raw imported values and an edit history (who approved what).
- Batch large scans in the background and show progress.
- Fuzzy duplicate detection for serials and models.
- Front-end tests and a Playwright smoke test for the approve flow.

## Time spent

_Fill in your own numbers, for example: backend 2 h, front end 1.5 h, Docker 0.5 h, AI 1.5 h, README 0.5 h._

## Where I used AI tools

_Be specific and honest. For example: "I used Claude to generate the first version of the project, then I read, ran and changed it: …". List what you changed or fixed yourself, and be ready to explain every file._

Stretch goal chosen: GitHub Actions pipeline (`.github/workflows/ci.yml`) running tests and the front-end build.
