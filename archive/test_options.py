import unittest

from archive.options import Option, worth_showing


class OptionsTest(unittest.TestCase):
    def test_drops_only_options_beaten_on_everything(self):
        cheap = Option("cheap", 3, 60, changes=2)
        fast = Option("fast", 50, 30, changes=1)
        comfy = Option("comfy", 55, 40)  # dearer and slower, but no changes
        beaten = Option("beaten", 55, 45, changes=1)
        self.assertEqual(worth_showing([comfy, beaten, fast, cheap]), [cheap, fast, comfy])

    def test_keeps_one_of_two_equal_options(self):
        self.assertEqual(len(worth_showing([Option("a", 3, 60), Option("b", 3, 60)])), 1)


if __name__ == "__main__":
    unittest.main()
