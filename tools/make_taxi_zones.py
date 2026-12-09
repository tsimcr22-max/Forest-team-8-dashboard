"""Build dashboard/taxi_boroughs.geojson from the TLC taxi zone shapefile.

Run once, on a laptop, when the outlines need rebuilding:

    pip install geopandas            # only for this tool, not for the app
    curl -L -o taxi_zones.zip https://d37ci6vzurychx.cloudfront.net/misc/taxi_zones.zip
    python tools/make_taxi_zones.py taxi_zones.zip

The 263 TLC taxi zones are merged (dissolved) into the five boroughs; Newark
airport (EWR) is dropped. Each feature carries `borough` (as in our `zone`
table) and `label_lon`/`label_lat`, a point inside the borough for its name.
The app reads this small file, so Community Cloud never needs geopandas.

Pass --prototype DIR to also write DIR/boroughs.json in the shape the
nyc-map.html design prototype reads (`properties.name`).
"""

import json
import sys
from pathlib import Path

import geopandas as gpd

OUT = Path(__file__).resolve().parent.parent / "dashboard" / "taxi_boroughs.geojson"
# About 30 metres: smooth enough to look right, small enough to load fast.
SIMPLIFY_FEET = 100
NY_STATE_PLANE = 2263  # the TLC file's own projection, in feet


def build(source: str) -> gpd.GeoDataFrame:
    zones = gpd.read_file(f"zip://{source}!taxi_zones/taxi_zones.shp").to_crs(NY_STATE_PLANE)
    zones = zones[zones["borough"] != "EWR"]
    boros = zones.dissolve(by="borough", as_index=False)[["borough", "geometry"]]
    boros["geometry"] = boros.geometry.simplify(SIMPLIFY_FEET, preserve_topology=True)
    # A point guaranteed inside each borough, for its name label.
    inside = boros.geometry.representative_point()
    centre = boros.geometry.centroid
    label = [c if shape.contains(c) else p for c, p, shape in zip(centre, inside, boros.geometry)]
    labels = gpd.GeoSeries(label, crs=NY_STATE_PLANE).to_crs(4326)
    boros = boros.to_crs(4326)
    boros["label_lon"] = labels.x.round(4)
    boros["label_lat"] = labels.y.round(4)
    return boros.sort_values("borough").reset_index(drop=True)


def _round(coords):
    if isinstance(coords[0], (int, float)):
        return [round(coords[0], 5), round(coords[1], 5)]
    return [_round(c) for c in coords]


def to_geojson(boros: gpd.GeoDataFrame) -> dict:
    geo = json.loads(boros.to_json(drop_id=True))
    for feature in geo["features"]:
        feature["geometry"]["coordinates"] = _round(feature["geometry"]["coordinates"])
    return geo


if __name__ == "__main__":
    args = sys.argv[1:]
    prototype = None
    if "--prototype" in args:
        i = args.index("--prototype")
        prototype = Path(args[i + 1])
        del args[i:i + 2]
    geo = to_geojson(build(args[0] if args else "taxi_zones.zip"))
    OUT.write_text(json.dumps(geo, separators=(",", ":")))
    print(f"{len(geo['features'])} boroughs -> {OUT} ({OUT.stat().st_size / 1e6:.2f} MB)")
    if prototype:
        for feature in geo["features"]:
            feature["properties"]["name"] = feature["properties"]["borough"]
        (prototype / "boroughs.json").write_text(json.dumps(geo, separators=(",", ":")))
        print(f"prototype outlines -> {prototype / 'boroughs.json'}")
