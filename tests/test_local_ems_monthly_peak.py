# SPDX-License-Identifier: GPL-3.0-or-later
"""Completed-quarter and monthly high-water-mark regression tests."""
import json
import sys
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "local_ems"))
from peak import (  # noqa: E402
    MonthlyPeakTracker, QUARTER, Sample, completed_quarter_peak, month_start_utc,
)

ZONE = "Europe/Vienna"
SOURCE = "sensor.import"
START = datetime(2026, 11, 30, 23, tzinfo=UTC)  # local Dec 1, 00:00


class MonthlyPeakTests(unittest.TestCase):
    def tracker(self, now=START, checkpoint=None):
        return MonthlyPeakTracker(now, ZONE, SOURCE, checkpoint)

    def test_completed_not_partial_or_forecast_and_peak_monotonic(self):
        t = self.tracker()
        t.feed(Sample(START, 100))
        t.feed(Sample(START + timedelta(minutes=1), 101))
        self.assertIsNone(t.snapshot(START + timedelta(minutes=1))["peak_kw"])
        t.feed(Sample(START + QUARTER, 102.8))
        r = t.snapshot(START + QUARTER)
        self.assertEqual(r["peak_kw"], 11.2)
        self.assertEqual(r["peak_quality"], "exact")
        self.assertEqual(r["valid_quarters"], 1)
        self.assertEqual(r["coverage"], "complete")
        t.feed(Sample(START + 2 * QUARTER, 103.8))
        self.assertEqual(t.snapshot(START + 2 * QUARTER)["peak_kw"], 11.2)
        t.feed(Sample(START + 3 * QUARTER, 107.8))
        self.assertEqual(t.snapshot(START + 3 * QUARTER)["peak_kw"], 16)

    def test_interpolate_both_boundaries(self):
        s = [
            Sample(START - timedelta(seconds=30), 99.9),
            Sample(START + timedelta(seconds=30), 100.1),
            Sample(START + QUARTER - timedelta(seconds=30), 102.7),
            Sample(START + QUARTER + timedelta(seconds=30), 102.9),
        ]
        self.assertEqual(completed_quarter_peak(s, START), (11.2, "estimated_boundary"))

    def test_reset_unavailable_and_large_gap_never_make_peak(self):
        end = START + QUARTER
        for observations in [
            [Sample(START, 100), Sample(START + QUARTER / 2, 1), Sample(end, 105)],
            [Sample(START, 100), Sample(START + QUARTER / 2, float("nan")), Sample(end, 105)],
            [Sample(START - timedelta(minutes=5), 100),
             Sample(START + timedelta(minutes=1), 102), Sample(end, 105)],
        ]:
            with self.subTest(observations=observations):
                self.assertIsNone(completed_quarter_peak(observations, START)[0])

    def test_missing_quarters_and_zero_are_distinguished(self):
        t = self.tracker()
        t.advance(START + QUARTER + timedelta(minutes=3))
        r = t.snapshot(START + QUARTER + timedelta(minutes=3))
        self.assertIsNone(r["peak_kw"])
        self.assertEqual(r["missing_quarters"], 1)
        t.feed(Sample(START + 2 * QUARTER, 100))
        t.feed(Sample(START + 3 * QUARTER, 100))
        r = t.snapshot(START + 3 * QUARTER)
        self.assertEqual(r["peak_kw"], 0)
        self.assertEqual(r["valid_quarters"], 1)
        self.assertEqual(r["missing_quarters"], 2)
        self.assertEqual(r["coverage"], "partial")

    def test_restore_keeps_peak_and_does_not_double_count(self):
        t = self.tracker()
        t.feed(Sample(START, 100))
        t.feed(Sample(START + QUARTER, 103))
        now = START + QUARTER
        checkpoint = json.loads(json.dumps(t.snapshot(now)["checkpoint"]))
        restored = self.tracker(now, checkpoint)
        restored.feed(Sample(START, 100))  # too old
        restored.feed(Sample(now, 103))
        restored.feed(Sample(now + QUARTER, 104))
        r = restored.snapshot(now + QUARTER)
        self.assertEqual(r["peak_kw"], 12)
        self.assertEqual(r["valid_quarters"], 2)
        self.assertEqual(r["missing_quarters"], 0)

    def test_restore_rejects_changed_source_or_timezone(self):
        t = self.tracker()
        t.feed(Sample(START, 100))
        t.feed(Sample(START + QUARTER, 103))
        now = START + QUARTER
        cp = t.snapshot(now)["checkpoint"]
        for zone, source in [(ZONE, "sensor.other"), ("UTC", SOURCE)]:
            other = MonthlyPeakTracker(now, zone, source, cp)
            self.assertIsNone(other.snapshot(now)["peak_kw"])

    def test_restore_rejects_truncated_checkpoint_and_naive_cursor(self):
        t = self.tracker()
        t.feed(Sample(START, 100))
        t.feed(Sample(START + QUARTER, 103))
        now = START + QUARTER
        checkpoint = t.snapshot(now)["checkpoint"]
        for cp in [
            {**checkpoint, "months": {}},
            {**checkpoint, "cursor": now.replace(tzinfo=None).isoformat()},
            {**checkpoint, "months": {"2026-12": {
                **checkpoint["months"]["2026-12"], "finished": 2}}},
        ]:
            with self.subTest(cp=cp):
                restored = self.tracker(now, cp)
                self.assertEqual(restored.cursor, START)
                self.assertIsNone(restored.snapshot(now)["peak_kw"])

    def test_rollover_assigns_final_old_quarter_to_old_month(self):
        boundary = datetime(2026, 12, 31, 23, tzinfo=UTC)
        t = self.tracker(boundary - QUARTER)
        t.feed(Sample(boundary - QUARTER, 100))
        t.feed(Sample(boundary - timedelta(seconds=30), 103.9))
        r = t.snapshot(boundary)
        self.assertEqual(r["month"], "2027-01")
        self.assertIsNone(r["peak_kw"])
        t.feed(Sample(boundary + timedelta(seconds=30), 104.1))
        r = t.snapshot(boundary + timedelta(seconds=30))
        self.assertIsNone(r["peak_kw"])
        self.assertEqual(r["previous_month"]["peak_kw"], 16)
        t.feed(Sample(boundary + QUARTER, 105))
        self.assertEqual(t.snapshot(boundary + QUARTER)["peak_kw"], 4)

    def test_dst_repeated_hour_is_two_distinct_intervals(self):
        a = datetime(2026, 10, 25, 0, 30, tzinfo=UTC)
        t = self.tracker(a)
        for i in range(6):
            t.feed(Sample(a + i * QUARTER, 100 + i))
        r = t.snapshot(a + 5 * QUARTER)
        self.assertEqual(r["valid_quarters"], 5)
        self.assertEqual(r["peak_kw"], 4)
        self.assertEqual(month_start_utc(a, ZONE),
                         datetime(2026, 9, 30, 22, tzinfo=UTC))

    def test_month_reset_after_restart_does_not_reuse_old_maximum(self):
        boundary = datetime(2026, 12, 31, 23, tzinfo=UTC)
        t = self.tracker(boundary - QUARTER)
        t.feed(Sample(boundary - QUARTER, 100))
        t.feed(Sample(boundary, 104))
        restored = self.tracker(boundary, t.snapshot(boundary)["checkpoint"])
        r = restored.snapshot(boundary)
        self.assertIsNone(r["peak_kw"])
        self.assertEqual(r["previous_month"]["peak_kw"], 16)


if __name__ == "__main__":
    unittest.main()
