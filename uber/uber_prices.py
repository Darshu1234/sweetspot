"""Build tables of typical Uber prices and ride times from past NYC trips.

  .venv/Scripts/python -m uber.uber_prices

Source: NYC TLC high-volume for-hire trip records, one month, Uber only.
These are ESTIMATES from what past riders paid, not live quotes. The city
gives only pickup and drop-off zones (neighborhoods), not addresses.

data/uber_prices.csv, one row per (from zone, to zone, period)
  trips                   number of past trips behind the row (at least MIN_TRIPS)
  price_low, _mid, _high  25th, 50th and 75th percentile price in dollars,
                          including tolls, taxes and fees but not tips
  minutes_low, _mid, _high  same for ride time
  wait_mid                median minutes from request to pickup
  miles_mid               median distance driven

data/station_zones.csv: the zone each subway station is in
"""
import csv
import json
import urllib.request
from pathlib import Path

import duckdb

import gtfs

MONTH = "2026-10"
MIN_TRIPS = 10
DATA = Path(__file__).parent.parent / "data"
TRIPS_URL = f"https://d37ci6vzurychx.cloudfront.net/trip-data/fhvhv_tripdata_{MONTH}.parquet"
ZONES_URL = "https://data.cityofnewyork.us/resource/8meu-9t5y.geojson?$limit=1000"

# What the rider paid, without the tip.
PRICE = """base_passenger_fare + tolls + bcf + sales_tax + coalesce(congestion_surcharge, 0)
  + coalesce(airport_fee, 0) + coalesce(cbd_congestion_fee, 0)"""

# Uber only, no pooled rides, no broken records.
KEEP = """hvfhs_license_num = 'HV0003' AND shared_request_flag = 'N'
  AND base_passenger_fare > 0 AND trip_time > 0 AND trip_miles > 0"""

QUERY = """
COPY (
  WITH trips AS (
    SELECT PULocationID AS from_zone, DOLocationID AS to_zone,
           trip_miles AS miles, trip_time / 60.0 AS minutes,
           date_diff('second', request_datetime, pickup_datetime) / 60.0 AS wait,
           {price} AS price,
           CASE WHEN isodow(pickup_datetime) > 5 THEN 'weekend'
                WHEN hour(pickup_datetime) BETWEEN 7 AND 9 THEN 'weekday 7-10'
                WHEN hour(pickup_datetime) BETWEEN 10 AND 15 THEN 'weekday 10-16'
                WHEN hour(pickup_datetime) BETWEEN 16 AND 19 THEN 'weekday 16-20'
                ELSE 'weekday 20-7' END AS period
    FROM read_parquet('{trips}')
    WHERE {keep}
  )
  SELECT from_zone, to_zone, period, count(*) AS trips,
         round(quantile_cont(price, 0.25), 2) AS price_low,
         round(quantile_cont(price, 0.50), 2) AS price_mid,
         round(quantile_cont(price, 0.75), 2) AS price_high,
         round(quantile_cont(minutes, 0.25), 1) AS minutes_low,
         round(quantile_cont(minutes, 0.50), 1) AS minutes_mid,
         round(quantile_cont(minutes, 0.75), 1) AS minutes_high,
         round(median(wait), 1) AS wait_mid,
         round(median(miles), 2) AS miles_mid
  FROM trips GROUP BY ALL HAVING count(*) >= {min_trips}
  ORDER BY ALL
) TO '{out}' (HEADER)
"""


def fetch(url, path):
    if not path.exists():
        print(f"Downloading {path.name}...")
        temp = path.with_suffix(".part")
        urllib.request.urlretrieve(url, temp)
        temp.replace(path)
    return path


def inside(lon, lat, ring):
    """Ray casting: a point is inside if a line going east crosses the
    boundary an odd number of times."""
    odd = False
    for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
        if (y1 > lat) != (y2 > lat) and lon < (x2 - x1) * (lat - y1) / (y2 - y1) + x1:
            odd = not odd
    return odd


def find_zone(lon, lat, zones):
    for zone in zones:
        for polygon in zone["geometry"]["coordinates"]:
            # The first ring is the outline; any others are holes.
            if inside(lon, lat, polygon[0]) and not any(inside(lon, lat, h) for h in polygon[1:]):
                return zone["properties"]
    return None


def write_station_zones():
    zones = json.loads(fetch(ZONES_URL, DATA / "taxi_zones.geojson")
                       .read_text(encoding="utf-8"))["features"]
    missing = []
    with open(DATA / "station_zones.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["station_id", "station", "zone_id", "zone", "borough"])
        for station, (name, lat, lon) in gtfs.load(gtfs.download()).stations.items():
            zone = find_zone(lon, lat, zones)
            if zone:
                writer.writerow([station, name, zone["locationid"], zone["zone"], zone["borough"]])
            else:
                missing.append(name)
    print(f"Wrote station_zones.csv; stations with no zone: {missing or 'none'}")


def main():
    DATA.mkdir(exist_ok=True)
    write_station_zones()
    trips = fetch(TRIPS_URL, DATA / f"uber_lyft_{MONTH}.parquet")
    out = DATA / "uber_prices.csv"
    duckdb.sql(QUERY.format(trips=trips.as_posix(), out=out.as_posix(), min_trips=MIN_TRIPS,
                            price=PRICE, keep=KEEP))
    print(f"Wrote {out.name}")


if __name__ == "__main__":
    main()
