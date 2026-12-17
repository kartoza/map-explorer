# Map Explorer standalone backend

A Django project that stores S3 connections. Admins manage them in Django admin. It also serves an anonymous, read-only catalogue API for connections marked public.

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

## API

Only connections with "Is public" checked are visible. Everything is anonymous. A private connection, an unknown one and a key that is not allowed all return the same 404.

- `GET /health`: `{"status": "ok"}`.
- `GET /api/catalogue`: per public connection, its Portolan catalog layers and GeoPackage groups (`fromCatalog: true`), or its scanned map-ready files when the bucket has no catalog.
- `GET /api/layers`: `{"hasConnections", "entries"}` with every `.pmtiles`, `_3857` COG and `.copc.laz` file, for the map search box.
- `GET /api/collections`: the layer groups (one per GeoPackage sub-catalog).
- `GET /api/collections/<id>`: one group with its items. 404 if unknown or not public.
- `GET` or `HEAD /api/proxy/<connection id>/<key>`: streams the object. Supports one `Range` (206, or 416 when out of range). Serves only map-ready files, `styles/*.json` and thumbnails.
- `POST /api/presigned/<connection id>/<key>`: `{"url"}` valid for one hour. Thumbnails only.

Catalogue, layers and collections responses are cacheable for 60 seconds. Proxied files for 1 hour, styles for 60 seconds.

## Tests and checks

```sh
uv run pytest
uv run ruff check .
uv run black --check .
uv run python manage.py makemigrations --check --dry-run
```

Tests use SQLite and a mocked S3 (moto), so they need no running services.
