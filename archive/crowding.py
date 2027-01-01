"""Build data/crowding_marcy.csv: how busy J/M/Z trains are leaving Marcy Av
toward Brooklyn and Queens, by hour of an average weekday.

  python crowding.py

Riders: MTA Subway Origin-Destination Ridership Estimate, https://data.ny.gov/d/28vm-gjqr
Trains: the MTA's static weekday timetable.

This is a PROXY for crowding, not a measurement. It counts trips from Manhattan
to stations past Marcy Av that only the J, M and Z serve. It misses people
changing trains further out or going to stations with other lines, and `hour`
is when a rider entered the subway, not when they reached Marcy Av.

Columns: hour, riders, trains (J, M and Z), riders_per_train,
         trains_without_m, riders_per_train_without_m (same riders, M down)
"""
import csv
import io
import json
import urllib.parse
import urllib.request
import zipfile
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import gtfs
from subway_half.graph import distance_m

API = "https://data.ny.gov/resource/28vm-gjqr.json"
DAYS = [f"2026-10-0{d}" for d in range(5, 10)]  # the dataset's stand-in for October's weekdays
DATA = Path(__file__).parent / "data"
PLATFORM = "M16N"  # Marcy Av, away from Manhattan
# Stations past Marcy Av with only J, M or Z trains
PAST_MARCY = {"M14", "M13", "M12", "M11", "M10", "M09", "M06", "M05", "M04", "M01",
              "J31", "J30", "J29", "J28", "J24", "J23", "J22", "J21", "J20", "J19",
              "J17", "J16", "J15", "J14", "J13", "J12"}


def fetch_day(day):
    soql = ("select hour_of_day, origin_latitude, origin_longitude, destination_latitude, "
            "destination_longitude, estimated_average_ridership "
            f"where timestamp between '{day}T00:00:00' and '{day}T23:59:59' and "
            "(destination_station_complex_name like '%(J%' or "
            "destination_station_complex_name like '%(M%') limit 500000")
    url = API + "?" + urllib.parse.urlencode({"$query": soql})
    with urllib.request.urlopen(url, timeout=150) as response:
        return json.load(response)


def count_riders(stations, borough):
    """Average weekday riders by hour, from Manhattan to past Marcy Av."""
    nearest = {}

    def station_at(lat, lon):
        if (lat, lon) not in nearest:
            here = ("", float(lat), float(lon))
            nearest[lat, lon] = min(stations, key=lambda s: distance_m(here, stations[s]))
        return nearest[lat, lon]

    riders = defaultdict(float)
    with ThreadPoolExecutor(5) as pool:
        for rows in pool.map(fetch_day, DAYS):
            for r in rows:
                start = station_at(r["origin_latitude"], r["origin_longitude"])
                end = station_at(r["destination_latitude"], r["destination_longitude"])
                if borough[start] == "Manhattan" and end in PAST_MARCY:
                    riders[int(r["hour_of_day"])] += float(r["estimated_average_ridership"]) / len(DAYS)
    found = {s for s in nearest.values()} & PAST_MARCY
    print("Stations with no riders in the data:", sorted(PAST_MARCY - found) or "none")
    return riders


def count_trains():
    """Weekday trains leaving Marcy Av by (hour, line)."""
    with zipfile.ZipFile(gtfs.download()) as z:
        def rows(name):
            with z.open(name) as f:
                yield from csv.DictReader(io.TextIOWrapper(f, "utf-8-sig"))
        line = {r["trip_id"]: r["route_id"] for r in rows("trips.txt") if r["service_id"] == "Weekday"}
        return Counter((int(r["departure_time"][:2]) % 24, line[r["trip_id"]])
                       for r in rows("stop_times.txt")
                       if r["stop_id"] == PLATFORM and r["trip_id"] in line)


def main():
    with open(DATA / "station_zones.csv", encoding="utf-8") as f:
        borough = {r["station_id"]: r["borough"] for r in csv.DictReader(f)}
    stations = gtfs.load(gtfs.download()).stations
    riders, trains = count_riders(stations, borough), count_trains()

    with open(DATA / "crowding_marcy.csv", "w", newline="", encoding="utf-8") as f:
        out = csv.writer(f)
        out.writerow(["hour", "riders", "trains", "riders_per_train",
                      "trains_without_m", "riders_per_train_without_m"])
        for hour in range(24):
            every = sum(trains[hour, x] for x in "JMZ")
            without = every - trains[hour, "M"]
            out.writerow([hour, round(riders[hour]), every, round(riders[hour] / every) if every else "",
                          without, round(riders[hour] / without) if without else ""])
    print("Wrote crowding_marcy.csv")


if __name__ == "__main__":
    main()
