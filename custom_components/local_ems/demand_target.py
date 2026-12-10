# SPDX-License-Identifier: GPL-3.0-or-later
"""Read-only economic demand target, separate from the fixed technical limit."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from math import isfinite
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


@dataclass(frozen=True)
class DemandTarget:
    target_kw: float | None
    reason: str
    observed_peak_kw: float | None = None
    coverage: str | None = None
    floor_kw: float | None = None
    ceiling_kw: float | None = None


def _finite(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        value = float(value)
    except (ValueError, TypeError, OverflowError):
        return None
    return value if isfinite(value) else None


def economic_demand_target(
    *, enabled: bool, base_kw: float, ceiling_kw: float,
    monthly: Mapping[str, Any], now: datetime, timezone_name: str,
    source_entity: str,
) -> DemandTarget:
    """Reuse only an exact observed completed-quarter maximum, never a forecast.

    The known maximum is a lower bound even with incomplete coverage. Missing
    quarters cannot justify a higher target. Estimated maxima, unverified
    identities and reconstructing history fall back to the configured floor.
    The fixed configured ceiling is never raised by this advisory policy.
    """
    if enabled is not True:
        return DemandTarget(None, "disabled")
    floor = _finite(base_kw)
    cap = _finite(ceiling_kw)
    if floor is None or cap is None or not 0.1 <= floor <= 100 or not 0.1 <= cap <= 100:
        return DemandTarget(None, "invalid_configuration")
    floor = min(floor, cap)
    coverage = monthly.get("coverage")
    coverage = coverage if isinstance(coverage, str) else None

    def fallback(reason: str) -> DemandTarget:
        return DemandTarget(floor, reason, coverage=coverage,
                            floor_kw=floor, ceiling_kw=cap)

    if now.tzinfo is None or not source_entity:
        return DemandTarget(None, "invalid_context", floor_kw=floor, ceiling_kw=cap)
    try:
        zone = ZoneInfo(timezone_name)
        local = now.astimezone(zone)
    except (ZoneInfoNotFoundError, TypeError, ValueError, OverflowError):
        return DemandTarget(None, "invalid_context", floor_kw=floor, ceiling_kw=cap)
    if (monthly.get("month") != local.strftime("%Y-%m")
            or monthly.get("source_entity") != source_entity
            or monthly.get("timezone") != timezone_name):
        return fallback("month_or_source_unavailable")
    if coverage not in ("complete", "partial", "pending"):
        return fallback("history_unconfirmed")
    peak = _finite(monthly.get("peak_kw"))
    count = monthly.get("valid_quarters")
    if peak is None or peak < 0 or type(count) is not int or count < 1:
        return fallback("no_completed_peak")
    if monthly.get("peak_quality") != "exact":
        return fallback("estimated_peak_not_reused")
    try:
        start = datetime.fromisoformat(monthly["peak_quarter_start"])
        if start.tzinfo is None:
            return fallback("invalid_peak_interval")
        start = start.astimezone(UTC)
        local_start = start.astimezone(zone)
        if (local_start.strftime("%Y-%m") != local.strftime("%Y-%m")
                or local_start.minute % 15 != 0
                or local_start.second or local_start.microsecond
                or start + timedelta(minutes=15) > now.astimezone(UTC)):
            return fallback("invalid_peak_interval")
    except (KeyError, ValueError, TypeError, OverflowError):
        return fallback("invalid_peak_interval")

    target = min(cap, max(floor, peak))
    if peak > cap:
        reason = "observed_peak_capped"
    elif peak <= floor:
        reason = "configured_floor"
    elif coverage == "complete":
        reason = "observed_peak"
    else:
        reason = "observed_peak_incomplete_coverage"
    return DemandTarget(target, reason, peak, coverage, floor, cap)
