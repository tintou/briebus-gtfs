#!/usr/bin/env python3
"""Regenerate osm/ (read by build_gtfs.py) from OpenStreetMap data with Prism.

Requires `osmium` (osmium-tool) and Prism, which also provides `pyosmium-up-to-date`
(`pip install git+https://github.com/Jungle-Bus/prism`).
Usage: fetch_osm.py [extract.osm.pbf]   (downloads the Seine-et-Marne extract and brings it
up to date with the replication diffs if omitted)
"""
import os, subprocess, sys, tempfile, urllib.request, zipfile

EXTRACT_URL = "https://download.openstreetmap.fr/extracts/europe/france/ile_de_france/seine_et_marne.osm.pbf"
FROM_ARCHIVE = {
    "as_csv.zip": ["stop_points.csv", "route_stops.csv", "lines.csv", "line_routes.csv"],
    "output_gtfs.zip": ["routes.txt", "shapes.txt"],
}

with tempfile.TemporaryDirectory() as tmp:
    pbf = sys.argv[1] if len(sys.argv) > 1 else os.path.join(tmp, "extract.osm.pbf")
    if len(sys.argv) <= 1:
        req = urllib.request.Request(EXTRACT_URL, headers={"User-Agent": "briebus-gtfs/1.0"})
        with urllib.request.urlopen(req) as r, open(pbf, "wb") as f:
            while chunk := r.read(1 << 20):
                f.write(chunk)
        # the daily extract can be a few days old: apply the minutely diffs (server read from the file header)
        subprocess.run(["pyosmium-up-to-date", pbf], check=True)

    briebus = os.path.join(tmp, "briebus.osm.pbf")
    subprocess.run(["osmium", "getid", "--add-referenced", "--overwrite",
                    "-i", "osm_relations.txt", pbf, "-o", briebus], check=True)
    subprocess.run([sys.executable, "-m", "prism.cli", briebus, "-csv", "-gtfs", "--outdir", tmp], check=True)

    os.makedirs("osm", exist_ok=True)
    for archive, names in FROM_ARCHIVE.items():
        with zipfile.ZipFile(os.path.join(tmp, archive)) as z:
            for n in names:
                z.extract(n, "osm")
print("osm/ updated")
