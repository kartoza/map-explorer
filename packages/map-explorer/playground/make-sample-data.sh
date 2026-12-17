#!/usr/bin/env bash
# Builds the synthetic sample layers the playground shows: made-up parcels,
# a road and survey points (PMTiles), and an elevation-like raster (COG in
# EPSG:3857). Needs GDAL 3.8 or newer for the PMTiles driver.
set -euo pipefail
cd "$(dirname "$0")/public/sample"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

python3 - "$tmp" <<'PY'
import json, sys
out = sys.argv[1]
x0, y0, step = 18.40, -33.95, 0.01
parcels = []
for i in range(6):
    for j in range(4):
        x, y = x0 + i * step, y0 + j * step
        ring = [[x, y], [x + step * 0.9, y], [x + step * 0.9, y + step * 0.9], [x, y + step * 0.9], [x, y]]
        parcels.append({"type": "Feature", "properties": {"parcel": f"P-{i}{j}", "zone": ["residential", "farm", "reserve"][(i + j) % 3]},
                        "geometry": {"type": "Polygon", "coordinates": [ring]}})
road = {"type": "Feature", "properties": {"name": "Sample road"},
        "geometry": {"type": "LineString", "coordinates": [[x0 - 0.005, y0 + 0.0195], [x0 + 0.03, y0 + 0.0215], [x0 + 0.065, y0 + 0.0175]]}}
points = [{"type": "Feature", "properties": {"point": f"S{k}"},
           "geometry": {"type": "Point", "coordinates": [x0 + 0.005 + k * 0.012, y0 + 0.033 + (k % 2) * 0.004]}} for k in range(5)]
for name, feats in [("parcels", parcels), ("roads", [road]), ("survey_points", points)]:
    json.dump({"type": "FeatureCollection", "features": feats}, open(f"{out}/{name}.geojson", "w"))
PY

for layer in parcels roads survey_points; do
  mkdir -p "$layer"
  rm -f "$layer/$layer.pmtiles"
  ogr2ogr -f PMTiles "$layer/$layer.pmtiles" "$tmp/$layer.geojson" -nln "$layer" -dsco MAXZOOM=16
done

mkdir -p elevation
gdal_create -of GTiff -outsize 256 256 -bands 1 -ot Float32 -a_srs EPSG:4326 -a_ullr 18.39 -33.90 18.47 -33.96 "$tmp/elev.tif"
python3 - "$tmp/elev.tif" <<'PY'
import sys
from osgeo import gdal
gdal.UseExceptions()
import math
ds = gdal.Open(sys.argv[1], gdal.GA_Update)
band = ds.GetRasterBand(1)
rows = []
for r in range(256):
    rows.append([200 + 150 * math.sin(c / 30.0) * math.cos(r / 40.0) + r * 0.8 for c in range(256)])
import struct
band.WriteRaster(0, 0, 256, 256, b"".join(struct.pack("256f", *row) for row in rows))
band.SetNoDataValue(-9999)
ds = None
PY
gdalwarp -q -overwrite -t_srs EPSG:3857 "$tmp/elev.tif" "$tmp/elev_3857.tif"
gdal_translate -q -of COG "$tmp/elev_3857.tif" elevation/elevation_3857.tif
ls -la */
