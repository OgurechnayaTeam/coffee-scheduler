# ☕ Coffee Scheduler

**A six-week student project in full-stack web development**

A demo app for exploring how a small café chain could plan and view staff shifts.

**[Инструкция по запуску и использованию](USAGE.ru.md)** · [Latest stable release](https://github.com/OgurechnayaTeam/coffee-scheduler/releases/latest) · [Run with Docker](#run-with-docker)

## Stack
- Backend: Python 3.12, Django 5.2, Django REST Framework
- Frontend: React, TypeScript, Vite, Bootstrap
- Database: PostgreSQL
- Local development: Docker Compose

## MVP
Manager and employee roles; branches and employees; weekly shift creation, editing and publishing; employee schedule view; availability requests; shift swaps with manager approval; overlapping-shift validation.

## Run with Docker

Download `coffee-scheduler-sources.zip` from **Assets** on the [latest stable release](https://github.com/OgurechnayaTeam/coffee-scheduler/releases/latest) page. Extract the ZIP and open a terminal in the `coffee-scheduler` folder. You can run the app directly from that folder without cloning the repository.

1. Copy `.env.example` to `.env` and set `DJANGO_SUPERUSER_PASSWORD` to a private password.
2. Run `docker compose up --build`. The backend waits for PostgreSQL, applies migrations, and creates the administrator.
3. Open the frontend at http://localhost:5173 and sign in to Django admin at http://localhost:8000/admin/ with `DJANGO_SUPERUSER_LOGIN` (default `admin`) and your configured password.

## Startup configuration

Compose reads the root `.env`. For a native start, export the same variables or put them in `backend/.env`. Process environment variables take precedence. Leave `POSTGRES_HOST` empty for SQLite.

| Variable | Behavior |
| --- | --- |
| `DJANGO_AUTO_MIGRATE` | Defaults to `1`. Set to `0` when migrations are managed separately. |
| `DJANGO_CREATE_SUPERUSER` | Defaults to enabled when a password is supplied. Set to `0` to skip creation or `1` to require the configured account. |
| `DJANGO_SUPERUSER_LOGIN` | Defaults to `admin`. An existing superuser keeps its password. A login collision with an ordinary user stops startup. |
| `DJANGO_SUPERUSER_PASSWORD` | Required to create the account. Supply it through a private environment file or your deployment's secret manager. |

For production, run `python manage.py bootstrap` once as a release step against the target database before starting replicas. Set both startup flags to `0` on the replicas. The backend image accepts a server command after its entrypoint. Supply an installed production WSGI or ASGI server, set `DJANGO_DEBUG=0`, and configure a private Django secret key, allowed hosts, and database credentials. The provided Compose file runs development servers.

### Updating an existing PostgreSQL deployment

Back up the database, keep the existing PostgreSQL volume, and deploy the new backend image. With `DJANGO_AUTO_MIGRATE=1`, startup reads Django’s migration history and applies pending migrations before serving requests. A current database requires no migration work. If migration fails, the backend exits with an error. Check `docker compose logs backend` for the cause. Earlier successful migrations can already be committed. After resolving the cause, restart the backend to resume.

## Development
Backend: `cd backend && python -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt && sh start.sh`.
Frontend: `cd frontend && npm install && npm run dev`.

## First milestone
Complete one vertical slice: manager creates a branch and employee, adds a shift, and sees it in the weekly schedule. Keep business rules in Django and the UI in React.

Use feature branches and small pull requests. Never commit real secrets or `.env` files.
