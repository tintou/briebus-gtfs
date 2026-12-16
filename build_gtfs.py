import json
# -*- coding: utf-8 -*-
import csv, zipfile, os, datetime

OUT = "gtfs"
os.makedirs(OUT, exist_ok=True)

# ---------------------------------------------------------------
# OpenStreetMap data, extracted with Prism
# (https://github.com/Jungle-Bus/prism, `prism <extract.osm> -csv -gtfs`) into osm/:
#   lines.csv / line_routes.csv / routes.txt : lines (route_master), name, colour
#   route_stops.csv / stop_points.csv        : ordered platforms of each route, names, coordinates
#   shapes.txt                               : route tracks
# Only the timetable (times, service days) below comes from the PDF.
# ids are Prism ids: "r" + relation id, "n" + node id.
# ---------------------------------------------------------------
def read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))

OSM_LINES = {r["line_id"]: r for r in read_csv("osm/lines.csv")}
OSM_ROUTE_OF_LINE = {r["line_id"]: r["route_id"] for r in read_csv("osm/line_routes.csv")}
OSM_GTFS_ROUTES = {r["route_id"]: r for r in read_csv("osm/routes.txt")}
OSM_STOP_POINTS = {r["stop_point_id"]: r for r in read_csv("osm/stop_points.csv")}
OSM_ROUTE_STOPS = {}
for r in sorted(read_csv("osm/route_stops.csv"), key=lambda r: int(r["stop_point_index"])):
    OSM_ROUTE_STOPS.setdefault(r["route_id"], []).append(r["stop_point_id"])

def stid(key):
    return "BRIEBUS:STATION_" + key.upper()

# ---------------------------------------------------------------
# Stop areas (GTFS parent stations) grouping several physical poles
# that serve the same logical stop location (here the three "Poste"
# poles, one per direction of travel). Values are OSM platform nodes.
# ---------------------------------------------------------------
STATIONS = {
    "poste": ("Poste", ["n14116755325", "n14116777016", "n14116777017"]),
}


# ---------------------------------------------------------------
# Route definitions
# Each route: id, short_name, long_name, color, service_id,
# stop sequence with per-trip times (None = stop not served on that trip)
# Times as "HH:MM" strings, 24h.
# ---------------------------------------------------------------
def T(*vals):
    return list(vals)

# Timetables from the PDF: one CSV per line in timetable/<ref>.csv
# (rows = stops in OSM route order, columns = trips, empty = stop not served).
# The stop_id/stop_name columns are informative; the order must match the OSM route.
LINE_SERVICE = {"A": "WED", "B": "WED", "C": "WED", "1": "TFS", "2": "TFS", "3": "TFS", "4": "TFS"}

routes = []
for line_id, line in OSM_LINES.items():
    code = line["code"]
    rows = read_csv(f"timetable/{code}.csv")
    assert [x["stop_id"] for x in rows] == OSM_ROUTE_STOPS[OSM_ROUTE_OF_LINE[line_id]], f"{code}: stops differ from OSM"
    trip_cols = [c for c in rows[0] if c.startswith("trip")]
    routes.append(dict(
        line=line_id, service_id=LINE_SERVICE[code],
        times=[[x[c] or None for c in trip_cols] for x in rows],
    ))

# ---------------------------------------------------------------
# Write agency.txt
# ---------------------------------------------------------------
with open(f"{OUT}/agency.txt","w",newline="",encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["agency_id","agency_name","agency_url","agency_timezone","agency_lang","agency_phone","agency_email"])
    w.writerow(["briebus","Briebus (Keolis Portes et Val de Brie)","https://www.briecomterobert.fr","Europe/Paris","fr","01 83 25 00 56","contact-briebusoreedelabrie@keolis.com"])

# ---------------------------------------------------------------
# Write stops.txt
# ---------------------------------------------------------------
with open(f"{OUT}/stops.txt","w",newline="",encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["stop_id","stop_name","stop_lat","stop_lon","location_type","parent_station","wheelchair_boarding"])

    for r in routes:
        nodes = OSM_ROUTE_STOPS[OSM_ROUTE_OF_LINE[r["line"]]]
        assert len(nodes) == len(r["times"]), f"{r['line']}: OSM has {len(nodes)} stops, timetable {len(r['times'])}"

    # Write parent stations first (centroid of their members)
    parent_of = {}
    for station_key, (station_name, members) in STATIONS.items():
        pts = [OSM_STOP_POINTS[n] for n in members]
        clat = sum(float(p["latitude"]) for p in pts) / len(pts)
        clon = sum(float(p["longitude"]) for p in pts) / len(pts)
        w.writerow([stid(station_key), station_name, round(clat,5), round(clon,5), 1, "", 1])
        parent_of.update({n: station_key for n in members})

    # Write the platforms served by at least one route (OSM name and position)
    used_nodes = sorted({n for r in routes for n in OSM_ROUTE_STOPS[OSM_ROUTE_OF_LINE[r["line"]]]})
    for node in used_nodes:
        p = OSM_STOP_POINTS[node]
        parent = stid(parent_of[node]) if node in parent_of else ""
        w.writerow([node, p["name"], p["latitude"], p["longitude"], 0, parent, 1])

