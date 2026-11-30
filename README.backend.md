# HamFit backend

Django serves the account, training profile, plan, and workout APIs. Use the shared Supabase PostgreSQL project for development and test with synthetic data.

## Run on Windows

From the repository root, using PowerShell:

```powershell
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
if (!(Test-Path -LiteralPath .env)) { Copy-Item .env.example .env }
```

In the dedicated Supabase development project, disable the **Data API**. Open **Connect → Session pooler**, copy the PostgreSQL URI, and fill in the database password. Percent-encode reserved password characters. Save it as `DATABASE_URL` in the ignored root `.env` or in Django's process environment. Django uses TLS for Supabase hosts. To verify the server certificate and hostname, also set `PGSSLROOTCERT` to the CA bundle for the connection. [Connect to PostgreSQL](https://supabase.com/docs/guides/database/connecting-to-postgres) · [Configure the Data API](https://supabase.com/docs/guides/api/securing-your-api)

```powershell
.venv/Scripts/python manage.py migrate
.venv/Scripts/python manage.py seed_demo
.venv/Scripts/python manage.py runserver
```

Run migrations from one checkout when the schema changes. Each teammate can run Django locally against the same test database if they need backend access. For browser-only testing, give the frontend teammate a reachable Django API URL and let them register a test account. To host a shared preview, use HTTPS with a real secret key, SMTP, and `DJANGO_DEBUG=0`. Set `DJANGO_PROXY_COUNT` to the number of trusted proxies in front of Django, and have the proxy set trusted forwarded headers. Serve only the frontend assets from the static document root and route API requests to Django through the same origin for cookie authentication.

When running locally without SMTP, Django writes verification and reset links to the backend console. The frontend email forms should take `uid` and `token` from the query string and submit them to the corresponding API endpoint. Configure `DJANGO_FRONTEND_URL` to point to the frontend that serves these pages. To give a teammate a preverified sandbox account, run `python manage.py seed_demo --email trainee@example.test --phone 09123456789` with an unused test number. Share the generated password privately.

## Frontend handoff

The OpenAPI contract is at `/api/v1/schema/`. Generate a standalone copy from the repository root with `python manage.py spectacular --file openapi.yaml --validate`. Requests and responses are JSON.

1. Fetch `GET /api/v1/auth/csrf/`. Keep the `csrf_token` and send it as the `X-CSRFToken` header on writes. Preserve cookies with `credentials: "include"` when running the frontend from another configured origin. Fetch a new token after login. Register with `full_name`, `email`, `phone`, and `password`. Verify through `POST /api/v1/auth/verify-email/`. Log in with `identifier` and `password`.
2. Save the profile with `PUT /api/v1/profile/`. Example:

   ```json
   {
     "age": 25,
     "height_cm": "175.00",
     "weight_kg": "70.00",
     "goal": "fitness",
     "training_level": "beginner",
     "training_days": 3,
     "session_minutes": 30,
     "training_place": "home",
     "equipment": [],
     "limitations": []
   }
   ```

3. Request the initial plan with `POST /api/v1/plan/`. It repeats weekly from `start_date`. Add each session's `day_offset` to that date, then repeat every seven days. A repeat request returns the user's active plan. Handle `409` with `profile_required` or `no_matching_plan`. The sandbox templates match profiles with a session duration of at least 15 minutes and an empty limitations list. Their instructions are placeholders.
4. Start or resume a scheduled session with `POST /api/v1/sessions/` and `{"scheduled_date": "YYYY-MM-DD"}`. Dates follow Tehran time. Use the session ID, the exercise's `position`, and a one-based set number to save each set:

   ```http
   PUT /api/v1/sessions/42/exercises/0/sets/1/
   ```

   ```json
   {"reps": 8, "load_kg": "10.00", "completed": true, "expected_revision": 0}
   ```

   Use `expected_revision: 0` for the first write and the last acknowledged revision for each edit. If the request times out, retry the same payload. Persist pending payloads locally per account and submit pending updates in order after the connection returns. A `stale_set` response includes `current_set` for reconciliation. For an unweighted set, use `"load_kg": null`.
5. Once every set has been acknowledged, post to `/api/v1/sessions/{session_id}/finish/`. A `sets_incomplete` response means the session is still in progress. Fetch a session by ID to resume it. Fetch `GET /api/v1/sessions/history/` for paginated, completed sessions.

## Verify the backend

This test command uses an isolated in-memory SQLite database. The shared Supabase development database is used by the running backend.

```powershell
$env:HAMFIT_TESTING = "1"
$env:DJANGO_DEBUG = "1"
.venv/Scripts/python manage.py test
.venv/Scripts/python manage.py spectacular --validate
Remove-Item Env:HAMFIT_TESTING, Env:DJANGO_DEBUG
```

Use Django Admin to manage exercises, template days, and prescriptions. Each template starts at offset zero and has two to six session days. An approved template participates in selection when its schedule, equipment, supported limitation codes, and configured profile filters match. Publish new template versions when changing approved content. The API keeps copies of previous prescriptions and results.
