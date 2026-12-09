# Final Project backend

Flask + SQLAlchemy (SQLite) REST API for the community feed. It follows the same structure as the
Lab 8 Student Enrollment backend: bcrypt password hashes, JWT login cookies with CSRF protection,
and separate modules for extensions, models, database functions, and secrets.

## Files
| File | Purpose |
|---|---|
| `app.py` | Flask app, configuration, and every route |
| `extensions.py` | shared SQLAlchemy / Bcrypt / JWT objects (same as Lab 8) |
| `database_models.py` | `User`, `Post`, `Comment`, `Reaction` models (`toDict()` for JSON) |
| `database_functions.py` | `createUser`, `createPost`, `createComment`, example data |
| `encryption.py` | creates/reads the secret key files in `instance/` (same as Lab 8) |
| `test_api.py` | automated tests |

## Run (macOS / Linux)
    python3 -m venv .venv
    source .venv/bin/activate
    python3 -m pip install -r requirements.txt
    python3 app.py            # http://127.0.0.1:5001  (set PORT=... to change)

Windows: `py -m venv .venv`, `.venv\Scripts\activate`, `py -m pip install -r requirements.txt`, `py app.py`.

First start creates the database and example data. Example accounts (password `password123`):
`exampleuser`, `alice`, `bob`. **Local coursework demos only; change before any public deployment.**
To reseed, stop the server and delete `instance/final_project.sqlite`.

## Test
    python3 -m unittest -v    # uses a temporary database

## Endpoints (JSON). Everything except register/login needs the login cookie.
Write requests (POST, PATCH, DELETE) also need the `X-CSRF-TOKEN` header (the `api()` helper in
`common.js` already adds it).

| Method | URL | Notes |
|---|---|---|
| POST | /api/register | {username, email, password} -> 201, also logs in |
| POST | /api/login | {username, password} -> {message, user} |
| POST | /api/logout | |
| GET | /api/me | current user |
| GET | /api/posts | ?category=Homework &limit=20 (max 50) &before=<post id> -> {posts, next_before} |
| POST | /api/posts | {content, category} (category optional, default General) |
| PATCH | /api/posts/<id> | {content}, author only |
| DELETE | /api/posts/<id> | author only; its comments and reactions go too |
| POST | /api/posts/<id>/reaction | {value: 1 like, -1 dislike, 0 remove}; one per user per post |
| GET / POST | /api/posts/<id>/comments | POST {content} |
| DELETE | /api/comments/<id> | author only |
| GET | /api/categories | names with post counts |

Post JSON: `id, author{id,username}, category, content, createdAt, likes, dislikes, comment_count, my_reaction, is_mine`.
Errors look like `{"error": "message"}` with status 400, 401, 403, 404, or 409.
Categories: Class Project, Personal Project, Homework, General (edit `CATEGORIES` in `database_models.py`).

## Notes
- Login tokens last 8 hours (`JWT_ACCESS_TOKEN_EXPIRES` in app.py); the library default is 15 minutes.
- Passwords are limited to 72 bytes because bcrypt cannot hash more.
- Never commit `instance/` (secrets and database). It is in `.gitignore`.
- Not included yet: login rate limiting, password reset, email verification.
