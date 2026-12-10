"""Pure, testable quarter-hour demand calculations for Local EMS.

No Home Assistant state history is stored here. Samples come from HA Recorder
at startup and from HA state events during operation.
"""
# SPDX-License-Identifier: GPL-3.0-or-later
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta
from math import isfinite
from zoneinfo import ZoneInfo

QUARTER = timedelta(minutes=15)
MAX_BOUNDARY_GAP = timedelta(minutes=3)
MIN_TREND_SPAN = timedelta(seconds=15)


@dataclass(frozen=True)
class Sample:
    timestamp: datetime
    energy_kwh: float


@dataclass(frozen=True)
class PeakReading:
    valid: bool
    quality: str
    energy_kwh: float | None = None
    quarter_average_kw: float | None = None
    committed_kw: float | None = None
    forecast_kw: float | None = None
    remaining_budget_kwh: float | None = None
    allowed_remaining_kw: float | None = None
    minutes_to_limit: float | None = None
    trend_kw: float | None = None


def quarter_start_utc(now: datetime, timezone_name: str) -> datetime:
    """Use local clock quarters, including both occurrences of a DST hour."""
    local = now.astimezone(ZoneInfo(timezone_name))
    start = local.replace(minute=(local.minute // 15) * 15, second=0, microsecond=0)
    return start.astimezone(UTC)


def _invalid(reason: str) -> PeakReading:
    return PeakReading(valid=False, quality=reason)


def _baseline(samples: list[Sample], start: datetime) -> tuple[float | None, str]:
    before = next((s for s in reversed(samples) if s.timestamp <= start), None)
    after = next((s for s in samples if s.timestamp >= start), None)
    if before is None or after is None:
        return None, "missing_boundary"
    if before.timestamp == start:
        return before.energy_kwh, "exact"
    if after.timestamp == start:
        return after.energy_kwh, "exact"
    gap = after.timestamp - before.timestamp
    if gap <= timedelta(0) or gap > MAX_BOUNDARY_GAP:
        return None, "boundary_gap"
    fraction = (start - before.timestamp).total_seconds() / gap.total_seconds()
    return before.energy_kwh + (after.energy_kwh - before.energy_kwh) * fraction, "estimated_boundary"


def calculate_peak(
    samples: list[Sample],
    now: datetime,
    quarter_start: datetime,
    warning_kw: float,
    limit_kw: float,
    stale_after: timedelta,
) -> PeakReading:
    """Calculate quarter demand and projection from an import-only energy counter.

    A forecast may use extrapolation, but committed_kw never includes projected
    energy. Never silently assume a missing quarter baseline is zero.
    """
    if limit_kw <= 0 or not 0 < warning_kw < limit_kw:
        return _invalid("invalid_configuration")
    if not samples:
        return _invalid("missing_source")
    readings = sorted((s for s in samples if s.timestamp <= now), key=lambda s: s.timestamp)
    if not readings:
        return _invalid("missing_source")

    newest = readings[-1]
    if newest.timestamp < quarter_start:
        return _invalid("waiting_for_sample")
    if now - newest.timestamp > stale_after:
        return _invalid("stale")

    baseline, boundary_quality = _baseline(readings, quarter_start)
    if baseline is None:
        return _invalid(boundary_quality)

    previous_value = None
    for sample in readings:
        if previous_value is not None and sample.energy_kwh < previous_value - 1e-6:
            return _invalid("counter_reset")
        previous_value = sample.energy_kwh

    energy = newest.energy_kwh - baseline
    if energy < -1e-6:
        return _invalid("counter_reset")
    energy = max(0.0, energy)

    elapsed_hours = (newest.timestamp - quarter_start).total_seconds() / 3600.0
    # The actual average uses exactly the time interval observed by the meter,
    # not wall-clock now (which can be several seconds later). At t=0 the
    # quotient E/t is undefined, so expose unknown rather than an invented 0.
    quarter_average_kw = energy / elapsed_hours if elapsed_hours > 0 else None
    in_quarter = [s for s in readings if quarter_start <= s.timestamp <= newest.timestamp]
    target = newest.timestamp - timedelta(seconds=60)
    candidate = next((s for s in reversed(in_quarter) if s.timestamp <= target), None)
    if candidate is None and in_quarter:
        candidate = in_quarter[0]

    if candidate is not None and newest.timestamp - candidate.timestamp >= MIN_TREND_SPAN:
        hours = (newest.timestamp - candidate.timestamp).total_seconds() / 3600.0
        trend_kw = max(0.0, (newest.energy_kwh - candidate.energy_kwh) / hours)
    elif elapsed_hours >= MIN_TREND_SPAN.total_seconds() / 3600:
        trend_kw = energy / elapsed_hours
    else:
        trend_kw = 0.0

    end = quarter_start + QUARTER
    remaining_hours_since_reading = max(0.0, (end - newest.timestamp).total_seconds() / 3600)
    remaining_hours_since_now = max(0.0, (end - now).total_seconds() / 3600)
    budget_kwh = limit_kw * 0.25
    committed_kw = energy * 4.0
    forecast_kw = max(committed_kw, 4.0 * (energy + trend_kw * remaining_hours_since_reading))
    left_kwh = max(0.0, budget_kwh - energy)
    allowed_kw = left_kwh / remaining_hours_since_now if remaining_hours_since_now > 0 else 0.0
    minutes_to_limit = None
    if energy >= budget_kwh:
        minutes_to_limit = 0.0
    elif trend_kw > 0:
        candidate_minutes = (budget_kwh - energy) / trend_kw * 60.0
        candidate_minutes -= (now - newest.timestamp).total_seconds() / 60.0
        if 0 <= candidate_minutes <= remaining_hours_since_now * 60:
            minutes_to_limit = candidate_minutes

    return PeakReading(
        valid=True,
        quality=boundary_quality if boundary_quality != "exact" else "ok",
        energy_kwh=round(energy, 5),
        quarter_average_kw=(
            round(quarter_average_kw, 4)
            if quarter_average_kw is not None else None
        ),
        committed_kw=round(committed_kw, 4),
        forecast_kw=round(forecast_kw, 4),
        remaining_budget_kwh=round(left_kwh, 5),
        allowed_remaining_kw=round(allowed_kw, 4),
        minutes_to_limit=round(minutes_to_limit, 2) if minutes_to_limit is not None else None,
        trend_kw=round(trend_kw, 4),
    )


def month_start_utc(now: datetime, timezone_name: str) -> datetime:
    """Start of the local calendar month; use UTC for interval arithmetic."""
    return now.astimezone(ZoneInfo(timezone_name)).replace(
        day=1, hour=0, minute=0, second=0, microsecond=0, fold=0
    ).astimezone(UTC)


def completed_quarter_peak(
    samples: list[Sample], start: datetime
) -> tuple[float | None, str]:
    """Final import demand, using two measured or bracketed quarter boundaries.

    Only the relevant observations are considered. No trend extrapolation,
    partial-interval average or assumed zero is permitted.
    """
    end = start + QUARTER
    readings = sorted(samples, key=lambda s: s.timestamp)
    first = next((i for i in range(len(readings) - 1, -1, -1)
                  if readings[i].timestamp <= start), None)
    last = next((i for i, s in enumerate(readings) if s.timestamp >= end), None)
    if first is None or last is None:
        return None, "missing_boundary"
    window = readings[first:last + 1]
    if any(not isfinite(s.energy_kwh) or s.energy_kwh < 0 for s in window):
        return None, "source_unavailable"
    if any(b.energy_kwh < a.energy_kwh - 1e-6
           for a, b in zip(window, window[1:])):
        return None, "counter_reset"
    left, left_quality = _baseline(window, start)
    right, right_quality = _baseline(window, end)
    if left is None:
        return None, left_quality
    if right is None:
        return None, right_quality
    if right < left - 1e-6:
        return None, "counter_reset"
    quality = ("exact" if left_quality == right_quality == "exact"
               else "estimated_boundary")
    return round(max(0.0, right - left) * 4.0, 4), quality


@dataclass
class MonthPeak:
    finished: int = 0
    valid: int = 0
    peak_kw: float | None = None
    peak_quarter_start: str | None = None
    peak_quality: str | None = None

    def add(self, start: datetime, kw: float | None, quality: str) -> None:
        self.finished += 1
        if kw is None:
            return
        self.valid += 1
        if (self.peak_kw is None or kw > self.peak_kw
                or (kw == self.peak_kw and quality == "exact"
                    and self.peak_quality != "exact")):
            self.peak_kw = kw
            self.peak_quarter_start = start.isoformat()
            self.peak_quality = quality

    def summary(self, expected: int) -> dict:
        missing = max(0, self.finished - self.valid)
        pending = max(0, expected - self.finished)
        coverage = ("partial" if missing else
                    "pending" if pending or not expected else "complete")
        return {
            "peak_kw": self.peak_kw,
            "peak_quarter_start": self.peak_quarter_start,
            "peak_quality": self.peak_quality,
            "valid_quarters": self.valid,
            "missing_quarters": missing,
            "pending_quarters": pending,
            "expected_completed_quarters": expected,
            "coverage": coverage,
        }


class MonthlyPeakTracker:
    """Bounded live quarter buffer and restorable aggregate, not a raw-data log."""

    def __init__(
        self, now: datetime, timezone_name: str, source: str,
        checkpoint: dict | None = None,
    ) -> None:
        self.timezone_name = timezone_name
        self.source = source
        self.cursor = month_start_utc(now, timezone_name)
        self.months: dict[str, MonthPeak] = {}
        self.samples: list[Sample] = []
        if checkpoint:
            self._restore(now, checkpoint)

    def _key(self, when: datetime) -> str:
        return when.astimezone(ZoneInfo(self.timezone_name)).strftime("%Y-%m")

    def _restore(self, now: datetime, checkpoint: dict) -> None:
        """Restore HA's native sensor checkpoint only for the same meter/zone."""
        try:
            if (checkpoint["version"] != 1
                    or checkpoint["source"] != self.source
                    or checkpoint["timezone"] != self.timezone_name):
                return
            restored_cursor = datetime.fromisoformat(checkpoint["cursor"])
            if restored_cursor.tzinfo is None:
                return
            cursor = restored_cursor.astimezone(UTC)
            earliest = month_start_utc(self.cursor - timedelta(seconds=1),
                                       self.timezone_name)
            if (not earliest <= cursor <= quarter_start_utc(now, self.timezone_name)
                    or cursor != quarter_start_utc(cursor, self.timezone_name)):
                return
            restored = {}
            for key, raw in checkpoint["months"].items():
                if key not in (self._key(earliest), self._key(now)):
                    continue
                month = MonthPeak(**raw)
                if (type(month.finished) is not int or type(month.valid) is not int
                        or not 0 <= month.valid <= month.finished <= 3100):
                    return
                if month.peak_kw is None:
                    if month.valid or month.peak_quarter_start or month.peak_quality:
                        return
                else:
                    if (not month.valid or not isfinite(month.peak_kw)
                            or month.peak_kw < 0
                            or month.peak_quality not in ("exact", "estimated_boundary")):
                        return
                    peak_start = datetime.fromisoformat(month.peak_quarter_start)
                    if (peak_start.tzinfo is None or self._key(peak_start) != key
                            or peak_start >= cursor):
                        return
                restored[key] = month
            # A checkpoint may only skip intervals for which its aggregate
            # actually accounts. Reject a truncated or inconsistent checkpoint.
            current_start = self.cursor
            for key, start in ((self._key(earliest), earliest),
                               (self._key(now), current_start)):
                end = current_start if start == earliest else quarter_start_utc(now, self.timezone_name)
                processed = max(0, (min(cursor, end) - start) // QUARTER)
                month = restored.get(key)
                if month is not None and month.finished != processed:
                    return
                if month is None and processed and (start == current_start or cursor < current_start):
                    return
            self.cursor = cursor
            self.months = restored
        except (KeyError, TypeError, ValueError, AttributeError, OverflowError):
            # Corrupt, incompatible or missing restore data must not fabricate a peak.
            return

    def _finish(self) -> None:
        start = self.cursor
        end = start + QUARTER
        kw, quality = completed_quarter_peak(self.samples, start)
        self.months.setdefault(self._key(start), MonthPeak()).add(start, kw, quality)
        self.cursor = end
        # The next quarter needs only the nearest observation at/before its
        # boundary and the observations after it.
        before = [s for s in self.samples if s.timestamp <= end]
        self.samples = before[-1:] + [s for s in self.samples if s.timestamp > end]

    def feed(self, sample: Sample) -> None:
        """Consume ordered observations, including explicit invalid samples."""
        if sample.timestamp < self.cursor - MAX_BOUNDARY_GAP:
            return
        if self.samples and sample.timestamp < self.samples[-1].timestamp:
            return
        if self.samples and sample.timestamp == self.samples[-1].timestamp:
            self.samples[-1] = sample
        else:
            self.samples.append(sample)
        while self.cursor + QUARTER <= sample.timestamp:
            self._finish()

    def advance(self, now: datetime) -> None:
        """Allow boundary interpolation, then finalize a missing quarter as unknown."""
        while self.cursor + QUARTER + MAX_BOUNDARY_GAP <= now:
            self._finish()

    def snapshot(self, now: datetime) -> dict:
        month_start = month_start_utc(now, self.timezone_name)
        key = self._key(now)
        previous_start = month_start_utc(month_start - timedelta(seconds=1),
                                         self.timezone_name)
        previous_key = self._key(previous_start)
        self.months = {k: v for k, v in self.months.items()
                       if k in (key, previous_key)}
        expected = (quarter_start_utc(now, self.timezone_name) - month_start) // QUARTER
        summary = self.months.get(key, MonthPeak()).summary(expected)
        previous = self.months.get(previous_key)
        if previous is not None:
            previous_summary = previous.summary((month_start - previous_start) // QUARTER)
        else:
            previous_summary = None
        return {
            **summary,
            "month": key,
            "source_entity": self.source,
            "timezone": self.timezone_name,
            "previous_month": (
                {"month": previous_key, **previous_summary}
                if previous_summary is not None else None
            ),
            "checkpoint": {
                "version": 1,
                "source": self.source,
                "timezone": self.timezone_name,
                "cursor": self.cursor.isoformat(),
                "months": {k: asdict(v) for k, v in self.months.items()},
            },
        }
