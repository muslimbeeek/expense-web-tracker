# Expense Tracker Full-Stack Guide: Understand & Explain Every Single Piece

> **Who this is for:** Read this when you want to understand 100% of your project (`backend/` + `sql/` + `tests/` + `frontend/`) with **zero confusion**, and explain the main logic clearly to your mentor during a live sync.
> **Note:** This reflects the **current, updated codebase** as of December 10, 2026 (including the fixed backend and the redesigned Tailwind v4 + React frontend).

---

## 1. The 2-Minute "Explain It to Your Mentor" Script

If your mentor says, *"Walk me through your Expense Tracker project,"* you can read or summarize this exact explanation:

> "This is a full-stack personal expense tracker built from first principles without backend frameworks like FastAPI or ORMs like SQLAlchemy.
>
> There are **3 separate programs** running on my machine:
> 1. **Frontend (React + Vite + Tailwind CSS v4 on port `5173`)**: draws the UI, stores the login token (`JWT`) in `localStorage`, and sends JSON requests with `fetch()`.
> 2. **Backend (Pure Python `http.server` on port `8000`)**: handles CORS, routing, authentication, input validation, and business rules.
> 3. **Database (PostgreSQL on port `5432`)**: permanently stores `users` and `expenses` tables using parameterized SQL via `psycopg`.
>
> Every request through the backend follows 6 clean layers:
> **`server.py` -> `router.py` -> `handlers/` -> `services/` -> `repositories/` -> `db.py` / PostgreSQL.**
> Each layer has only one job, which keeps SQL out of HTTP code and keeps business rules easy to test."

---

## 2. Core Concepts Explained Simply (Zero Confusion)

| Concept | Simple Meaning | Where It Lives |
| --- | --- | --- |
| **HTTP Request** | A message sent from React (`fetch`) to Python (`server.py`) with a **Method** (`GET`, `POST`, `PUT`, `DELETE`), a **Path** (`/expenses`), **Headers** (`Authorization`, `Content-Type`), and optional **JSON Body**. | `frontend/src/api.js` -> `backend/src/server.py` |
| **HTTP Status Code** | A 3-digit number telling React what happened: `200` OK, `201` Created, `204` No Content (`OPTIONS`), `400` Bad Input, `401` Not Logged In / Bad Token, `403` Forbidden, `404` Not Found, `405` Wrong Method, `500` Server Error. | `server.py`, `router.py`, `handlers/*` |
| **CORS (`OPTIONS`)** | Browser security rule: because React runs on `:5173` and Python runs on `:8000` (different ports = different origins), the browser sends a quick `OPTIONS` check first. Python replies `204` with `Access-Control-Allow-*` headers so the real request is allowed. | `_cors_headers()` and `do_OPTIONS()` in `src/server.py` |
| **JSON** | Text format (`{"title": "Coffee", "amount": 4.5}`) used to send data over HTTP. Python converts JSON text <-> Python `dict` using `json.loads()` and `json.dumps()`. | `src/server.py`, `frontend/src/api.js` |
| **`bcrypt` Password Hash** | A slow, **one-way** scrambled string stored in `users.password_hash`. Adds random `salt` characters (`bcrypt.gensalt()`) so two identical passwords look totally different. You can verify a login password against it, but you can **never** reverse it back to plaintext. | `hash_passwd()` & `verify_passwd()` in `src/auth.py` |
| **JWT (`HS256`)** | A signed 3-part login wristband (`HEADER.PAYLOAD.SIGNATURE`) given at login. Anyone can Base64-decode the middle `PAYLOAD` (`{"sub": "4", "iat": ..., "exp": ...}`), so we never put passwords in it. Only the server knows `JWT_SECRET`, so nobody can fake or edit the `SIGNATURE`. Expires in 30 minutes. | `jwt_create()` & `jwt_verify()` in `src/auth.py` |
| **Parameterized SQL (`%s`)** | Putting `%s` placeholders in SQL and passing user values in a separate tuple (`cur.execute(sql, (val,))`). `psycopg` escapes values safely so user input can never become SQL commands (**prevents SQL injection**). | `src/repositories/*.py` |
| **DB Transaction (`@contextmanager`)** | Wraps DB work inside `with get_connection() as conn:`. If everything succeeds, `conn.commit()` saves permanently. If any error happens, `conn.rollback()` undoes partial writes. `finally: conn.close()` always closes the connection. | `src/db.py` |

