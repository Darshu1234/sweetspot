"""Work out what "--down" means: whole lines, or part of a line.

  M                                       the whole M
  "M: Myrtle Av to Metropolitan Av"       only that stretch, both directions
"""
from collections import defaultdict

from subway_half.graph import is_down


def find_on_line(feed, line, text):
    """The station id for a name, part of a name, or an id, on one line."""
    stations = {feed.parent[p] for l, a, b in feed.rides if l == line for p in (a, b)}
    names = {s: feed.stations[s][0].lower() for s in stations}
    text = text.strip()
    exact = [s for s in stations if text in (s,) or names[s] == text.lower()]
    matches = exact or [s for s in stations if text.lower() in names[s]]
    if len(matches) != 1:
        found = ", ".join(f"{feed.stations[s][0]} ({s})" for s in sorted(matches))
        raise SystemExit(f"{text!r} on the {line}: " + (f"which one? {found}" if found else
                         "no trains stop there at this time of day"))
    return matches[0]


def reachable(rides, start):
    """Every platform a train reaches from start, including start."""
    seen, stack = {start}, [start]
    while stack:
        for b in rides[stack.pop()]:
            if b not in seen:
                seen.add(b)
                stack.append(b)
    return seen


def closed_rides(feed, line, first, last):
    """Ride edges on a line that run through the stretch between two stations.

    Includes express trains that skip an end of the stretch but still pass
    through it. Leaves other branches of the line alone.
    """
    rides = defaultdict(set)
    for l, a, b in feed.rides:
        if l == line:
            rides[a].add(b)
    platforms = set(rides) | {b for ends in rides.values() for b in ends}
    after = {p: reachable(rides, p) for p in platforms}

    def same_branch(p, q):
        return q in after[p] or p in after[q]

    closed = set()
    for start in platforms:
        for end in platforms:
            ends = (feed.parent[start], feed.parent[end])
            if ends in ((first, last), (last, first)) and end in after[start]:
                closed |= {
                    (line, a, b) for a in rides for b in rides[a]
                    if a != end and end in after[a]           # leaves before the end
                    and b != start and b in after[start]      # arrives after the start
                    and same_branch(a, start) and same_branch(b, end)}
    return closed


def parse_down(feed, items):
    """Turn --down items into (whole lines, closed ride edges)."""
    running = {line for line, _, _ in feed.rides}
    lines, closed = set(), set()
    for item in items:
        line, _, stretch = item.partition(":")
        line = line.strip().upper()
        if line not in running:
            raise SystemExit(f"No {line} trains at this time of day.")
        if not stretch:
            lines.add(line)
            continue
        first, to, last = stretch.partition(" to ")
        if not to:
            raise SystemExit(f'Write a stretch like "{line}: Station A to Station B".')
        first, last = find_on_line(feed, line, first), find_on_line(feed, line, last)
        found = set()
        for name in running:
            if is_down(name, {line}):  # the 6 also covers the 6X
                found |= closed_rides(feed, name, first, last)
        if not found:
            raise SystemExit(f"No {line} trains run between those two stations.")
        closed |= found
    return lines, closed
