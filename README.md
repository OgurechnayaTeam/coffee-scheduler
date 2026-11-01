# Coffee Scheduler

A six-week student project: a demo staff-scheduling service for a small cafe chain.

## Stack
- Backend: Python 3.12, Django 5.2, Django REST Framework
- Frontend: React, TypeScript, Vite, Bootstrap
- Database: PostgreSQL
- Local development: Docker Compose

## MVP
Manager and employee roles; branches and employees; weekly shift creation, editing and publishing; employee schedule view; availability requests; shift swaps with manager approval; overlapping-shift validation.

## Run with Docker
1. Copy `.env.example` to `.env`.
2. Run `docker compose up --build`.
3. In another terminal run:
   ```bash
   docker compose exec backend python manage.py migrate
   docker compose exec backend python manage.py createsuperuser
   ```
4. Open frontend at http://localhost:5173, API at http://localhost:8000/api/, admin at http://localhost:8000/admin/.

## Development
Backend: `cd backend && python -m venv .venv && pip install -r requirements.txt && python manage.py runserver`.
Frontend: `cd frontend && npm install && npm run dev`.

## First milestone
Complete one vertical slice: manager creates a branch and employee, adds a shift, and sees it in the weekly schedule. Keep business rules in Django and the UI in React.

Use feature branches and small pull requests. Never commit real secrets or `.env` files.
