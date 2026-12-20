# Expense Tracker Full-Stack Web App

Personal expense tracking web application built from first principles using a pure Python standard-library HTTP server, raw parameterized PostgreSQL queries, and a React + Tailwind CSS v4 frontend.

## Tech Stack

- **Backend (`backend/`):** Python 3.12 (`http.server.ThreadingHTTPServer`), `psycopg` (no ORM), `bcrypt`, `PyJWT`, `python-dotenv`, stdlib `logging` (console + rotating `backend/logs/app.log`)
- **Database (`backend/sql/schema.sql`):** PostgreSQL (`users` and `expenses` tables with `ON DELETE CASCADE`, `CHECK` constraints, and `idx_expenses_user_date`)
- **Frontend (`frontend/`):** React 19, Vite, Tailwind CSS v4 (`@tailwindcss/vite`)
- **CI (`.github/workflows/ci.yml`):** `ruff`, `pyright`, `pytest`, `eslint`, `prettier`, `vite build`

## Repository Structure

```text
exp_tracker_webapp/
├── .github/workflows/ci.yml
├── .env.example
├── .gitignore
├── README.md
├── backend/
│   ├── sql/schema.sql
│   ├── src/
│   │   ├── config.py
│   │   ├── db.py
│   │   ├── auth.py
│   │   ├── logging_config.py
│   │   ├── server.py
│   │   ├── router.py
│   │   ├── handlers/
│   │   ├── services/
│   │   └── repositories/
│   └── tests/test_api.py
└── frontend/
    ├── index.html
    ├── package.json
    └── src/
        ├── api.js
        ├── constants.js
        ├── App.jsx
        └── components/
```

## Local Setup (Fresh Machine)

### Prerequisites

- Python `3.12+` and `uv`
- Node.js `20+` and `npm`
- PostgreSQL `15+`

### 1. Start PostgreSQL and Create the Database

Make sure the PostgreSQL service is running on your machine:

- **Ubuntu / Debian:** `sudo systemctl start postgresql`
- **macOS (Homebrew):** `brew services start postgresql@16`
- **Check readiness & port:** `pg_isready` (default port is `5432`)

Open `psql` as the Postgres superuser (`sudo -u postgres psql` on Linux, or `psql postgres` on macOS) and create a dedicated role and database:

```sql
CREATE USER expense_user WITH PASSWORD 'change_me_local_pass';
CREATE DATABASE expense_tracker OWNER expense_user;
\q
```

### 2. Configure and Run the Backend

```bash
cd backend
uv sync
cp .env.example .env
```

Generate a 32+ byte `JWT_SECRET`:

```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

Update `backend/.env` with your matching PostgreSQL credentials and generated secret:

```env
DATABASE_URL=postgresql://expense_user:change_me_local_pass@127.0.0.1:5432/expense_tracker
JWT_SECRET=<paste-64-char-hex-secret-here>
HOST=127.0.0.1
PORT=8000
CORS_ALLOW_ORIGIN=http://localhost:5173
LOG_LEVEL=INFO
```

Apply the database schema and start the API server:

```bash
psql "postgresql://expense_user:change_me_local_pass@127.0.0.1:5432/expense_tracker" -f sql/schema.sql
uv run python -m src.server
```

Backend runs on `http://127.0.0.1:8000`. Logs are written to `stderr` and `backend/logs/app.log` (secrets and tokens are redacted automatically).

### 3. Configure and Run the Frontend

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Frontend runs on `http://localhost:5173`. Set `VITE_API_BASE_URL` in `frontend/.env` if your backend runs on a non-default URL.

## Troubleshooting Setup Issues

- **`password authentication failed for user "postgres"`:**
  On Linux, the `postgres` OS user uses `peer` auth locally and often has no TCP password set. Create a dedicated role (step 1 above) and put that exact username, password, `127.0.0.1`, and port in `backend/.env`.
- **Connection refused / wrong port:**
  Run `pg_isready` (or `ss -tlnp | grep 54` on Linux) to confirm whether PostgreSQL is running on `5432` or `5433`, and match that port in `DATABASE_URL`.
- **Generic error shown in the browser (`"Something went wrong on our end..."`):**
  The API intentionally hides internal database and server errors from the frontend (`500 {"error": "Internal server error"}`). Check the `X-Request-Id` response header in browser DevTools and inspect `backend/logs/app.log` or the backend terminal for the full traceback.

## Production Deployment Guide

This project is built without external web frameworks (`ThreadingHTTPServer`) for learning and small-scale deployments. To host it on a Linux VPS:

1. **Database:** Provision PostgreSQL on the server (or managed Postgres), create a non-superuser role, and apply `backend/sql/schema.sql`. Schedule regular backups with `pg_dump`.
2. **Backend environment (`backend/.env`):**
   - Set a strong random `JWT_SECRET` (64+ hex chars).
   - Set `HOST=127.0.0.1` (keep behind a reverse proxy) and `PORT=8000`.
   - Restrict `CORS_ALLOW_ORIGIN` to your exact frontend origin (e.g. `https://expenses.example.com`, never `*` in production).
   - Set `LOG_LEVEL=INFO`.
3. **Process manager (`systemd`):**
   Run `uv run python -m src.server` under a dedicated `systemd` service with `Restart=on-failure` and `WorkingDirectory=/path/to/exp_tracker_webapp/backend`.
4. **Frontend build:**
   ```bash
   cd frontend
   VITE_API_BASE_URL=https://api.expenses.example.com npm run build
   ```
   Serve the static files in `frontend/dist/` via Nginx or Caddy.
5. **HTTPS Reverse Proxy (Nginx / Caddy):**
   Terminate TLS with Let's Encrypt and proxy `/auth/*` and `/expenses*` (or `api.expenses.example.com`) to `http://127.0.0.1:8000`.

## API Endpoints

- `POST /auth/register` (`{"email", "password"}`) -> `201`
- `POST /auth/login` (`{"email", "password"}`) -> `200` (`access_token`)
- `GET /expenses` (optional `?period=week|month|3months` or `?start_date=YYYY-MM-DD&end_date=YYYY-MM-DD`) -> `200`
- `POST /expenses` (`{"title", "amount", "category", "expense_date"}`) -> `201`
- `GET /expenses/<id>` -> `200`
- `PUT` / `PATCH /expenses/<id>` -> `200`
- `DELETE /expenses/<id>` -> `200`

Allowed `category` values: `Groceries`, `Leisure`, `Electronics`, `Utilities`, `Clothing`, `Health`, `Others`.

## Verification Commands

```bash
# Backend
cd backend
uv run ruff check src tests
uv run pyright src tests
uv run pytest -v

# Frontend
cd frontend
npm run lint
npm run format:check
npm run build
```