---

## 3. Complete Backend Explained: File by File

### Layer 0: Database Schema (`backend/sql/schema.sql`)
**1-Sentence Mentor Summary:** *"Defines the two PostgreSQL tables (`users` and `expenses`), enforces data integrity rules in the database itself, and indexes expenses by user and date."*

- **`users` table:**
  - `id SERIAL PRIMARY KEY`: auto-incrementing unique user ID (`1, 2, 3...`).
  - `email VARCHAR(255) NOT NULL UNIQUE`: required, cannot duplicate another user's email.
  - `password_hash TEXT NOT NULL`: stores the `bcrypt` hash string.
  - `created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`: UTC-aware creation timestamp filled automatically by Postgres.
- **`expenses` table:**
  - `id SERIAL PRIMARY KEY`: unique expense ID.
  - `user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE`: foreign key linking each expense to its owner; if a user is deleted, PostgreSQL automatically deletes all of their expenses.
  - `title VARCHAR(255) NOT NULL`: required title.
  - `amount NUMERIC(10, 2) NOT NULL CHECK (amount > 0)`: exact decimal money column (avoids binary `float` rounding bugs); database rejects `<= 0`.
  - `category VARCHAR(50) NOT NULL CHECK (category IN ('Groceries', 'Leisure', 'Electronics', 'Utilities', 'Clothing', 'Health', 'Others'))`: database strictly allows only those 7 TitleCase categories.
  - `expense_date DATE NOT NULL`: calendar date (`YYYY-MM-DD`).
  - `created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`: creation timestamp.
- **Speed index (`idx_expenses_user_date`):**
  - `ON expenses (user_id, expense_date DESC, id DESC)`: lets PostgreSQL jump directly to a user's expenses already sorted newest-first without scanning the entire table.

---

### Layer 1: Environment & DB Connection (`src/config.py`, `src/db.py`)

#### `backend/src/config.py`
**1-Sentence Mentor Summary:** *"Loads `.env` once at startup and crashes immediately if `DATABASE_URL` or `JWT_SECRET` is missing."*
- `BASE_DIR = Path(__file__).resolve().parent.parent`: starts at `src/config.py`, goes up to `src/`, then up to `backend/`.
- `load_dotenv(BASE_DIR / ".env")`: reads `backend/.env` into `os.environ` so secrets stay out of Git.
- Raises `RuntimeError("Missing DATABASE_URL")` or `RuntimeError("Missing JWT_SECRET")` immediately if either is empty.

#### `backend/src/db.py`
**1-Sentence Mentor Summary:** *"Provides `get_connection()`, a `@contextmanager` that opens a PostgreSQL connection, commits on success, rolls back on error, and always closes."*
- `psycopg.connect(database_url)` opens the TCP socket to PostgreSQL.
- `yield conn` hands `conn` to the `with get_connection() as conn:` block in repositories.
- Clean exit -> `conn.commit()`. Any exception -> `conn.rollback(); raise`. Always -> `conn.close()`.

---

