import unittest

import gtfs
from subway_half.closures import closed_rides, parse_down
from subway_half.graph import build_graph
from subway_half.main import find_route


def toy_feed(rides):
    """Stations are single letters; platforms add N or S for direction."""
    both = [("X", a + "S", b + "S") for a, b in rides] + [("X", b + "N", a + "N") for a, b in rides]
    letters = {x for ride in rides for x in ride}
    return gtfs.Feed({x: (x, 0, 0) for x in letters}, {x + d: x for x in letters for d in "NS"},
                     {}, {r: [1] for r in both}, {}, {}, 60)


class StretchTest(unittest.TestCase):
    def test_closes_both_directions_and_nothing_else(self):
        feed = toy_feed(["AB", "BC", "CD", "DE"])
        self.assertEqual(closed_rides(feed, "X", "B", "D"),
                         {("X", "BS", "CS"), ("X", "CS", "DS"), ("X", "CN", "BN"), ("X", "DN", "CN")})

    def test_closes_express_trains_that_skip_the_ends(self):
        feed = toy_feed(["AB", "BC", "CD", "DE", "AE"])
        self.assertIn(("X", "AS", "ES"), closed_rides(feed, "X", "B", "D"))

    def test_leaves_other_branches_open(self):
        feed = toy_feed(["AB", "BC", "CD", "BP", "PQ"])
        closed = closed_rides(feed, "X", "B", "D")
        self.assertNotIn(("X", "BS", "PS"), closed)
        self.assertIn(("X", "BS", "CS"), closed)


class RealFeedTest(unittest.TestCase):
    def test_m_cut_at_myrtle(self):
        feed = gtfs.load(gtfs.download())
        graph = build_graph(feed, *parse_down(feed, ["M: Myrtle Av to Metropolitan Av"]))
        served = {feed.parent[n[0]] for n in graph if n[1] == "M"}
        self.assertIn("M11", served)       # Myrtle Av keeps its trains to Manhattan
        self.assertIn("M13", served)       # Lorimer St still runs
        self.assertNotIn("M09", served)    # Knickerbocker Av is closed
        self.assertAlmostEqual(find_route(graph, {"M13"}, {"A32"})[0],
                               find_route(build_graph(feed), {"M13"}, {"A32"})[0])


if __name__ == "__main__":
    unittest.main()
