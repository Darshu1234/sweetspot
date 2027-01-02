"""Run with: .venv/Scripts/python -m unittest uber.test_uber_prices"""
import unittest

from uber.uber_prices import find_zone

SQUARE = [[0, 0], [4, 0], [4, 4], [0, 4], [0, 0]]
HOLE = [[1, 1], [2, 1], [2, 2], [1, 2], [1, 1]]
ZONES = [{"geometry": {"coordinates": [[SQUARE, HOLE]]}, "properties": "zone"}]


class ZoneTest(unittest.TestCase):
    def test_inside_outside_and_hole(self):
        self.assertEqual(find_zone(3, 3, ZONES), "zone")
        self.assertIsNone(find_zone(5, 3, ZONES))
        self.assertIsNone(find_zone(1.5, 1.5, ZONES))


if __name__ == "__main__":
    unittest.main()
