# Map Explorer

Map Explorer is a React map viewer for cloud-native geodata (PMTiles, COG, COPC) stored in S3 buckets. It started inside Kartoza CloudBench. This repository separates it so it can run two ways: as a standalone Docker image with a public map and catalogue, or as an npm package that CloudBench renders behind its own login. See [docs/prd.md](docs/prd.md) for the plan.

## Layout

- `packages/map-explorer`: the `@kartoza/map-explorer` library (Vite library build, ES module output, bundled CSS at `style.css`). Currently a placeholder; components move in with later tickets.
- `apps/standalone/frontend`: the standalone web app (issue #7). Not created yet.
- `apps/standalone/backend`: the standalone catalogue API and S3 proxy (issues #5 and #6). Not created yet.
- `docs/prd.md`: product requirements.

## Development

Requires Node 20 or newer (`nvm use` reads `.nvmrc`).

```sh
npm install
npm run lint
npm run typecheck
npm test
npm run build
```

Each script runs in every workspace that defines it. The build output for the library is in `packages/map-explorer/dist`.

## CI

`.github/workflows/ci.yml` runs `npm ci`, lint, typecheck, test and build on pull requests and on pushes to `main`.

## License

MIT. See [LICENSE](LICENSE).
