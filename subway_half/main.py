"""Find the best subway route on a weekday around 9 AM, with and without a line.

  python main.py                          the two test trips, M running and down
  python main.py --down J M               close other lines instead
  python main.py --down "M: Myrtle Av to Metropolitan Av"     close part of a line
  python main.py --from L10 --to A41      a different trip (station ids or names)
"""
import argparse

import gtfs
from subway_half.closures import parse_down
from subway_half.dijkstra import shortest_path
from subway_half.graph import build_graph

TEST_TRIPS = [("M13", "A32"), ("M13", "A41")]  # Lorimer St (J/M) to W 4 St, Jay St


def find_station(feed, text):
    """Accept a station id or an exact name. Returns every station id with the
    same name that is joined by an official transfer (W 4 St is A32 and D20)."""
    if text in feed.stations:
        matches = [text]
    else:
        matches = [s for s, v in feed.stations.items() if v[0].lower() == text.lower()]
    if not matches:
        raise SystemExit(f"No station called {text!r}. Use the exact MTA name or id.")
    first = matches[0]
    name = feed.stations[first][0]
    group = {first} | {b for a, b in feed.transfers
                       if a == first and feed.stations[b][0] == name}
    if not set(matches) <= group:
        raise SystemExit(f"{text!r} is more than one station. Pick an id: {', '.join(matches)}")
    return group


def find_route(graph, start, end):
    return shortest_path(graph,
                         [(side, s) for s in sorted(start) for side in ("in", "out")],
                         [(side, s) for s in sorted(end) for side in ("in", "out")])


def describe(feed, path):
    """Turn path edges into (text, minutes) steps, joining rides on one train."""
    def name(platform_or_station):
        return feed.stations[feed.parent.get(platform_or_station, platform_or_station)][0]

    steps = []
    ride = None  # [boarding platform, line, stops, minutes]
    for node, edge in path:
        if edge.kind == "ride":
            ride = ride or [*node, 0, 0]
            ride[2] += 1
            ride[3] += edge.minutes
        elif edge.kind == "exit":
            platform, line, stops, minutes = ride
            steps.append((f"Ride the {line} from {name(platform)} to {name(edge.to[1])} "
                          f"({stops} stop{'s' * (stops != 1)})", minutes))
            ride = None
        elif edge.kind == "wait":
            steps.append((f"Wait for the {edge.to[1]} toward {feed.headsigns[edge.to]}",
                          edge.minutes))
        elif edge.kind == "transfer":
            a, b = name(node[1]), name(edge.to[1])
            steps.append((f"Transfer at {a}" + (f" to {b}" if a != b else ""), edge.minutes))
        else:
            steps.append((f"Walk from {name(node[1])} to {name(edge.to[1])}", edge.minutes))
    return steps


def print_route(feed, graph, start, end, status):
    names = [feed.stations[min(s)][0] for s in (start, end)]
    print(f"\n{names[0]} -> {names[1]}  |  weekday 9 AM  |  {status}")
    result = find_route(graph, start, end)
    if result is None:
        print("  No route found.")
        return
    cost, path = result
    for i, (text, minutes) in enumerate(describe(feed, path), 1):
        print(f"  {i}. {text:<68} {minutes:5.1f} min")
    total = sum(edge.minutes for _, edge in path)
    print(f"  Total: {total:.1f} min  (weighted cost {cost:.1f}, waiting counts 1.5x)")


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--down", nargs="+", default=["M"], metavar="LINE")
    p.add_argument("--from", dest="start", metavar="STATION")
    p.add_argument("--to", dest="end", metavar="STATION")
    p.add_argument("--refresh", action="store_true", help="download the feed again")
    args = p.parse_args()
    if bool(args.start) != bool(args.end):
        p.error("--from and --to go together")

    feed = gtfs.load(gtfs.download(args.refresh))
    normal, reduced = build_graph(feed), build_graph(feed, *parse_down(feed, args.down))
    trips = [(args.start, args.end)] if args.start else TEST_TRIPS
    label = ", ".join(args.down)
    for a, b in trips:
        start, end = find_station(feed, a), find_station(feed, b)
        print_route(feed, normal, start, end, "all lines running")
        print_route(feed, reduced, start, end, f"{label} down")


if __name__ == "__main__":
    main()
