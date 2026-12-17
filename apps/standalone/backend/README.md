# Map Explorer standalone backend

A Django project that stores S3 connections. Admins manage them in Django admin. This covers the connection model, the admin and `/health` (issue #5). The public catalogue API and S3 proxy come in issue #6.

## Environment variables

| Variable | Required | Default | Purpose |
| --- | --- | --- | --- |
| `SECRET_KEY` | Yes, unless `DEBUG` is on | Insecure dev key when `DEBUG` is on | Django secret key. |
| `DEBUG` | No | `false` | Set to `true` for local work. |
| `ALLOWED_HOSTS` | In production | empty | Comma-separated host names. |
| `CSRF_TRUSTED_ORIGINS` | Behind an HTTPS proxy | empty | Comma-separated origins, such as `https://maps.example.com`. |
| `DATABASE_URL` | No | `sqlite:///db.sqlite3` | Database URL. Use PostgreSQL in Docker. |
| `MAP_EXPLORER_ENCRYPTION_KEY` | To save or read connections | none | Fernet key that encrypts the access key and secret key in the database. If you lose it, stored credentials cannot be read. |

## Run locally

Requires Python 3.12 and [uv](https://docs.astral.sh/uv/).

```sh
cd apps/standalone/backend
uv sync
export DEBUG=true
export MAP_EXPLORER_ENCRYPTION_KEY=$(uv run python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())")
uv run python manage.py migrate
uv run python manage.py createsuperuser
uv run python manage.py runserver
```

Open `http://localhost:8000/admin/`, add an S3 connection, then select it in the list and run the "Test connection" action. `http://localhost:8000/health` returns `{"status": "ok"}`.

When you edit a connection, leave the secret key blank to keep the stored one.

## Tests and checks

```sh
uv run pytest
uv run ruff check .
uv run black --check .
uv run python manage.py makemigrations --check --dry-run
```

Tests use SQLite and a mocked S3 (moto), so they need no running services.
