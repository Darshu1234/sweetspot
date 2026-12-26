"""Download the MTA's static subway GTFS feed and read the parts we need."""
import csv
import io
import urllib.request
import zipfile
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

URL = "https://rrgtfsfeeds.s3.amazonaws.com/gtfs_subway.zip"
ZIP_PATH = Path(__file__).parent / "data" / "gtfs_subway.zip"


@dataclass
class Feed:
    stations: dict   # station id -> (name, lat, lon)
    parent: dict     # platform id -> station id, e.g. "M13S" -> "M13"
    transfers: dict  # (from station, to station) -> minutes
    rides: dict      # (line, platform, next platform) -> [minutes, one per train]
    departures: dict  # (platform, line) -> number of trains in the time window
    headsigns: dict  # (platform, line) -> most common destination sign
    window: float    # length of the time window in minutes


def download(refresh=False):
    if refresh or not ZIP_PATH.exists():
        print("Downloading the MTA subway feed...")
        ZIP_PATH.parent.mkdir(exist_ok=True)
        temp = ZIP_PATH.with_suffix(".part")
        urllib.request.urlretrieve(URL, temp)
        temp.replace(ZIP_PATH)
    return ZIP_PATH


def to_minutes(text):
    """'09:05:30' -> 545.5. GTFS hours can go past 24."""
    h, m, s = text.split(":")
    return int(h) * 60 + int(m) + int(s) / 60


def load(path, start=8 * 60 + 30, end=9 * 60 + 30):
    """Read weekday service, keeping departures from start up to end
    (in minutes after midnight)."""
    with zipfile.ZipFile(path) as z:
        def rows(name):
            with z.open(name) as f:
                yield from csv.DictReader(io.TextIOWrapper(f, "utf-8-sig"))

        stations, parent = {}, {}
        for r in rows("stops.txt"):
            if r["location_type"] == "1":
                stations[r["stop_id"]] = (
                    r["stop_name"], float(r["stop_lat"]), float(r["stop_lon"]))
            else:
                parent[r["stop_id"]] = r["parent_station"]

        transfers = {
            (r["from_stop_id"], r["to_stop_id"]): int(r["min_transfer_time"] or 0) / 60
            for r in rows("transfers.txt")}

        weekday = {r["service_id"] for r in rows("calendar.txt") if r["wednesday"] == "1"}
        trips = {r["trip_id"]: (r["route_id"], r["trip_headsign"])
                 for r in rows("trips.txt") if r["service_id"] in weekday}

        stops_by_trip = defaultdict(list)
        for r in rows("stop_times.txt"):
            if r["trip_id"] in trips:
                stops_by_trip[r["trip_id"]].append((
                    int(r["stop_sequence"]), r["stop_id"],
                    to_minutes(r["arrival_time"]), to_minutes(r["departure_time"])))

    rides, departures, signs = defaultdict(list), Counter(), defaultdict(Counter)
    for trip, stops in stops_by_trip.items():
        line, sign = trips[trip]
        stops.sort()
        # Pairing each stop with the next one skips the last stop,
        # where nobody can board.
        for (_, a, _, leave), (_, b, arrive, leave_b) in zip(stops, stops[1:]):
            if start <= leave < end:
                # Measured departure to departure, so time stopped at b counts.
                rides[line, a, b].append(max(arrive, leave_b) - leave)
                departures[a, line] += 1
                signs[a, line][sign] += 1

    headsigns = {k: c.most_common(1)[0][0] for k, c in signs.items()}
    return Feed(stations, parent, transfers, dict(rides), dict(departures),
                headsigns, end - start)
