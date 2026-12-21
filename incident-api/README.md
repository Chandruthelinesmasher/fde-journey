# Incident API

A small FastAPI service that records incidents, tracks how they were resolved, and shows which services fail most often.

## Run it

Requires Python 3.12 or later.

```bash
cd incident-api
python -m venv .venv
.venv\Scripts\activate          # Linux and macOS: source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

Open http://localhost:8000/docs to try every endpoint in the browser.

## Test it

```bash
python -m pytest
```

Each test gets its own in-memory database, so tests cannot affect each other or your saved data.

## Endpoints

| Method and path | Purpose |
|---|---|
| `POST /incidents` | Record an incident |
| `GET /incidents` | List incidents, newest first. Filters: `service`, `severity`, `is_open`, `limit`, `offset` |
| `GET /incidents/{id}` | Get one incident |
| `POST /incidents/{id}/resolve` | Resolve it and record the root cause |
| `GET /stats` | Total, open and average minutes to resolve, per service |
| `GET /health` | Checks that the database responds |

## How it is organised

| File | Role |
|---|---|
| `app/schemas.py` | What the API accepts and returns. Invalid input gets a 422 response |
| `app/models.py` | The database table |
| `app/database.py` | The connection, with one session per request |
| `app/main.py` | The endpoints |

## Design choices

- **The database does the statistics.** `/stats` uses `GROUP BY`, so it does not load every incident into Python.
- **An incident can only be resolved once.** A second attempt returns 409, so the original root cause is not overwritten.
- **Times are always UTC.** SQLite does not store time zones, so the API adds UTC back to every response.

## Limitations

- There is no login, so it should not be exposed publicly.
- It uses SQLite. Moving to PostgreSQL would mean changing the connection settings and the date calculation in `/stats`.