### Layer 2: Security Utilities (`src/auth.py`)
**1-Sentence Mentor Summary:** *"Handles password hashing with salted `bcrypt` and signing/verifying 30-minute `HS256` JWT tokens."*
- `hash_passwd(password: str) -> str`: converts string to UTF-8 bytes, generates a random salt (`bcrypt.gensalt()`), hashes, decodes back to string.
- `verify_passwd(plain_passwd: str, hashed_passwd: str) -> bool`: extracts the salt inside `hashed_passwd` and runs `bcrypt.checkpw` to return `True` or `False`.
- `jwt_create(user_id: int, expires_minutes: int = 30) -> str`: builds claims `{"sub": str(user_id), "iat": now, "exp": now + 30m}` in `UTC` and signs with `jwt_secret` (`HS256`).
- `jwt_verify(token: str) -> dict`: decodes and checks signature + `exp`; catches `jwt.InvalidTokenError` and raises `ValueError("Invalid or expired token")`.

---

### Layer 3: Repositories (`src/repositories/user_repo.py`, `expenses_repo.py`)
**1-Sentence Mentor Summary:** *"The only layer that writes SQL; executes parameterized queries and enforces per-user ownership in the database `WHERE` clause."*

#### `user_repo.py`
- `create_user(email, passwd_hash)`: `INSERT INTO users (email, password_hash) VALUES (%s, %s) RETURNING id, email, created_at;` -> returns 3-tuple `(id, email, created_at)`.
- `get_user_by_email(email)`: `SELECT id, email, password_hash, created_at FROM users WHERE email = %s;` -> returns 4-tuple or `None`.
- `get_user_by_id(user_id)`: `SELECT ... WHERE id = %s;` -> returns 4-tuple or `None`.

#### `expenses_repo.py`
- `create_expense(user_id, title, amount, category, expense_date)`: `INSERT ... RETURNING id, user_id, title, amount, category, expense_date, created_at;` -> returns 7-tuple.
- `get_expenses_by_user(user_id, start_date=None, end_date=None)`:
  - Runs static parameterized SQL:
    `WHERE user_id = %s AND (%s::date IS NULL OR expense_date >= %s::date) AND (%s::date IS NULL OR expense_date <= %s::date) ORDER BY expense_date DESC, id DESC;`
  - Why each date appears twice in `(user_id, start_date, start_date, end_date, end_date)`: one `%s` checks `IS NULL` (if `None`, ignore that bound) and the second `%s` compares `expense_date >=` / `<=`.
- `get_expense_by_id(expense_id, user_id)`: `SELECT ... WHERE id = %s AND user_id = %s;` -> returns 7-tuple or `None`.
- `update_expense(expense_id, user_id, title, amount, category, expense_date)`: `UPDATE ... SET ... WHERE id = %s AND user_id = %s RETURNING ...;` -> returns 7-tuple or `None`.
- `delete_expense(expense_id, user_id)`: `DELETE FROM expenses WHERE id = %s AND user_id = %s RETURNING id;` -> returns 1-tuple `(id,)` or `None`.
- **Key security point:** Including `AND user_id = %s` inside `get`, `update`, and `delete` guarantees User A can **never** view, edit, or delete User B's rows.

---

### Layer 4: Services (`src/services/auth_service.py`, `expense_service.py`)
**1-Sentence Mentor Summary:** *"Enforces all business rules and validation before hitting the database, resolves date ranges, and turns raw DB tuples into JSON-safe dictionaries."*

#### `auth_service.py`
- `register_user(email, password)`:
  - Checks `email` is a `str`, trims spaces, lowercases (`Ali@Example.com` -> `ali@example.com`), validates `@` and `.`, validates `password` is a `str` with `len >= 6`.
  - Checks `get_user_by_email(clean_email)` is `None` (else `ValueError("Email already registered")`).
  - Hashes password via `hash_passwd` and inserts via `create_user`.
- `login_user(email, password)`:
  - Validates email & password, fetches user `(user_id, _, stored_hash, _) = user`, checks `verify_passwd`.
  - Raises the **exact same error** (`ValueError("Invalid email or password")`) whether the email does not exist or the password is wrong, so attackers cannot guess registered emails.
  - Mints token via `jwt_create(user_id)` and returns `{"access_token": token, "user_id": user_id, "email": clean_email}`.

