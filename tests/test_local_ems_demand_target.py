# SPDX-License-Identifier: GPL-3.0-or-later
"""Economic target tests with no HA runtime or actuator."""
import sys
import unittest
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "local_ems"))
from demand_target import economic_demand_target  # noqa: E402


class EconomicDemandTargetTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 10, 10, 8, tzinfo=UTC)
        self.month = dict(month="2026-12", source_entity="sensor.import",
                          timezone="Europe/Vienna", coverage="complete",
                          peak_kw=6.4, peak_quality="exact", valid_quarters=12,
                          peak_quarter_start="2026-12-10T09:30:00+00:00")

    def decide(self, **kw):
        return economic_demand_target(**dict(
            dict(enabled=True, base_kw=3.0, ceiling_kw=10.0,
                 monthly=self.month, now=self.now,
                 timezone_name="Europe/Vienna", source_entity="sensor.import"), **kw))

    def test_default_disabled_no_recommendation(self):
        self.assertIsNone(self.decide(enabled=False).target_kw)

    def test_no_month_peak_uses_floor(self):
        r = self.decide(monthly={})
        self.assertEqual((r.target_kw, r.reason), (3.0, "month_or_source_unavailable"))

    def test_observed_peak_reused(self):
        r = self.decide()
        self.assertEqual((r.target_kw, r.reason), (6.4, "observed_peak"))

    def test_configured_floor_is_minimum(self):
        self.assertEqual(self.decide(monthly=dict(self.month, peak_kw=2.0)).target_kw, 3.0)

    def test_hard_cap_never_raised(self):
        r = self.decide(monthly=dict(self.month, peak_kw=11.2))
        self.assertEqual((r.target_kw, r.reason), (10.0, "observed_peak_capped"))
        self.assertEqual(self.decide(base_kw=8.0, ceiling_kw=2.0, monthly={}).target_kw, 2.0)

    def test_missing_coverage_is_not_zero_or_extra_budget(self):
        r = self.decide(monthly=dict(self.month, coverage="partial"))
        self.assertEqual((r.target_kw, r.reason), (6.4, "observed_peak_incomplete_coverage"))

    def test_reconstructing_peak_not_reused(self):
        self.assertEqual(self.decide(monthly=dict(self.month, coverage="reconstructing")).target_kw, 3.0)

    def test_estimated_peak_not_reused(self):
        r = self.decide(monthly=dict(self.month, peak_quality="estimated_boundary"))
        self.assertEqual((r.target_kw, r.reason), (3.0, "estimated_peak_not_reused"))

    def test_forecast_does_not_increase_target(self):
        self.assertEqual(self.decide(monthly=dict(self.month, forecast_kw=99, committed_kw=99)).target_kw, 6.4)
        self.assertEqual(self.decide(monthly=dict(self.month, peak_kw=None, forecast_kw=99)).target_kw, 3.0)

    def test_new_month_starts_from_floor(self):
        self.assertEqual(self.decide(now=datetime(2026, 12, 31, 23, 0, tzinfo=UTC)).target_kw, 3.0)

    def test_reject_other_source_or_timezone(self):
        for other in ({"source_entity": "sensor.other"}, {"timezone": "UTC"}, {"month": "2026-11"}):
            self.assertEqual(self.decide(monthly=dict(self.month, **other)).target_kw, 3.0)

    def test_no_valid_quarters(self):
        for count in (0, -1, True, None, "12"):
            self.assertEqual(self.decide(monthly=dict(self.month, valid_quarters=count)).target_kw, 3.0)

    def test_reject_unfinished_or_misaligned_interval(self):
        for start in ("2026-12-10T10:00:00+00:00", "2026-12-10T09:31:00+00:00",
                      "2026-11-30T22:45:00+00:00", "2026-12-10T09:30:00", "invalid"):
            self.assertEqual(self.decide(monthly=dict(self.month, peak_quarter_start=start)).target_kw, 3.0)

    def test_invalid_context_never_grants_target(self):
        for other in ({"timezone_name": "Invalid/Zone"}, {"source_entity": ""},
                      {"now": datetime(2026, 12, 10, 10, 8)}):
            self.assertIsNone(self.decide(**other).target_kw)

    def test_invalid_input_never_grants_target(self):
        for v in (float("nan"), float("inf"), -1, 0, True, None):
            self.assertIsNone(self.decide(base_kw=v).target_kw)
            self.assertIsNone(self.decide(ceiling_kw=v).target_kw)
        for v in (float("nan"), float("inf"), -1, True, None):
            self.assertEqual(self.decide(monthly=dict(self.month, peak_kw=v)).target_kw, 3.0)

if __name__ == "__main__":
    unittest.main()
