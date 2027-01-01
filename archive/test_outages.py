"""Run with: python -m unittest"""
import unittest

from archive.outages import summarize, suspended_lines


def alert(time, label, header, n=0, lines="J | M"):
    return {"date": f"2026-01-13T{time}:00", "status_label": label, "header": header,
            "update_number": str(n), "affected": lines}


class OutageTest(unittest.TestCase):
    def test_times_and_minutes(self):
        row = summarize("1", [
            alert("08:00", "delays", "J M trains are delayed.", 0),
            alert("08:10", "part-suspended", "No M between Marcy Av and 2 Av.", 1),
            alert("08:30", "part-suspended", "No M between Marcy Av and 2 Av.", 2),
            alert("08:45", "delays", "J M trains are running with delays.", 3)])
        self.assertEqual((row["minutes_min"], row["minutes_max"]), (20, 35))
        self.assertEqual((row["lines_suspended"], row["end_clear"]), ("M", "yes"))

    def test_unknown_end_stays_blank(self):
        row = summarize("1", [alert("08:00", "suspended", "M service is suspended.")])
        self.assertEqual((row["minutes_max"], row["end_clear"]), ("", "no"))

    def test_overnight_and_long_silence_are_not_an_end(self):
        down = alert("08:00", "suspended", "M service is suspended.", 0)
        night = alert("09:00", "no-scheduled-service", "There is no scheduled M service.", 1)
        late = alert("09:00", "delays", "M trains are running with delays.", 1)
        late["date"] = "2026-02-20T09:00:00"
        for after in (night, late):
            self.assertEqual(summarize("1", [down, after])["end_clear"], "no")

    def test_internal_messages_are_dropped(self):
        self.assertIsNone(summarize("1", [alert("08:00", "suspended", "Screens-only M")]))

    def test_reads_line_names(self):
        for header, lines, want in [
                ("J M trains are suspended between Manhattan and Brooklyn", "J | M", {"J", "M"}),
                ("There is no M train service between A St and B St.", "J | M", {"M"}),
                ("No southbound 4 5 trains from Manhattan.", "2 | 4 | 5", {"4", "5"}),
                ("There is no A or S train service", "A | H", {"A", "H"}),
                ("N trains are delayed", "N", set())]:
            self.assertEqual(suspended_lines(alert("08:00", "", header, lines=lines)), want)


if __name__ == "__main__":
    unittest.main()