#### `expense_service.py`
- `DEFAULT_TZ = ZoneInfo("Asia/Tashkent")`: calculates `"Today"` for relative filters (`week`, `month`, `3months`) consistently in Tashkent time.
- `ALLOWED_CATEGORIES`: maps lowercase keys (`"groceries"`) -> exact TitleCase (`"Groceries"`), matching `sql/schema.sql`.
- `_validate_positive_int`: rejects `bool` (`isinstance(True, int)` is `True` in Python!), non-`int`, and `<= 0`.
- `_validate_expense_fields`: trims `title` (non-empty), checks `amount` is `int`/`float` and not `bool` (`TypeError` if wrong type), checks `amount > 0`, normalizes `category` against `ALLOWED_CATEGORIES`, and parses `expense_date` via `date.fromisoformat` (`YYYY-MM-DD`).
- `_resolve_date_range(period, start_date, end_date)`:
  - `week` / `past_week` -> last 7 days
  - `month` / `past_month` -> last 30 days
  - `3months` / `3_months` / `past_3_months` -> last 90 days
  - `custom` (or `start_date`/`end_date`) -> validates `start_date <= end_date`
- `_serialize_expense(row)`: converts Postgres tuple `(id, user_id, title, amount, category, exp_date, created_at)` into a `dict` with `float(amount)` (from `Decimal`) and `.isoformat()` strings (from `date`/`datetime`) because `json.dumps()` cannot serialize `Decimal` or `date` objects directly.
- If `get`, `update`, or `delete` gets `None` from the repository, the service raises `ValueError("Expense not found")`.

---

### Layer 5: Handlers (`src/handlers/auth_handler.py`, `expense_handler.py`)
**1-Sentence Mentor Summary:** *"HTTP translators: pull fields from headers/JSON bodies, verify Bearer tokens, call services, and map Python exceptions to HTTP status codes."*

#### `auth_handler.py`
- `handle_register(payload)`: validates `dict`, calls `register_user`, unpacks 3-tuple `(user_id, clean_email, created_at)`, returns `201` with `{"user": {...}}` (or `400` on `ValueError`).
- `handle_login(payload)`: validates `dict`, calls `login_user`, returns `200` with `{"access_token", "user_id", "email"}` (or `401` on `ValueError`).

#### `expense_handler.py`
- `_extract_user_id(headers)`:
  - Looks up `Authorization` header, requires `"Bearer <token>"`.
  - Calls `jwt_verify(token)`; catches `ValueError` and raises `PermissionError` so invalid/expired tokens return **`401 Unauthorized`**.
  - Reads `sub` (string user ID) from JWT payload, converts to positive `int` (rejects `bool`/invalid -> `PermissionError`).
- `handle_list_expenses(headers, query)`: reads `period`, `start_date`/`start`, `end_date`/`end`, returns `200 {"expenses": [...]}` (or `401` / `400`).
- `handle_create_expense(headers, payload)`: returns `201 {"expense": ...}` (or `401` / `400`).
- `handle_get_expense(headers, expense_id)`: returns `200 {"expense": ...}` (or `401` / `404` / `400`).
- `handle_update_expense(headers, expense_id, payload)`: returns `200 {"expense": ...}` (or `401` / `404` / `400`).
- `handle_delete_expense(headers, expense_id)`: returns `200 {"deleted": True}` (or `401` / `404` / `400`).
- **Smart status mapping:** catches `(ValueError, TypeError)` and returns **`404`** if `"not found"` is in the error message, else **`400`**. Returning `404` for unowned expenses stops attackers from discovering whether another user's expense ID exists.

---

### Layer 6: Router & HTTP Server (`src/router.py`, `src/server.py`)

