# SPDX-License-Identifier: GPL-3.0-or-later
"""Native HA monthly import demand sensor, with bounded Recorder recovery."""
from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
import logging

from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.history import get_significant_states
from homeassistant.components.sensor import RestoreSensor, SensorDeviceClass, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfPower
from homeassistant.core import Event, EventStateChangedData, EventStateReportedData, State
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.event import (
    async_track_state_change_event,
    async_track_state_report_event,
    async_track_time_interval,
)
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .coordinator import LocalEMSCoordinator
from .peak import MAX_BOUNDARY_GAP, MonthlyPeakTracker, Sample

_LOGGER = logging.getLogger(__name__)
# Bound the number of source states fetched into memory at once.
HISTORY_CHUNK = timedelta(hours=6)


class LocalEMSMonthlyPeak(RestoreSensor):
    """Maximum of completed local 15-minute import intervals in a month."""

    _attr_has_entity_name = True
    _attr_name = "Monthly peak demand"
    _attr_should_poll = False
    _attr_device_class = SensorDeviceClass.POWER
    _attr_native_unit_of_measurement = UnitOfPower.KILO_WATT
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator: LocalEMSCoordinator, entry: ConfigEntry) -> None:
        self.coordinator = coordinator
        self._attr_unique_id = f"{entry.entry_id}_monthly_peak_kw"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="Local EMS",
            manufacturer="Local EMS",
            model="Peak Monitor 0.1",
        )
        self._tracker: MonthlyPeakTracker | None = None
        self._snapshot: dict = {}
        self._recovering = True
        self._pending: list[Sample] = []

    @property
    def native_value(self) -> float | None:
        return self._snapshot.get("peak_kw")

    @property
    def extra_state_attributes(self) -> dict:
        return {key: value for key, value in self._snapshot.items()
                if key != "peak_kw"}

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self._clear_advisory_snapshot)
        previous = await self.async_get_last_state()
        now = dt_util.utcnow()
        self._tracker = MonthlyPeakTracker(
            now, self.hass.config.time_zone, self.coordinator.source,
            previous.attributes.get("checkpoint") if previous else None,
        )
        self.async_on_remove(async_track_state_change_event(
            self.hass, [self.coordinator.source], self._on_changed
        ))
        self.async_on_remove(async_track_state_report_event(
            self.hass, [self.coordinator.source], self._on_reported
        ))
        self.async_on_remove(async_track_time_interval(
            self.hass, self._on_timer, timedelta(seconds=2)
        ))
        self._publish()
        task = self.hass.async_create_task(
            self._recover_history(now), "Local EMS monthly peak Recorder recovery"
        )
        self.async_on_remove(task.cancel)

    def _sample(self, state: State | None, timestamp: datetime) -> Sample:
        sample = self.coordinator._to_sample(state, timestamp)
        # Keep invalid observations visible to the monthly calculation; they
        # must not silently become zero or allow interpolation through a reset.
        return sample or Sample(timestamp.astimezone(UTC), float("nan"))

    def _receive(self, sample: Sample) -> None:
        if self._tracker is None:
            return
        if self._recovering:
            self._pending.append(sample)
            return
        self._tracker.feed(sample)
        self._tracker.advance(dt_util.utcnow())
        self._publish()

    async def _on_changed(self, event: Event[EventStateChangedData]) -> None:
        state = event.data.get("new_state")
        self._receive(self._sample(
            state, state.last_updated if state is not None else event.time_fired
        ))

    async def _on_reported(self, event: Event[EventStateReportedData]) -> None:
        self._receive(self._sample(event.data["new_state"], event.data["last_reported"]))

    async def _on_timer(self, _now: datetime) -> None:
        if self._tracker is not None and not self._recovering:
            self._tracker.advance(dt_util.utcnow())
            self._publish()

    def _clear_advisory_snapshot(self) -> None:
        self.coordinator.monthly_snapshot = {}

    def _publish(self) -> None:
        if self._tracker is None:
            return
        snapshot = self._tracker.snapshot(dt_util.utcnow())
        if self._recovering:
            snapshot["coverage"] = "reconstructing"
        if snapshot != self._snapshot:
            self._snapshot = snapshot
            self.coordinator.monthly_snapshot = snapshot
            self.async_write_ha_state()

    async def _recover_history(self, cutoff: datetime) -> None:
        """Replay available real Recorder observations without artificial start states."""
        tracker = self._tracker
        assert tracker is not None
        start = tracker.cursor - MAX_BOUNDARY_GAP - timedelta(seconds=1)
        try:
            while start < cutoff:
                end = min(start + HISTORY_CHUNK, cutoff)
                try:
                    recorded = await get_instance(self.hass).async_add_executor_job(
                        get_significant_states, self.hass, start, end,
                        [self.coordinator.source], None,
                        False,  # no synthetic state at query start
                        False,  # include all recorded state changes
                        False,  # full State objects
                        False,  # retain source unit attributes
                    )
                except Exception:
                    _LOGGER.exception("Cannot recover Local EMS monthly peak history")
                    break
                history = recorded.get(self.coordinator.source, [])
                for i, state in enumerate(history):
                    tracker.feed(self._sample(state, state.last_updated))
                    if i % 1000 == 999:
                        await asyncio.sleep(0)
                if end >= cutoff:
                    break
                # Overlap the next query by one second for exact edge timestamps.
                start = end - timedelta(seconds=1)
        except asyncio.CancelledError:
            raise
        except Exception:
            _LOGGER.exception("Cannot reconstruct Local EMS monthly peak")
        # No await between draining queued observations and enabling live mode.
        live = self.hass.states.get(self.coordinator.source)
        if live is not None:
            self._pending.append(self._sample(live, live.last_reported))
        for sample in sorted(self._pending, key=lambda s: s.timestamp):
            tracker.feed(sample)
        self._pending.clear()
        self._recovering = False
        tracker.advance(dt_util.utcnow())
        self._publish()
