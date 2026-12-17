# Deploy the standalone app

The standalone app is one Docker image, `ghcr.io/kartoza/map-explorer`. It runs the Django API and admin and serves the built frontend from the same port (8000). To try it on your machine with PostgreSQL and a MinIO server, use the compose demo in [docker/README.md](../docker/README.md). This page covers running the image yourself.

## What you need

- A PostgreSQL database. Set `DATABASE_URL` to it. The SQLite fallback in the settings is for local development only: the image runs as a non-root user that cannot write it.
- One or more S3-compatible buckets with map-ready files (`.pmtiles`, Web Mercator COGs named `*_3857.tif` or `*_3857.tiff`, and `.copc.laz`).
- A host name, ideally behind a reverse proxy that terminates HTTPS.

## Environment variables

| Variable | Required | Default | Purpose |
| --- | --- | --- | --- |
| `SECRET_KEY` | Yes | none | Django secret key. The app refuses to start without it unless `DEBUG` is on. |
| `DEBUG` | No | `false` | Accepts `1`, `true`, `yes` or `on`. Leave it off in production. |
| `ALLOWED_HOSTS` | Yes, in production | empty | Comma-separated host names the app answers to, such as `maps.example.com`. |
| `CSRF_TRUSTED_ORIGINS` | Yes, behind an HTTPS proxy | empty | Comma-separated origins, such as `https://maps.example.com`. Without it the admin login fails with a CSRF error. |
| `DATABASE_URL` | Yes, in the image | SQLite file (development only) | Database URL, such as `postgres://user:pass@db:5432/name`. For PostgreSQL URLs the entrypoint waits up to 60 attempts, 2 seconds apart, for the database. |
| `MAP_EXPLORER_ENCRYPTION_KEY` | Yes, to save or read connections | none | Fernet key that encrypts each connection's access key and secret key in the database. |
| `DJANGO_SUPERUSER_USERNAME`, `DJANGO_SUPERUSER_PASSWORD` | No | none | When both are set, the entrypoint creates this superuser if it does not exist. |
| `DJANGO_SUPERUSER_EMAIL` | No | empty | Email for that superuser. |
| `MAP_EXPLORER_FRONTEND_DIR` | No | `/app/frontend/dist` in the image | Directory with the built frontend. |
| `GUNICORN_WORKERS` | No | `3` | Number of Gunicorn workers. |

`MAP_EXPLORER_ENCRYPTION_KEY` is checked when a secret is saved or read, not at startup. If you lose the key, the stored credentials cannot be read and you have to enter them again. Generate one with:

```sh
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Keep the key in your secret store. The key in the compose file is public in this repository and is only for the local demo.

## Run the image

```sh
docker run -d --name map-explorer -p 8000:8000 \
  -e SECRET_KEY=... \
  -e ALLOWED_HOSTS=maps.example.com \
  -e CSRF_TRUSTED_ORIGINS=https://maps.example.com \
  -e DATABASE_URL=postgres://user:pass@db-host:5432/map_explorer \
  -e MAP_EXPLORER_ENCRYPTION_KEY=... \
  -e DJANGO_SUPERUSER_USERNAME=admin \
  -e DJANGO_SUPERUSER_PASSWORD=... \
  ghcr.io/kartoza/map-explorer:latest
```

The entrypoint waits for PostgreSQL, runs `python manage.py migrate --noinput`, runs `ensure_superuser`, then starts Gunicorn on port 8000. You do not run migrations yourself. The `latest` and `main` tags follow the `main` branch, and release tags such as `0.1.0` come from `v*` Git tags.

## Add a bucket

1. Open `/admin/` and log in as the superuser.
2. Under Connections, open S3 connections and choose Add.
3. Fill in the form:
   - Name: a label shown in the catalogue.
   - Endpoint: the S3 URL the app (not the visitor) uses, such as `https://s3.example.com`. Single-label hosts such as `http://minio:9000` are accepted.
   - Region: optional. The app uses `us-east-1` when it is empty.
   - Bucket: the bucket name.
   - Access key and Secret key: stored encrypted. When you edit a connection later, leave the secret key blank to keep the stored one.
   - Use ssl: untick it for a plain `http` endpoint.
   - Path style: ticked by default. Untick it for virtual-hosted addressing.
   - Is public: tick it to show the connection to anonymous visitors.
4. Save.

## Test a connection

In the S3 connections list, tick one or more connections, choose "Test connection" from the action menu and run it. For each one, the app lists one object (`MaxKeys=1`) and reports either "connection works." or the failure with the S3 error code. This checks the endpoint, bucket and credentials. It does not check that the bucket holds map-ready files.

## Public and private connections

The API is anonymous and read-only. Only connections with "Is public" ticked appear in `/api/catalogue`, `/api/layers` and `/api/collections`, and only they can be read through the proxy. A connection that is not public, an unknown connection id and a key that is not allowed all return the same `404 {"error": "Not found"}`, so a response never reveals which connections exist.

If you have no public connection, the page at `/` shows "No data connections are available yet." on the map and "No datasets published yet." on the catalogue tab (`/?tab=catalogue`).

## What the proxy serves

Visitors never talk to the bucket directly for map data. `GET` or `HEAD /api/proxy/<connection id>/<key>` reads the object with the stored credentials and streams it back. It serves only:

- map-ready files: `.pmtiles`, `*_3857.tif` or `*_3857.tiff` COGs, and `.copc.laz`
- saved styles: JSON files under a `styles/` folder
- thumbnails: `thumbnail.png`, or `<name>_thumbnail.png`, also `.jpg`, `.jpeg` and `.webp`

It refuses everything else with 404. It also refuses keys that start with `/`, contain a `..` segment, or sit under `sources/<uuid>/` (a converter's staged upload).

The proxy honours one `Range` header, which PMTiles, COG and COPC readers rely on:

- A valid range returns `206 Partial Content` with `Content-Range`.
- A range that starts past the end of the file returns `416`.
- No range, a malformed range or several ranges return the whole file with `200`.
- If the bucket cannot be reached or returns an error other than not found, the proxy returns `502 {"error": "Storage unavailable"}`.

Thumbnails in the catalogue are loaded through `POST /api/presigned/<connection id>/<key>`, which returns a presigned URL valid for 3600 seconds. That URL points at the connection's endpoint, so the endpoint must be reachable from visitors' browsers for thumbnails to show. If it is an internal address such as `http://minio:9000`, maps and layers still work through the proxy but thumbnails will not load.

## Cache headers

| Response | `Cache-Control` |
| --- | --- |
| `/api/catalogue`, `/api/layers`, `/api/collections` and a collection | `public, max-age=60` |
| Proxied `.pmtiles`, COG and COPC files | `public, max-age=3600` |
| Proxied thumbnails | `public, max-age=3600` |
| Proxied styles | `public, max-age=60` |

Styles get the short lifetime because they are edited in place. After you change a layer in the bucket, a visitor can see the old copy for up to the times above.

## Health check

`GET /health` returns `{"status": "ok"}` after running `SELECT 1` against the database, so it fails when the database is down. The image has a Docker `HEALTHCHECK` that calls it every 15 seconds. Use the same URL for a load balancer or orchestrator probe.

## Static files and the frontend

Static files for the admin are served by WhiteNoise, and the built frontend is served from the site root, with `index.html` at `/`. `/admin`, `/api`, `/health` and `/static` are handled by Django first. You do not need a separate web server for them.
