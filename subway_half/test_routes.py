"""Run with: python -m unittest"""
import unittest

import gtfs
from subway_half.dijkstra import shortest_path
from subway_half.graph import Edge, build_graph
from subway_half.main import TEST_TRIPS, find_route, find_station


class DijkstraTest(unittest.TestCase):
    def test_takes_the_cheaper_longer_path(self):
        graph = {"a": [Edge("b", "ride", 10), Edge("c", "ride", 2)],
                 "c": [Edge("b", "ride", 3)]}
        cost, path = shortest_path(graph, ["a"], ["b"])
        self.assertEqual(cost, 5)
        self.assertEqual([e.to for _, e in path], ["c", "b"])

    def test_waiting_counts_one_and_a_half_times(self):
        graph = {"a": [Edge("b", "wait", 10), Edge("b", "ride", 14)]}
        cost, path = shortest_path(graph, ["a"], ["b"])
        self.assertEqual((cost, path[0][1].kind), (14, "ride"))

    def test_no_path(self):
        self.assertIsNone(shortest_path({}, ["a"], ["b"]))


class SubwayTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.feed = gtfs.load(gtfs.download())
        cls.normal = build_graph(cls.feed)
        cls.no_m = build_graph(cls.feed, {"M"})

    def test_down_line_is_gone(self):
        nodes = set(self.no_m) | {e.to for edges in self.no_m.values() for e in edges}
        self.assertFalse([n for n in nodes if n[1] == "M"])
        self.assertTrue([n for n in self.normal if n[1] == "M"])

    def test_removing_a_line_never_helps(self):
        for a, b in TEST_TRIPS:
            start, end = find_station(self.feed, a), find_station(self.feed, b)
            before = find_route(self.normal, start, end)[0]
            after = find_route(self.no_m, start, end)[0]
            self.assertGreaterEqual(after, before)

    def test_stations_with_two_ids(self):
        self.assertEqual(find_station(self.feed, "A32"), {"A32", "D20"})
        self.assertEqual(find_station(self.feed, "A41"), {"A41", "R29"})


if __name__ == "__main__":
    unittest.main()
