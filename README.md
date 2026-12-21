# Pantry to Plate

Pantry to Plate is a private meal planner. Create an account, track pantry
ingredients, save recipes, and see which recipes can be made with the ingredients
you have. The React frontend talks to a Flask REST API backed by SQLAlchemy.

## Features

- Email and password sign-up and sign-in with Argon2 password hashing.
- Short-lived JWTs in HttpOnly, SameSite cookies; browser mutations require a
  CSRF-prevention header.
- User-owned pantry items and recipes, with ownership enforced on every read
  and write.
- Full create, read, update, and delete for pantry items and recipes.
- Responsive React interface, persistent login state, pantry editing, and recipe
  ingredient matching.

## Local setup

Requirements: Python 3.10+ and Node.js 18+.

From the repository root, create a local environment file and replace the
placeholder with a unique random signing key:

```powershell
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Set the generated value as `SECRET_KEY` in `.env`. Environment files are
gitignored; never commit production secrets.

Install backend dependencies and start Flask from the `backend` directory:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
Set-Location backend
python -m flask --app app.main:create_app run --host 127.0.0.1 --port 5555
```

In a second terminal, start the React development server:

```powershell
Set-Location frontend
npm install
npm run dev
```

Open the Vite URL (normally `http://localhost:5173`). Vite proxies `/api`
requests to Flask on port 5555. The frontend can instead target a separately
hosted API with the build-time `VITE_API_URL` environment variable.

Run the backend tests from the backend directory:

```powershell
Set-Location backend
python -m pytest tests
```

## Configuration and deployment

Configure these environment variables for the backend:

| Variable | Purpose | Local default |
| --- | --- | --- |
| `SECRET_KEY` | Signs access JWTs; required to start the app | None |
| `DATABASE_URL` | SQLAlchemy database connection | `sqlite:///./meal_planner.db` |
| `ACCESS_TOKEN_MINUTES` | JWT lifetime | `60` |
| `FRONTEND_ORIGIN` | Exact allowed browser origin for credentialed CORS | `http://localhost:5173` |
| `COOKIE_SECURE` | Set to `true` to require HTTPS for the auth cookie | `false` |
| `COOKIE_SAMESITE` | Cookie site policy (`Lax`, `Strict`, or `None`) | `Lax` |

For production, set a unique high-entropy `SECRET_KEY`, use a persistent
database, serve the frontend and API over HTTPS, set `COOKIE_SECURE=true`, and
set `FRONTEND_ORIGIN` to the deployed frontend's exact origin. Build the
frontend with `npm run build`. A production WSGI server is included:

```powershell
Set-Location backend
waitress-serve --call app.main:create_app
```

For frontend/API deployments on separate sites, set `COOKIE_SAMESITE=None` and
`COOKIE_SECURE=true` (HTTPS is required). Keep the CORS origin restricted to the
frontend.

The default SQLite database is suitable for local development, not ephemeral
deployment storage. Run schema migrations as part of production database
changes; the starter app creates its initial tables on startup.

## API routes

All routes are namespaced under `/api`. Sign-up and login set an HttpOnly auth
cookie and return the user. Authenticated browser `POST`, `PUT`, and `DELETE`
requests include `X-Requested-With: XMLHttpRequest`; the frontend adds it
automatically. Non-browser API clients can keep and send the auth cookie with a
cookie jar.

| Method | Route | Authentication | Description |
| --- | --- | --- | --- |
| `POST` | `/api/auth/signup` | No | Register and sign in |
| `POST` | `/api/auth/login` | No | Sign in |
| `GET` | `/api/auth/me` | Yes | Get the current user |
| `POST` | `/api/auth/logout` | Yes | Clear the auth cookie |
| `GET` | `/api/pantry` | Yes | List the current user's pantry |
| `POST` | `/api/pantry` | Yes | Add an item (matching name/unit quantities are combined) |
| `PUT` | `/api/pantry/<item_id>` | Yes | Update an owned pantry item |
| `DELETE` | `/api/pantry/<item_id>` | Yes | Delete an owned pantry item |
| `GET` | `/api/recipes` | Yes | List owned recipes and pantry matches |
| `POST` | `/api/recipes` | Yes | Create a recipe |
| `PUT` | `/api/recipes/<recipe_id>` | Yes | Update an owned recipe |
| `DELETE` | `/api/recipes/<recipe_id>` | Yes | Delete an owned recipe |

Invalid input returns a JSON `detail` message. Attempts to access another
user's items return `404` to avoid disclosing whether a resource exists.
