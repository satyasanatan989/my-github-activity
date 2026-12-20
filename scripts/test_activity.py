"""Offline regression tests for the profile update and checked-in data."""
from datetime import date, timedelta
import json
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

import fetch_contributions as fetch
import render_heatmap_svg as chart


def series(*counts):
    start = date(2026, 1, 30)
    return [{"date": (start + timedelta(days=i)).isoformat(), "count": count}
            for i, count in enumerate(counts)]


class CalendarTests(unittest.TestCase):
    def test_tooltips_and_sorting(self):
        markup = """
        <td class="ContributionCalendar-day" data-date="2026-02-02" data-level="0"></td>
        <td id="d" class="ContributionCalendar-day" data-date="2026-02-01"></td>
        <td id="b" class="x ContributionCalendar-day" data-date="2026-01-31"></td>
        <td class="ContributionCalendar-day" data-date="2026-01-30" aria-label="1 contribution on Friday"></td>
        <tool-tip for="d">No contributions on Sunday</tool-tip>
        <tool-tip for="b">  <b>1,234</b> contributions on Saturday</tool-tip>
        """
        self.assertEqual(fetch.parse_days(markup), series(1, 1234, 0, 0))

    def test_missing_calendar_or_count(self):
        for html in ("<html/>", '<td class="ContributionCalendar-day" data-date="2026-01-30" data-level="2"></td>'):
            with self.assertRaises(ValueError):
                fetch.parse_days(html)

    def test_reject_partial_live_calendar(self):
        with patch.object(fetch, "urlopen"), patch.object(fetch, "parse_days", return_value=series(1)):
            with self.assertRaisesRegex(ValueError, "length"):
                fetch.fetch_days()

    def test_reject_gap_duplicate_reversal_and_invalid_counts(self):
        days = series(2, 1, 3)
        for bad in ([], days[::2], days[::-1], days + days[-1:], series(-1), series(True), series(1.5)):
            with self.assertRaises(ValueError):
                fetch.build_data(bad)

    def test_streak_can_end_yesterday(self):
        data = fetch.build_data(series(1, 1, 0, 5, 0))
        self.assertEqual(data["current_streak"], {"length": 1, "start": "2026-02-02", "end": "2026-02-02"})
        self.assertEqual(data["longest_streak"]["length"], 2)
        self.assertEqual(data["active_days"], 3)
        self.assertEqual([m["total"] for m in data["monthly"]], [2, 5])

    def test_streak_ends_after_two_empty_days(self):
        self.assertEqual(fetch.compute_current_streak(series(2, 0, 0)), (0, None, None))
        self.assertEqual(fetch.compute_current_streak([]), (0, None, None))

    def test_empty_activity(self):
        data = fetch.build_data(series(0, 0))
        self.assertEqual(data["avg_per_active_day"], 0)
        self.assertEqual(data["longest_streak"]["length"], 0)
        self.assertNotIn("0 on 2026", chart.render(data))

    def test_week_alignment(self):
        grid = chart.build_grid(series(1, 2, 3))
        self.assertEqual(grid[0][5][0], "2026-01-30")
        self.assertEqual(grid[1][0][0], "2026-02-01")

    def test_escaped_name_and_reduced_motion(self):
        svg = chart.render(fetch.build_data(series(1), "a&b"))
        self.assertIn("@a&b", ET.fromstring(svg)[0].text)
        self.assertIn("prefers-reduced-motion", svg)
        self.assertNotIn("1 days", svg)

    def test_snapshot_consistency(self):
        snapshot = json.loads(chart.IN_PATH.read_text(encoding="utf-8"))
        computed = fetch.build_data(snapshot["days"], snapshot["username"])
        for key, value in computed.items():
            if key != "generated_at":
                self.assertEqual(snapshot[key], value, key)
        svg = ET.fromstring(chart.render(snapshot))
        cells = svg.findall(".//{*}rect/{*}title")
        self.assertEqual(len(cells), len(snapshot["days"]))
        self.assertIn(snapshot["username"], svg[0].text)


if __name__ == "__main__":
    unittest.main()
