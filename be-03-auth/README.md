# BE-03: Auth, login and protect

An API where people can sign up, log in and log out, and where some routes only answer if you're logged in. Supabase Auth stores the accounts and issues the tokens; this FastAPI server checks the token on every protected request. Week 4 of the FlyRank Backend AI Engineering track.

## Run it

You need Python 3.10+ and a free [Supabase](https://supabase.com) project.

**1. Set up Supabase.** In your project's dashboard:

- Under **Authentication → Sign In / Providers → User Signups**, turn off **Confirm email**. This is for local practice only: it lets a new account log in without clicking an email link.
- Copy the **Project URL** and the **publishable** key (`anon` in older projects) from **Project Settings**. The secret key isn't needed.

**2. Set the environment variables.**

```bash
cd be-03-auth
cp .env.example .env
```

| Variable | Value |
|----------|-------|
| `SUPABASE_URL` | The project URL, like `https://abcd1234.supabase.co`, with nothing after `.co` |
| `SUPABASE_KEY` | The publishable key, starting with `sb_publishable_` |

`.env` is in `.gitignore`, so the keys never reach GitHub.

**3. Install and start.**

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app
```

The server logs `Server running and connected to Supabase`. If the URL or key is wrong it refuses to start. The API is at <http://localhost:8000> and the docs at <http://localhost:8000/docs>.

## API reference

| Method | Path | Needs a token | Success | Errors |
|--------|------|---------------|---------|--------|
| POST | `/auth/signup` | No | `201` with id, email and created_at | `400` missing or invalid input, email already registered |
| POST | `/auth/login` | No | `200` with access and refresh tokens | `400` missing input, `401` wrong email or password |
| POST | `/auth/logout` | Yes | `204` | `401` |
| GET | `/public/info` | No | `200` | |
| GET | `/protected/profile` | Yes | `200` with id, email and created_at | `401` |
| GET | `/protected/dashboard` | Yes | `200` | `401` |

Protected routes expect the header `Authorization: Bearer <access_token>`. Errors always look like `{"error": "..."}`. Any route that talks to Supabase can also return `429` if Supabase is rate limiting, or `503` if it can't be reached.

## Try it

Real output, with the tokens shortened:

```text
$ curl -X POST localhost:8000/auth/signup -H 'Content-Type: application/json' -d '{"email":"test@example.com","password":"..."}'
{"id":"361fee37-e570-42d5-b21d-a2964af8a5b8","email":"test@example.com","created_at":"2026-12-23T17:36:34.578033Z"}      201

$ curl -X POST localhost:8000/auth/login -H 'Content-Type: application/json' -d '{"email":"test@example.com","password":"..."}'
{"access_token":"eyJhbG...","refresh_token":"fb2zwy...","token_type":"bearer","expires_in":3600}      200

$ curl localhost:8000/protected/profile -H "Authorization: Bearer $TOKEN"
{"id":"361fee37-e570-42d5-b21d-a2964af8a5b8","email":"test@example.com","created_at":"2026-12-23T17:36:34.578033Z"}      200

$ curl localhost:8000/protected/profile
{"error":"Access token required"}      401

$ curl localhost:8000/protected/profile -H "Authorization: Bearer $TOKEN_WITH_ONE_CHARACTER_CHANGED"
{"error":"Invalid or expired token"}      401

$ curl -X POST localhost:8000/auth/logout -H "Authorization: Bearer $TOKEN"
      204

$ curl localhost:8000/protected/profile -H "Authorization: Bearer $TOKEN"
{"error":"Invalid or expired token"}      401
```

## Swagger UI

![Swagger UI with padlocks on the three protected routes](docs/swagger.png)

To use a protected route from the browser: run `POST /auth/login`, copy the `access_token`, click **Authorize**, paste it, then use **Try it out**.

## How the guard works

```text
request → access_token()    is there a Bearer token?         no → 401 "Access token required"
        → current_user()    does Supabase accept the token?  no → 401 "Invalid or expired token"
        → the route         runs only for a verified user
```

Both steps are FastAPI dependencies. A route becomes protected by asking for the user, with no token code of its own:

```python
@app.get("/protected/dashboard")
def dashboard(user: CurrentUser):
```

## Tests

```bash
pip install -r requirements-dev.txt
pytest --cov=main
```

19 tests, 100% line coverage of `main.py`. They use a fake Supabase, so they need no keys or network. I also checked every route by hand against a real Supabase project.

## Design decisions

- **Supabase checks every token.** The server could verify the token's signature by itself, which is faster, but a logged-out token would keep working until it expired. Asking Supabase costs one network call per request and makes logout take effect immediately.
- **Wrong email and wrong password get the same login message.** Different messages would tell an attacker which emails have accounts. Sign-up still reveals this with "User already registered", which is a side effect of having email confirmation off.
- **A new Supabase client for each request.** The client remembers the last person who logged in, so sharing one between requests could mix users up.
- **Logout ends only the current session.** Other devices stay logged in.
- **A Supabase outage is a `503`, not a `401`.** Otherwise people would be told their password is wrong when the real problem is the service.