#### `backend/src/router.py`
**1-Sentence Mentor Summary:** *"The traffic cop: reads HTTP method, path, and query params, validates integer `<id>` in `/expenses/<id>`, and calls the matching handler."*
- `POST /auth/register` -> `handle_register`
- `POST /auth/login` -> `handle_login`
- `GET /expenses` -> `handle_list_expenses(headers, query)`
- `POST /expenses` -> `handle_create_expense(headers, body)`
- `GET /expenses/<id>` -> `handle_get_expense(headers, expense_id)`
- `PUT` or `PATCH /expenses/<id>` -> `handle_update_expense(headers, expense_id, body)`
- `DELETE /expenses/<id>` -> `handle_delete_expense(headers, expense_id)`
- Non-integer `<id>` -> `400`; wrong HTTP method on `/expenses*` -> `405`; unknown path -> `404`.

#### `backend/src/server.py`
**1-Sentence Mentor Summary:** *"Runs Python's multi-threaded `ThreadingHTTPServer`, handles CORS preflight `OPTIONS`, parses incoming JSON, calls `route_request`, and writes JSON responses."*
- `protocol_version = "HTTP/1.1"`: requires sending `Content-Length` on every response.
- `_cors_headers()`: sets `Access-Control-Allow-Origin` (`CORS_ALLOW_ORIGIN`, default `*`), allowed methods, and allowed headers (`Content-Type, Authorization`).
- `do_OPTIONS()`: responds `204 No Content` with `Content-Length: 0` + CORS headers.
- `_read_json_body()`: checks `Content-Length` (`400` if invalid/negative), reads exact bytes from `self.rfile`, runs `json.loads()`, verifies body is a JSON object (`dict`), else `400`.
- `_dispatch(method)`: extracts `clean_path` + `query` via `urlparse` / `parse_qs`, calls `route_request(...)`, writes JSON via `_send_json(status, payload)` to `self.wfile`, and catches unexpected `ValueError` (`400`), `PermissionError` (`403`), or `Exception` (`500`).
- `main()`: binds `(HOST, PORT)` (`127.0.0.1:8000` default) and calls `server.serve_forever()`.

---

### Automated Tests (`backend/tests/test_api.py`)
**1-Sentence Mentor Summary:** *"Runs 6 `pytest` tests verifying auth, CRUD, ownership isolation, date filters, and real HTTP sockets without touching live PostgreSQL data."*
- `FakeStore` + `store` fixture: uses `pytest`'s `monkeypatch` to swap repository functions in `auth_service` and `expense_service` with fast in-memory Python lists (returning exact same tuples with `Decimal`, `date`, `datetime`).
- `test_password_hash_and_jwt_roundtrip`: checks `bcrypt` and `jwt_create` / `jwt_verify` + expired JWT rejection.
- `test_register_and_login_flows`: checks `201` register, email normalization, `400` duplicate/invalid email, `200` login, `401` wrong password.
- `test_expense_crud_and_ownership_isolation`: checks `401` missing/bad JWT, `201` create, `404` when User B tries to `GET`/`PUT`/`DELETE` User A's expense, `200` update & delete by User A.
- `test_expense_validation_and_router_errors`: checks `bool` amount (`400`), bad category (`400`), bad date (`400`), `/expenses/not-an-int` (`400`), `DELETE /expenses` (`405`), `/unknown` (`404`).
- `test_date_range_filtering`: checks `?period=week|month|3months`, `?start_date=...&end_date=...`, bad period (`400`), `start > end` (`400`).
- `test_http_server_end_to_end`: boots a real `ThreadingHTTPServer` on an ephemeral port (`0`), sends real HTTP `OPTIONS`, `POST /auth/register`, `POST /auth/login`, `POST /expenses`, `GET /expenses?period=week` over sockets, then shuts down cleanly.

---

## 4. Complete Frontend Explained: File by File

The frontend is built with **React 19 + Vite + Tailwind CSS v4** (`@tailwindcss/vite` in `vite.config.js` and `@import "tailwindcss";` in `src/index.css`).

