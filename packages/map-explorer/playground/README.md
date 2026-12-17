# Playground

Runs `MapExplorer` straight from `src/` with an in-memory DataSource, for development and for checking changes by eye.

```sh
npm run dev --workspace @kartoza/map-explorer   # http://localhost:5180
```

The layers in `public/sample` are synthetic (made-up parcels, a road, survey points and an elevation surface), each with a saved style in `styles/default.json`. Rebuild them with `./make-sample-data.sh` (needs GDAL 3.8+).
