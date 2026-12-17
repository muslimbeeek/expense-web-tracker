# Expense Tracker Backend

Pure Python (`http.server`) REST API backed by PostgreSQL (`psycopg`), `bcrypt` password hashing, and `PyJWT` (`HS256`) authentication.

## Setup

```bash
uv sync
cp .env.example .env   # set DATABASE_URL and JWT_SECRET
createdb expense_tracker
psql "$DATABASE_URL" -f sql/schema.sql
```

## Run Server

```bash
uv run python -m src.server
```

## API Endpoints

- `POST /auth/register` (`{"email", "password"}`) -> `201`
- `POST /auth/login` (`{"email", "password"}`) -> `200` (`access_token`)
- `GET /expenses` (optional `?period=week|month|3months` or `?start_date=YYYY-MM-DD&end_date=YYYY-MM-DD`) -> `200`
- `POST /expenses` (`{"title", "amount", "category", "expense_date"}`) -> `201`
- `GET /expenses/<id>` -> `200`
- `PUT` / `PATCH /expenses/<id>` -> `200`
- `DELETE /expenses/<id>` -> `200`

Allowed `category` values (case-insensitive input, stored TitleCase): `Groceries`, `Leisure`, `Electronics`, `Utilities`, `Clothing`, `Health`, `Others`.

## Checks

```bash
uv run pytest
uv run ruff check src tests
uv run pyright src
```
