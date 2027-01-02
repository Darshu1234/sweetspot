"""Run with: .venv/Scripts/python -m unittest uber.test_uber_trips"""
import math
import unittest

from uber.uber_trips import center, to_miles


class DistanceTest(unittest.TestCase):
    def test_center_of_two_squares_is_weighted_by_area(self):
        small = [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]]
        big = [[[2, 0], [4, 0], [4, 2], [2, 2], [2, 0]]]
        lon, lat = center([small, big])
        self.assertAlmostEqual(lon, (0.5 * 1 + 3 * 4) / 5)
        self.assertAlmostEqual(lat, (0.5 * 1 + 1 * 4) / 5)

    def test_w4_to_jfk_is_about_13_miles(self):
        # Station to terminal area, straight line.
        miles = math.dist(to_miles(-74.0003, 40.7323), to_miles(-73.7781, 40.6413))
        self.assertAlmostEqual(miles, 13.2, delta=0.3)


if __name__ == "__main__":
    unittest.main()
