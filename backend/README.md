# Expense Tracker Backend

Pure Python (`http.server`) REST API backed by PostgreSQL (`psycopg`), `bcrypt` password hashing, `PyJWT` (`HS256`) authentication, and stdlib `logging` (`stderr` + rotating `logs/app.log`).

## Setup

1. Ensure PostgreSQL is running (`pg_isready`) and create a role and database in `psql`:
   ```sql
   CREATE USER expense_user WITH PASSWORD 'change_me_local_pass';
   CREATE DATABASE expense_tracker OWNER expense_user;
   \q
   ```
2. Install dependencies, configure `.env`, and apply the schema:
   ```bash
   uv sync
   cp .env.example .env
   # Edit .env with matching DATABASE_URL, a 32+ byte JWT_SECRET, and LOG_LEVEL=INFO
   psql "postgresql://expense_user:change_me_local_pass@127.0.0.1:5432/expense_tracker" -f sql/schema.sql
   ```

## Run Server

```bash
uv run python -m src.server
```

Logs include `Asia/Tashkent` timestamps and per-request IDs (`X-Request-Id` header) with secrets redacted. Internal `500` errors never expose database or Python details to API clients.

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
uv run pytest -v
uv run ruff check src tests
uv run pyright src tests
```
