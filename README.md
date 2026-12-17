# Expense Tracker Full-Stack Web App 

Personal expense tracking web application built from first principles using a pure Python standard-library HTTP server, raw parameterized PostgreSQL queries, and a React + Tailwind CSS v4 frontend.

## Tech Stack

- **Backend (`backend/`):** Python 3.12 (`http.server.ThreadingHTTPServer`), `psycopg` (no ORM), `bcrypt`, `PyJWT`, `python-dotenv`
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

## Quick Start

### 1. Database & Backend

```bash
cd backend
uv sync
cp .env.example .env   # set DATABASE_URL and a 32+ byte JWT_SECRET
createdb expense_tracker
psql "$DATABASE_URL" -f sql/schema.sql
uv run python -m src.server
```

Backend runs on `http://127.0.0.1:8000`.

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```

Frontend runs on `http://localhost:5173`.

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
