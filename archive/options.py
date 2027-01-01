"""List ways home: subway all the way, Uber all the way, or subway then Uber.

  python options.py                              W 4 St to Lorimer St, M down
  python options.py --from A41 --to L10 --down L G
  python options.py --down M L --walk-home 6.5   M down, avoid the L, 6.5 min walk
  python options.py --down "M: Myrtle Av to Metropolitan Av"   close part of a line

Run uber_prices.py first. Uber numbers are ESTIMATES: medians of past weekday
4-8 PM trips between neighborhoods. --walk-home is added only to the subway-only
option, since an Uber drops you at the door.

Columns
  changes    switches from one train to another
  walk       minutes on the street, including the walk home
  max wait   longest single wait, for a train or an Uber
  junctions  train changes made at one of BIG_JUNCTIONS
"""
import argparse
import csv
from dataclasses import astuple, dataclass
from pathlib import Path

import gtfs
from subway_half.closures import parse_down
from subway_half.graph import build_graph
from subway_half.main import find_route, find_station

DATA = Path(__file__).parent / "data"
PERIOD = "weekday 16-20"
TRAIN_WINDOW = (17 * 60, 18 * 60)  # 5-6 PM trains
SUBWAY_FARE = 3.00
BIG_JUNCTIONS = {"Broadway Junction", "Delancey St-Essex St", "W 4 St-Wash Sq", "Jay St-MetroTech"}
RUSH_HOURS = [(8 * 60, 9 * 60), (16 * 60, 19 * 60)]


@dataclass
class Option:
    label: str
    dollars: float
    minutes: float
    changes: int = 0
    walk: float = 0
    max_wait: float = 0
    junctions: int = 0


def read_csv(name):
    with open(DATA / name, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def subway_option(feed, label, path):
    """Measure a subway route: its time, and how much hassle it is."""
    waits = [(node, edge) for node, edge in path if edge.kind == "wait"]
    changes = waits[1:]  # the first wait is just starting the trip
    return Option(
        label, SUBWAY_FARE,
        minutes=sum(e.minutes for _, e in path),
        changes=len(changes),
        walk=sum(e.minutes for _, e in path if e.kind == "walk"),
        max_wait=max((e.minutes for _, e in waits), default=0),
        junctions=sum(feed.stations[node[1]][0] in BIG_JUNCTIONS for node, _ in changes))


def add_uber(option, row):
    """Finish a trip with an Uber, using a row of uber_prices.csv."""
    wait = float(row["wait_mid"])
    option.dollars += float(row["price_mid"])
    option.minutes += wait + float(row["minutes_mid"])
    option.max_wait = max(option.max_wait, wait)
    return option


def all_options(feed, graph, start, end, walk_home=0):
    """Every option, with one for each station where you could call the Uber."""
    zone = {r["station_id"]: r["zone_id"] for r in read_csv("station_zones.csv")}
    end_zones = {zone[s] for s in end}
    uber = {r["from_zone"]: r for r in read_csv("uber_prices.csv")
            if r["to_zone"] in end_zones and r["period"] == PERIOD}

    options = []
    route = find_route(graph, start, end)
    if route:
        subway = subway_option(feed, "Subway all the way", route[1])
        subway.minutes += walk_home
        subway.walk += walk_home
        options.append(subway)
    direct = uber.get(zone[min(start)])
    if direct:
        options.append(add_uber(Option("Uber all the way", 0, 0), direct))
    for station, (name, _, _) in feed.stations.items():
        row = uber.get(zone[station])
        if row and station not in start | end:
            route = find_route(graph, start, {station})
            if route:
                label = f"{name} ({station}), then Uber"
                options.append(add_uber(subway_option(feed, label, route[1]), row))
    return options


def worth_showing(options):
    """Drop an option only if another is at least as good on every column."""
    kept = []
    # Sorted so that anything that beats an option comes before it.
    for option in sorted(options, key=lambda o: astuple(o)[1:]):
        numbers = astuple(option)[1:]
        if not any(all(a <= b for a, b in zip(astuple(k)[1:], numbers)) for k in kept):
            kept.append(option)
    return kept


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--from", dest="start", default="A32", metavar="STATION")
    p.add_argument("--to", dest="end", default="M13", metavar="STATION")
    p.add_argument("--down", nargs="*", default=["M"], metavar="LINE")
    p.add_argument("--walk-home", type=float, default=0, metavar="MINUTES",
                   help="walk from the last station to your door")
    args = p.parse_args()

    feed = gtfs.load(gtfs.download(), *TRAIN_WINDOW)
    graph = build_graph(feed, *parse_down(feed, args.down))
    start, end = find_station(feed, args.start), find_station(feed, args.end)
    options = all_options(feed, graph, start, end, args.walk_home)
    rush = any(a <= TRAIN_WINDOW[0] < b for a, b in RUSH_HOURS)

    print(f"{feed.stations[min(start)][0]} -> {feed.stations[min(end)][0]}  |  weekday 5 PM"
          f"{' (rush hour)' if rush else ''}  |  down: {', '.join(args.down) or 'nothing'}"
          "  |  estimates")
    print(f"  {'':<48}{'cost':>7}{'time':>6}{'changes':>9}{'walk':>6}{'max wait':>10}{'junctions':>11}")
    for o in worth_showing(options):
        print(f"  {o.label:<48}{'$' + format(o.dollars, '.0f'):>7}{o.minutes:>6.0f}{o.changes:>9}"
              f"{o.walk:>6.1f}{o.max_wait:>10.1f}{o.junctions:>11}")


if __name__ == "__main__":
    main()
