"""Turn the feed into a graph.

Nodes
  (platform, line)   on a train, e.g. ("M13S", "M")
  ("in", station)    in the station, ready to wait for a train
  ("out", station)   just off a train (or just starting the trip)

Edges
  ride      (platform, line) -> (next platform, line)
  exit      (platform, line) -> ("out", station), free
  transfer  ("out", station) -> ("in", station), official MTA transfer time
  walk      ("out", station) -> ("in", nearby station), on the street
  wait      ("in", station)  -> (platform, line)

Splitting "in" from "out" makes every train change pay its transfer time,
while getting off at the destination costs nothing extra.
"""
import math
from collections import defaultdict
from dataclasses import dataclass
from statistics import median

WAIT_WEIGHT = 1.5
WALK_LIMIT_M = 400
WALK_SPEED = 80  # meters per minute
DEFAULT_TRANSFER = 3  # minutes, for the few stations the MTA lists no time for


@dataclass(frozen=True)
class Edge:
    to: tuple
    kind: str
    minutes: float

    @property
    def cost(self):
        return self.minutes * (WAIT_WEIGHT if self.kind == "wait" else 1)


def distance_m(a, b):
    """Straight-line meters between two (name, lat, lon) stations."""
    dy = (a[1] - b[1]) * 111_195
    dx = (a[2] - b[2]) * 111_195 * math.cos(math.radians((a[1] + b[1]) / 2))
    return math.hypot(dx, dy)


def is_down(line, down):
    """Closing the 6 also closes its express version, 6X."""
    return line in down or (line.endswith("X") and line[:-1] in down)


def build_graph(feed, down=(), closed=()):
    """down: lines to leave out. closed: single (line, a, b) rides to leave out."""
    graph = defaultdict(list)
    boardable = set()  # every (platform, line) with a train going somewhere
    platforms = set()  # every (platform, line) a running train serves

    # RIDE edges: each stop to the next stop on the same line
    for (line, a, b), times in feed.rides.items():
        if not is_down(line, down) and (line, a, b) not in closed:
            graph[a, line].append(Edge((b, line), "ride", median(times)))
            platforms |= {(a, line), (b, line)}
            boardable.add((a, line))

    # EXIT and WAIT edges: getting off a train, and waiting to board one
    for platform, line in platforms:
        station = feed.parent[platform]
        graph[platform, line].append(Edge(("out", station), "exit", 0))
        if (platform, line) in boardable:
            wait = feed.window / feed.departures[platform, line] / 2  # half the average gap
            graph["in", station].append(Edge((platform, line), "wait", wait))

    # TRANSFER edges: changing trains, using the MTA's transfer times
    same_station = {(s, s): DEFAULT_TRANSFER for s in feed.stations}
    for (a, b), minutes in (same_station | feed.transfers).items():
        graph["out", a].append(Edge(("in", b), "transfer", minutes))

    # WALK edges: nearby stations with no official transfer.
    # The feed has no walking times, so minutes = distance / walking speed.
    for a, place_a in feed.stations.items():
        for b, place_b in feed.stations.items():
            if a != b and (a, b) not in feed.transfers:
                meters = distance_m(place_a, place_b)
                if meters <= WALK_LIMIT_M:
                    graph["out", a].append(Edge(("in", b), "walk", meters / WALK_SPEED))
    return graph