1. **`frontend/index.html` & `src/main.jsx`**
   - `index.html` sets `<title>Expense Tracker</title>`, applies `bg-stone-50 text-stone-900 antialiased`, and provides `<div id="root"></div>`.
   - `src/main.jsx` mounts `<App />` inside `#root` wrapped in `<StrictMode>`.

2. **`frontend/src/constants.js`**
   - Exports `CATEGORIES = ["Groceries", "Leisure", "Electronics", "Utilities", "Clothing", "Health", "Others"]` in one shared file (so Vite Fast Refresh ESLint rules stay happy and `ExpenseForm` + `FilterBar` never drift out of sync).

3. **`frontend/src/api.js`**
   - Defines `API_BASE_URL` (`VITE_API_BASE_URL` or `"http://127.0.0.1:8000"`).
   - `getToken`, `setToken`, `clearToken`, `getUserEmail`, `setUserEmail`: manage `"access_token"` and `"user_email"` in browser `localStorage`.
   - `apiRequest(path, { method = "GET", body })`: attaches `Content-Type: application/json` and `Authorization: Bearer <token>` (if logged in), runs `fetch(...)`, parses JSON safely, and if `!response.ok`, throws an `Error` with `err.status = response.status` attached so `App.jsx` can detect `401` expired tokens.

4. **`frontend/src/App.jsx` (The Brain of the UI)**
   - Holds top-level React state:
     - `token` & `userEmail` (loaded from `localStorage` on startup)
     - `expenses` array, `loadingExpenses`, `listError`
     - Filter state: `period` (`"all" | "week" | "month" | "3months" | "custom"`), `startDate`, `endDate`, `categoryFilter`, `searchQuery`
     - `editingExpense` (`null` when adding, or the selected expense object when editing)
     - `refreshTick` (incremented to re-fetch from backend when an item is added/edited while a date filter is active)
   - `useEffect(...)`: runs whenever `token`, `period`, `startDate`, `endDate`, or `refreshTick` changes. Builds the backend URL via `buildExpensesPath` (`/expenses`, `/expenses?period=week`, or `/expenses?start_date=...&end_date=...`), calls `apiRequest(path)`, and auto-logs out if `err.status === 401`.
   - Computes `visibleExpenses` (applies `categoryFilter` and `searchQuery` in memory), `totalSpend`, and `topCategory` for the 3-card **Spending Summary** strip (`In View`, `Entries`, `Top Category`).
   - Renders `<AuthForm />` when `!token`, or the dashboard (`Header` + `<ExpenseForm key={editingExpense ? editingExpense.id : "new"} />` + Summary Strip + `<FilterBar />` + `<ExpenseTable />`) when logged in.
   - **Why `key={editingExpense ? editingExpense.id : "new"}`?** Whenever you click `Edit` on a row (or `Cancel`), changing `key` makes React mount a fresh `<ExpenseForm>` pre-filled with that row's values cleanly without needing `useEffect` `setState`.

5. **`frontend/src/components/AuthForm.jsx`**
   - Handles both `Log In` (`POST /auth/login`) and `Sign Up` (`POST /auth/register` then auto `POST /auth/login`).
   - Saves `access_token` + `email` via `setToken` / `setUserEmail`, includes an accessible `Show`/`Hide` password toggle, inline error alert, and disabled loading button.

6. **`frontend/src/components/ExpenseForm.jsx`**
   - Works in **Add mode** (`POST /expenses`) when `editingExpense` is `null`, and **Edit mode** (`PUT /expenses/<id>`) when `editingExpense` is set.
   - `getTodayDate()` formats the **local** calendar date (`YYYY-MM-DD`) so early-morning hours in `Asia/Tashkent` do not shift to yesterday's UTC date.

7. **`frontend/src/components/FilterBar.jsx`**
   - Renders segmented **Time Range** buttons (`All`, `Past Week`, `Past Month`, `Last 3 Months`, `Custom`), title **Search**, **Category** dropdown, conditional `From` / `To` date inputs when `Custom` is active, and **Reset filters**.

