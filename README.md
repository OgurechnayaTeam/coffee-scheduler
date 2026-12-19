# Coffee Scheduler

[Русская версия](README.ru.md) · [Feature roadmap (RU)](ROADMAP.md) · [Latest release](https://github.com/OgurechnayaTeam/coffee-scheduler/releases/latest)

Coffee Scheduler is a student project for planning shifts in a small café chain. The goal is for a manager to schedule shifts around employee preferences and for baristas to check their hours and see who works alongside them.

## Current status

- **Sign-in** uses the Django API. Create the first manager account in Django admin or load the test data below.
- **The schedule** loads shifts for the selected week from Django. Managers can review preferences and create, edit and publish shifts. Employees can confirm published shifts and see their planned hours and colleagues. Use the menu in the sidebar for profiles, attendance, swaps and hours reports.
- **The staff directory** loads accounts from Django. Employees can search, filter and view cards. Managers can create accounts and save changes to names, job titles, roles, cafés, status and credentials. Job titles control schedule filters. Only roles grant manager access. Manage Django administrators in Django admin.

Use test data only. The API does not yet enforce all role restrictions.

## Run with Docker

From a checkout or the extracted `coffee-scheduler-sources.zip` release archive, open the folder containing `docker-compose.yml`.

1. Copy `.env.example` to `.env` and set a private `DJANGO_SUPERUSER_PASSWORD`. Keep `.env` out of Git.
2. Run `docker compose up --build`. The backend waits for PostgreSQL, applies migrations and creates the administrator on first startup.
3. Sign in to [Django admin](http://localhost:8000/admin/) with `DJANGO_SUPERUSER_LOGIN` (default `admin`) and the password you set.
4. Create two users, one manager («Управляющий») and one employee («Сотрудник»). Use either of those accounts to sign in to the [web app](http://localhost:5173/).

Open the [API documentation](http://localhost:8000/api/docs/) while the server is running. Stop the services with `docker compose down`.

## Load test data

After startup, run this command from the project root against a **test database**. You can skip manual account creation.

```sh
docker compose exec backend python manage.py seed_demo
```

Without Docker, activate the virtual environment in `backend/`, run `python manage.py migrate`, then `python manage.py seed_demo`.

The command creates two cafés, six accounts and 24 shifts around today. Sign in to the [web app](http://localhost:5173/) as `demo_manager`, `demo_anna` (barista) or `demo_ivan` (cook). Save the shared password printed on the first run. To supply your own, set `DEMO_PASSWORD` in the backend environment before running the command.

Rerunning with the same logins leaves existing data and passwords untouched. To add a separate dataset, append `--prefix training` for logins such as `training_anna`. Use `--date YYYY-MM-DD` to choose a different reference day. See the [roadmap scenarios](ROADMAP.md#проверка-после-загрузки-данных) for examples.

## Develop without Docker

The backend uses Python 3.12, Django 5.2 and Django REST Framework. Set `DJANGO_SUPERUSER_PASSWORD` in `backend/.env` to create the administrator. Leave `POSTGRES_HOST` empty to use SQLite. Environment variables take precedence over the file.

```sh
cd backend
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
sh start.sh
```

The frontend uses React, TypeScript, Vite and Bootstrap. Open a second terminal at the project root and run these commands with Node.js and npm installed.

```sh
cd frontend
npm install
npm run dev
```

## Server startup

- `DJANGO_AUTO_MIGRATE` defaults to `1`. Set it to `0` if you run migrations separately.
- `DJANGO_CREATE_SUPERUSER` defaults to enabled when a password is supplied. Set it to `0` to skip account creation or `1` to require the administrator account.
- An existing administrator keeps their password. Startup stops if the configured login belongs to a regular user.

Before upgrading an existing installation, back up PostgreSQL and keep its Docker volume. If a migration fails, check `docker compose logs backend`, resolve the error and restart the backend to resume pending migrations.

Compose runs development servers. For a deployment with multiple replicas, run `python manage.py bootstrap` once against the target database and set both startup flags to `0` on the replicas. Use a production WSGI or ASGI server, set `DJANGO_DEBUG=0` and configure a private secret key, allowed hosts and database credentials.
