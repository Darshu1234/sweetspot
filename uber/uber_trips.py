"""Build one clean table of past Uber trips, for fitting a price model.

  .venv/Scripts/python -m uber.uber_trips

data/uber_trips.parquet, one row per trip:
  pickup              date and time, New York
  hour, weekday       0-23, and 1 = Monday to 7 = Sunday
  from_zone, to_zone, from_borough, to_borough
  straight_miles      Pythagoras between the centers of the two zones. The city
                      hides addresses, so it is 0 when both ends share a zone.
  driven_miles        what the car really drove (not known before a trip)
  minutes             ride time (not known before a trip)
  bridge              1 if one end is in Manhattan and the other in Brooklyn.
                      Worked out from the boroughs, not the actual route.
  rain_inches, rain   rain that hour in Central Park; rain is 1 from 0.01 inch
  price               dollars with tolls, taxes and fees, no tip

Trips that start or end outside the five boroughs and Newark Airport are left out.

data/weather.csv: hourly rain from Iowa State's archive of airport-type stations
"""
import json
import math

import duckdb

from uber.uber_prices import DATA, KEEP, MONTH, PRICE, TRIPS_URL, ZONES_URL, fetch

WEATHER_URL = (
    "https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?station=NYC&data=p01i"
    "&year1=2026&month1=10&day1=1&year2=2026&month2=11&day2=1"
    "&tz=America/New_York&format=onlycomma&missing=empty&trace=0.0001&report_type=3&report_type=4")
MILES_PER_DEGREE = 69.0
NYC_LAT = 40.7

QUERY = """
COPY (
  WITH weather AS (
    -- The report at 5:51 covers the hour before it, so it counts as hour 5.
    SELECT date_trunc('hour', valid + INTERVAL 8 MINUTE) AS hour, max(p01i) AS inches
    FROM read_csv('{weather}', types = {{'valid': 'TIMESTAMP', 'p01i': 'DOUBLE'}})
    GROUP BY 1 HAVING max(p01i) IS NOT NULL
  )
  SELECT pickup_datetime AS pickup, hour(pickup_datetime) AS hour,
         isodow(pickup_datetime) AS weekday,
         a.id AS from_zone, b.id AS to_zone, a.borough AS from_borough, b.borough AS to_borough,
         round(sqrt((a.x - b.x) ** 2 + (a.y - b.y) ** 2), 3) AS straight_miles,
         trip_miles AS driven_miles, round(trip_time / 60.0, 2) AS minutes,
         CAST((a.borough = 'Manhattan' AND b.borough = 'Brooklyn')
           OR (a.borough = 'Brooklyn' AND b.borough = 'Manhattan') AS INTEGER) AS bridge,
         w.inches AS rain_inches, CAST(w.inches >= 0.01 AS INTEGER) AS rain,
         round({price}, 2) AS price
  FROM read_parquet('{trips}')
  JOIN zones a ON a.id = PULocationID
  JOIN zones b ON b.id = DOLocationID
  LEFT JOIN weather w ON w.hour = date_trunc('hour', pickup_datetime)
  WHERE {keep}
) TO '{out}' (FORMAT parquet)
"""


def center(polygons):
    """Area-weighted center (lon, lat) of a zone, ignoring holes."""
    area = lon = lat = 0
    for polygon in polygons:
        ring = polygon[0]
        x0, y0 = ring[0]
        for (x1, y1), (x2, y2) in zip(ring, ring[1:]):
            # Twice the signed area of the triangle made with the first corner.
            piece = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
            area += piece
            lon += piece * (x0 + x1 + x2) / 3
            lat += piece * (y0 + y1 + y2) / 3
    return lon / area, lat / area


def to_miles(lon, lat):
    """Flat map in miles. A degree of longitude is shorter this far north."""
    return lon * MILES_PER_DEGREE * math.cos(math.radians(NYC_LAT)), lat * MILES_PER_DEGREE


def main():
    DATA.mkdir(exist_ok=True)
    zones = json.loads(fetch(ZONES_URL, DATA / "taxi_zones.geojson")
                       .read_text(encoding="utf-8"))["features"]
    trips = fetch(TRIPS_URL, DATA / f"uber_lyft_{MONTH}.parquet")
    weather = fetch(WEATHER_URL, DATA / "weather.csv")
    out = DATA / "uber_trips.parquet"

    duckdb.sql("CREATE TABLE zones (id INTEGER, borough VARCHAR, x DOUBLE, y DOUBLE)")
    # A few zones are split over several rows, so gather their polygons first.
    shapes = {}
    for zone in zones:
        info = zone["properties"]
        key = (int(info["locationid"]), info["borough"])
        shapes.setdefault(key, []).extend(zone["geometry"]["coordinates"])
    duckdb.executemany("INSERT INTO zones VALUES (?, ?, ?, ?)",
                       [(*key, *to_miles(*center(shape))) for key, shape in shapes.items()])
    duckdb.sql(QUERY.format(trips=trips.as_posix(), weather=weather.as_posix(),
                            out=out.as_posix(), price=PRICE, keep=KEEP))
    rows = duckdb.sql(f"SELECT count(*) FROM '{out.as_posix()}'").fetchall()[0][0]
    print(f"Wrote {out.name}: {rows:,} trips")


if __name__ == "__main__":
    main()
