# Map Explorer

Map Explorer is a React map viewer for cloud-native geodata (PMTiles, COG, COPC) stored in S3 buckets. It started inside Kartoza CloudBench. This repository separates it so it can run two ways: as a standalone Docker image with a public map and catalogue, or as an npm package that CloudBench renders behind its own login. See [docs/prd.md](docs/prd.md) for the plan.

## Layout

- `packages/map-explorer`: the `@kartoza/map-explorer` library (Vite library build, ES module output, bundled CSS at `style.css`). Map Explorer itself; data comes from a `DataSource` the host passes in. See [its README](packages/map-explorer/README.md).
- `apps/standalone/frontend`: the standalone web app (issue #7). Not created yet.
- `apps/standalone/backend`: the standalone Django backend. It has the `S3Connection` model, the Django admin where connections are configured and tested, and `/health`. The public catalogue API and S3 proxy come in issue #6. See [its README](apps/standalone/backend/README.md).
- `docs/prd.md`: product requirements.

## Development

Requires Node 22 or newer (`nvm use` reads `.nvmrc`).

```sh
npm install
npm run lint
npm run typecheck
npm test
npm run build
```

Each script runs in every workspace that defines it. The build output for the library is in `packages/map-explorer/dist`.

## CI

`.github/workflows/ci.yml` runs two jobs on pull requests and on pushes to `main`. `check` runs `npm ci`, lint, typecheck, test and build. `backend` runs ruff, black, a migrations check and pytest in `apps/standalone/backend`.

## Releasing the package

1. Set `version` in `packages/map-explorer/package.json` and add its entry to `packages/map-explorer/CHANGELOG.md`.
2. Merge to `main`, then tag that commit `v<version>` and push the tag.
3. `.github/workflows/release.yml` checks the tag matches the version, runs the tests, builds, and attaches `kartoza-map-explorer-<version>.tgz` to a GitHub release. A tag with a hyphen (`v0.2.0-rc.1`) becomes a pre-release.

Hosts install the release tarball by URL. The repository is public, so no token is needed:

```sh
npm install https://github.com/kartoza/map-explorer/releases/download/v0.1.0/kartoza-map-explorer-0.1.0.tgz
```

## License

MIT. See [LICENSE](LICENSE).
