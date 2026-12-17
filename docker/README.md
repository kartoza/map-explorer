# Docker

One image runs the whole standalone app: the Django API and admin, and the built frontend. The compose file adds PostgreSQL and a MinIO server with sample data, for a local demo.

## Run the demo

From the repository root:

```sh
docker compose -f docker/docker-compose.yml up --build
```

Services:

| Service | What it is | Host port |
| --- | --- | --- |
| `app` | Map Explorer (image `ghcr.io/kartoza/map-explorer:local`) | 8000 (`APP_PORT`) |
| `db` | PostgreSQL 17 | none |
| `minio` | MinIO, API and console | 9000 (`MINIO_API_PORT`), 9001 (`MINIO_CONSOLE_PORT`) |
| `minio-init` | Runs once: creates the bucket `sample-bucket` and uploads the files from `packages/map-explorer/playground/public/sample` | none |

Then add the bucket in the admin:

1. Open `http://localhost:8000/admin/` and log in as `admin` with the password `local-only-admin-password`.
2. Under Connections, add an S3 connection:
   - Endpoint: `http://minio:9000`
   - Bucket: `sample-bucket`
   - Access key: `local-minio-user`, secret key: `local-minio-password`
   - Untick "Use SSL"
   - Tick "Is public"
3. Open `http://localhost:8000/`. The sample layers show up in the catalogue.

The endpoint is `http://minio:9000`, the address inside the compose network. Visitors never talk to MinIO directly: the app proxies every file read, so the browser only needs to reach port 8000.

Stop the stack with `docker compose -f docker/docker-compose.yml down`. Add `-v` to also delete the database and the MinIO data.

## Local-only defaults

Every default in the compose file is for local use only, and the Fernet key is public in this repository. Never use any of them outside your machine. Set your own values with environment variables or an environment file passed to compose.

## Image environment variables

| Variable | Required | Default | Purpose |
| --- | --- | --- | --- |
| `SECRET_KEY` | Yes | none | Django secret key. |
| `DEBUG` | No | `false` | Keep it off outside development. |
| `ALLOWED_HOSTS` | Yes | empty | Comma-separated host names. |
| `CSRF_TRUSTED_ORIGINS` | Behind a proxy or on another origin | empty | Comma-separated origins, such as `https://maps.example.com`. The admin login fails without the right one. |
| `DATABASE_URL` | No | SQLite file inside the container | Use PostgreSQL, for example `postgres://user:pass@db:5432/name`. The entrypoint waits for it. |
| `MAP_EXPLORER_ENCRYPTION_KEY` | Yes | none | Fernet key that encrypts S3 credentials. Losing it makes stored credentials unreadable. |
| `DJANGO_SUPERUSER_USERNAME`, `DJANGO_SUPERUSER_PASSWORD`, `DJANGO_SUPERUSER_EMAIL` | No | none | If username and password are set, the entrypoint creates that superuser when it does not exist yet. |
| `MAP_EXPLORER_FRONTEND_DIR` | No | `/app/frontend/dist` | Directory with the built frontend. |
| `GUNICORN_WORKERS` | No | `3` | Number of Gunicorn workers. |

Generate a key with:

```sh
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

On start the entrypoint runs `migrate`, creates the superuser if configured, then starts Gunicorn on port 8000. The image runs as a non-root user and has a health check on `/health`.

## Build the image alone

```sh
docker build -f docker/Dockerfile -t ghcr.io/kartoza/map-explorer:local .
```

CI builds the same file and pushes it to `ghcr.io/kartoza/map-explorer` on `main` (tags `main` and `latest`) and on `v*` tags.