8. **`frontend/src/components/ExpenseTable.jsx`**
   - Shows loading skeleton rows while `loading` is true, tailored empty states when `expenses.length === 0`, a stacked card layout on mobile (`sm:hidden`), and a clean desktop table (`hidden sm:block`) with category badges, right-aligned `tabular-nums` amounts, **Edit** button, and **2-step Delete confirmation** (`Delete` -> `Confirm` / `Cancel`).

---

## 5. End-to-End Flow: What Happens When You Click "Add Expense"?

1. You fill `"Coffee"`, `4.50`, `"Groceries"`, `"2026-12-10"` in `ExpenseForm.jsx` and click **Add Expense**.
2. `ExpenseForm.jsx` calls `apiRequest("/expenses", { method: "POST", body: { title: "Coffee", amount: 4.5, category: "Groceries", expense_date: "2026-12-10" } })`.
3. `api.js` reads `access_token` from `localStorage` and sends `POST http://127.0.0.1:8000/expenses` with `Authorization: Bearer <jwt>`.
4. Browser (if preflight needed) sends `OPTIONS /expenses` -> `server.py` `do_OPTIONS()` replies `204` + CORS headers -> browser sends `POST /expenses`.
5. `server.py` `_dispatch("POST")` parses JSON body into a Python `dict` and calls `route_request("POST", "/expenses", headers, body, query)`.
6. `router.py` matches `POST /expenses` -> calls `handle_create_expense(headers, body)`.
7. `expense_handler.py` extracts JWT, verifies signature + expiry via `auth.jwt_verify(token)`, gets `user_id` from `"sub"`, and calls `create_user_expense(...)`.
8. `expense_service.py` validates `user_id > 0`, non-empty `title`, `amount > 0` (not `bool`), normalizes `category` to `"Groceries"`, parses `"2026-12-10"`, and calls `expenses_repo.create_expense(...)`.
9. `expenses_repo.py` opens `with get_connection() as conn, conn.cursor() as cur:` (`src/db.py`), runs parameterized `INSERT INTO expenses (...) VALUES (%s, %s, %s, %s, %s) RETURNING ...;`.
10. Leaving `get_connection()` commits the transaction to PostgreSQL and closes the socket.
11. `expense_service.py` serializes `Decimal`/`date`/`datetime` to JSON-safe types; `expense_handler.py` returns `(201, {"expense": ...})`; `server.py` sends `HTTP/1.1 201 Created` + CORS headers + JSON.
12. `App.jsx` receives `data.expense` and updates React state so the new row + updated totals appear on screen immediately!

---

## 6. Mentor Q&A Cheat Sheet (Top 12 Questions & Exact Spoken Answers)

1. **"Walk me through the folder structure of `backend/`."**
   "`sql/` holds the schema; `src/config.py` loads `.env`; `src/db.py` manages PostgreSQL transactions; `src/auth.py` handles `bcrypt` and `JWT`; `src/repositories/` runs SQL; `src/services/` enforces validation and serialization; `src/handlers/` translates HTTP and status codes; `src/router.py` matches routes; `src/server.py` runs `ThreadingHTTPServer`; `tests/` holds `pytest` tests."
2. **"Why did you add a `services/` layer?"**
   "To keep business validation, date-range logic, and JSON serialization separate from both HTTP headers (`handlers/`) and raw SQL (`repositories/`)."
3. **"How do you prevent SQL injection?"**
   "Every query in `user_repo.py` and `expenses_repo.py` uses `%s` placeholders with parameter tuples in `cur.execute(sql, params)` instead of string interpolation."
4. **"How do you stop User A from modifying User B's expenses?"**
   "First, `_extract_user_id` gets `user_id` strictly from the verified JWT `sub` claim (never trusted from the JSON body). Second, every `SELECT`, `UPDATE`, and `DELETE` in `expenses_repo.py` filters `WHERE id = %s AND user_id = %s`."