# ---------------------------------------------------------------
# Calendar: WED (Wednesdays) and TFS (Tue/Fri/Sun)
# Valid all year (2025-2027), except 1 Jan, 1 May, 15 Aug, 25 Dec
# ---------------------------------------------------------------
START_YEAR = 2025
END_YEAR = 2027
start_date = f"{START_YEAR}0101"
end_date = f"{END_YEAR}1231"

with open(f"{OUT}/calendar.txt","w",newline="",encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["service_id","monday","tuesday","wednesday","thursday","friday","saturday","sunday","start_date","end_date"])
    w.writerow(["WED",0,0,1,0,0,0,0,start_date,end_date])
    w.writerow(["TFS",0,1,0,0,1,0,1,start_date,end_date])

holidays = []
for y in range(START_YEAR, END_YEAR+1):
    holidays += [datetime.date(y,1,1), datetime.date(y,5,1), datetime.date(y,8,15), datetime.date(y,12,25)]

with open(f"{OUT}/calendar_dates.txt","w",newline="",encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["service_id","date","exception_type"])
    for d in holidays:
        wd = d.weekday()  # Mon=0..Sun=6
        datestr = d.strftime("%Y%m%d")
        if wd == 2:  # Wednesday
            w.writerow(["WED", datestr, 2])
        if wd in (1,4,6):  # Tue, Fri, Sun
            w.writerow(["TFS", datestr, 2])

# ---------------------------------------------------------------
# Routes, trips, stop_times
# ---------------------------------------------------------------
def line_long_name(line):
    # "Bus A : Place des Fêtes ↔ Le Safran" -> "Place des Fêtes ↔ Le Safran"
    return OSM_LINES[line]["name"].split(" : ", 1)[-1]

with open(f"{OUT}/routes.txt","w",newline="",encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["route_id","agency_id","route_short_name","route_long_name","route_type","route_color","route_text_color"])
    for r in routes:
        g = OSM_GTFS_ROUTES[r["line"]]
        w.writerow([r["line"],"briebus",OSM_LINES[r["line"]]["code"],line_long_name(r["line"]),3,g["route_color"].upper(),g["route_text_color"].upper()])

shapes = read_csv("osm/shapes.txt")
shape_ids = {r["shape_id"] for r in shapes}
with open(f"{OUT}/shapes.txt","w",newline="",encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["shape_id","shape_pt_lat","shape_pt_lon","shape_pt_sequence"])
    for r in shapes:
        w.writerow([r["shape_id"], r["shape_pt_lat"], r["shape_pt_lon"], r["shape_pt_sequence"]])

trips_rows = []
stop_times_rows = []

for r in routes:
    osm_route = OSM_ROUTE_OF_LINE[r["line"]]
    n_trips = len(r["times"][0])
    for ti in range(n_trips):
        trip_id = f"{osm_route}#{ti}"
        headsign = line_long_name(r["line"]).split(" ↔ ")[-1]
        trips_rows.append([r["line"], r["service_id"], trip_id, headsign, 0, osm_route if osm_route in shape_ids else ""])
        seq = 0
        for idx, times in enumerate(r["times"]):
            t = times[ti]
            if t is None:
                continue
            seq += 1
            hhmmss = t + ":00"
            stop_times_rows.append([trip_id, hhmmss, hhmmss, OSM_ROUTE_STOPS[osm_route][idx], seq])

with open(f"{OUT}/trips.txt","w",newline="",encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["route_id","service_id","trip_id","trip_headsign","direction_id","shape_id"])
    w.writerows(trips_rows)

with open(f"{OUT}/stop_times.txt","w",newline="",encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["trip_id","arrival_time","departure_time","stop_id","stop_sequence"])
    w.writerows(stop_times_rows)

# ---------------------------------------------------------------
# feed_info.txt
# ---------------------------------------------------------------
# Même structure de config que Prism (clé "feed_info"), complétée des dates du calendrier
with open("prism_config.json", encoding="utf-8") as f:
    FEED_INFO = json.load(f)["feed_info"]
FEED_INFO["feed_version"] = os.environ.get("FEED_VERSION", FEED_INFO["feed_version"])
FEED_INFO.update(feed_start_date=start_date, feed_end_date=end_date)
with open(f"{OUT}/feed_info.txt","w",newline="",encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(FEED_INFO))
    w.writeheader()
    w.writerow(FEED_INFO)

print("GTFS files written to", OUT)
print("Trips:", len(trips_rows), "StopTimes:", len(stop_times_rows), "Stops:", len(used_nodes))