5. **"Why return `404` instead of `403` when accessing someone else's expense?"**
   "Filtering by `AND user_id = %s` returns `None`, which returns `404 Expense not found` so attackers cannot even probe which expense IDs exist in the database."
6. **"Why `bcrypt` instead of SHA-256 for passwords?"**
   "`bcrypt` automatically salts every password (`gensalt()`) and is intentionally slow, defending against rainbow-table and brute-force attacks."
7. **"What happens if someone edits the JWT payload in `localStorage`?"**
   "The `HS256` signature no longer matches `JWT_SECRET`, so `jwt_verify` catches `jwt.InvalidTokenError` and `expense_handler` returns `401 Unauthorized`."
8. **"Why check `isinstance(amount, bool)` in `expense_service.py`?"**
   "Because in Python `bool` is a subclass of `int` (`isinstance(True, int) == True`), so without that check JSON `{"amount": true}` would pass as `1.0`."
9. **"Why do `expenses` columns use `NUMERIC(10, 2)` and `_serialize_expense`?"**
   "`NUMERIC(10, 2)` avoids floating-point rounding errors in PostgreSQL. Since `psycopg` returns Python `Decimal` and `date` objects that `json.dumps()` cannot serialize, `_serialize_expense` converts them to `float` and ISO-8601 strings."
10. **"How do your date filters work across frontend and backend?"**
    "`FilterBar.jsx` sends `?period=week|month|3months` or `?start_date=YYYY-MM-DD&end_date=YYYY-MM-DD`. `expense_service.py` resolves dates in `Asia/Tashkent` timezone, and `expenses_repo.py` filters in SQL using `(%s::date IS NULL OR ...)` backed by `idx_expenses_user_date`."
11. **"How do your `pytest` tests work without breaking real DB rows?"**
    "`tests/test_api.py` uses a `FakeStore` fixture with `monkeypatch` to replace repository functions in memory, plus a real `ThreadingHTTPServer` socket test."
12. **"Why did you use `key={editingExpense ? editingExpense.id : 'new'}` on `ExpenseForm`?"**
    "Changing `key` makes React reset and initialize the form cleanly when switching between Add and Edit modes without needing `setState` inside `useEffect`."

---

## 7. Current Project Status & Remaining Items

- **Already Built & Verified:**
  - Backend: all layers implemented and verified (`uv run ruff check src tests` pass, `uv run pyright src tests` 0 errors, `uv run pytest -v` 6/6 passed, live PostgreSQL + HTTP smoke test verified).
  - Frontend: Tailwind CSS v4 UI with Sign Up / Log In, password toggle, Add / Edit / 2-step Delete, Time Range + Category + Search filters, summary cards, mobile cards, `401` auto-logout (`npm run lint` and `npm run build` pass).
- **Still Remaining:**
  1. Configure GitHub Actions CI (`.github/workflows/ci.yml`) for `backend` (`ruff`, `pyright`, `pytest`) and `frontend` (`eslint`, `prettier`, `vite build`).
  2. Update `JWT_SECRET` in `backend/.env` to 32+ characters to clear PyJWT's `InsecureKeyLengthWarning`.
  3. Complete your own line-by-line review so you feel 100% comfortable explaining every module live.

---

## 8. Commands to Run Everything Anytime

```bash
# Terminal 1: Start Backend (:8000)
cd /home/muslimbek/Desktop/Soft_Landing/exp_tracker_webapp/backend
uv run python -m src.server

# Terminal 2: Start Frontend (:5173)
cd /home/muslimbek/Desktop/Soft_Landing/exp_tracker_webapp/frontend
npm run dev

# Run All Checks
cd /home/muslimbek/Desktop/Soft_Landing/exp_tracker_webapp/backend
uv run ruff check src tests && uv run pyright src tests && uv run pytest -v

cd /home/muslimbek/Desktop/Soft_Landing/exp_tracker_webapp/frontend
npm run lint && npm run build
```
