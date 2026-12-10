# SPDX-License-Identifier: GPL-3.0-or-later
"""Isolated Home Assistant Core smoke test; run twice against a disposable config."""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
import logging
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace

from homeassistant import bootstrap, loader
from homeassistant.components.recorder import get_instance
from homeassistant.const import __version__ as HA_VERSION
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.restore_state import RestoreStateData
from homeassistant.util import dt as real_dt

ZONE = "Europe/Vienna"
SOURCE = "sensor.local_ems_fixture_import"
DOMAIN = "local_ems"
QUARTER = timedelta(minutes=15)
ATTRS = {
    "unit_of_measurement": "kWh",
    "device_class": "energy",
    "state_class": "total_increasing",
}


async def wait_for(hass, entity_id, predicate, description):
    for _ in range(240):
        state = hass.states.get(entity_id)
        if state is not None and predicate(state):
            print(f"{description}: {state.state}, "
                  f"valid={state.attributes.get('valid_quarters')}, "
                  f"missing={state.attributes.get('missing_quarters')}, "
                  f"coverage={state.attributes.get('coverage')}", flush=True)
            return state
        await asyncio.sleep(0.125)
    raise AssertionError(f"{description}: unexpected state {hass.states.get(entity_id)}")


def matches(value, valid, missing):
    def predicate(state):
        attrs = state.attributes
        try:
            return (float(state.state) == value
                    and attrs.get("valid_quarters") == valid
                    and attrs.get("missing_quarters") == missing
                    and attrs.get("coverage") != "reconstructing")
        except ValueError:
            return False
    return predicate


async def run(config_dir: str, stage: str) -> None:
    assert HA_VERSION == "2026.12.1", HA_VERSION
    assert stage in {"seed", "restore"}
    legacy_upgrade = os.environ.get("EMS_LEGACY_UPGRADE") == "1"
    sys.path.insert(0, config_dir)
    from custom_components.local_ems import monthly_sensor, coordinator
    from custom_components.local_ems.peak import month_start_utc

    # Use completed historical local months so no sample has a future timestamp
    # even if CI runs immediately after a real month boundary.
    real_now = real_dt.utcnow()
    anchor = Path(config_dir) / "fixture-start.txt"
    if stage == "seed":
        current_month = month_start_utc(real_now, ZONE)
        previous_month = month_start_utc(current_month - timedelta(seconds=1), ZONE)
        start = month_start_utc(previous_month - timedelta(seconds=1), ZONE)
        anchor.write_text(start.isoformat(), encoding="utf-8")
    else:
        start = datetime.fromisoformat(anchor.read_text(encoding="utf-8"))
    clock = {"now": start + (2 if stage == "seed" else 5) * QUARTER}
    # Inject only the Local EMS module clocks. Home Assistant, Recorder,
    # events, options flow, entity registry and RestoreSensor use real APIs.
    monthly_sensor.dt_util = SimpleNamespace(utcnow=lambda: clock["now"])
    coordinator.dt_util = SimpleNamespace(utcnow=lambda: clock["now"])

    hass = HomeAssistant(config_dir)
    loader.async_setup(hass)
    hass.config.skip_pip = True
    config = {
        "homeassistant": {
            "name": "Local EMS synthetic fixture",
            "time_zone": ZONE,
            "latitude": 46.6,
            "longitude": 13.8,
            "elevation": 500,
            "unit_system": "metric",
        },
        "recorder": {"auto_purge": False, "commit_interval": 0},
        "sensor": {},
        "http": {"server_host": "127.0.0.1"},
    }

    async def record(when, value):
        clock["now"] = when
        hass.states.async_set(SOURCE, str(value), ATTRS, timestamp=when.timestamp())
        await hass.async_block_till_done()
        await get_instance(hass).async_block_till_done()

    def entity_id(entry):
        found = er.async_get(hass).async_get_entity_id(
            "sensor", DOMAIN, f"{entry.entry_id}_monthly_peak_kw"
        )
        assert found, "Monthly peak entity was not registered"
        return found

    def target_entity(entry):
        found = er.async_get(hass).async_get_entity_id(
            "sensor", DOMAIN, f"{entry.entry_id}_economic_target_kw"
        )
        assert found, "Economic demand target was not registered"
        return found

    def target_matches(value, reason):
        def predicate(state):
            try:
                return (float(state.state) == value
                        and state.attributes["reason"] == reason
                        and state.attributes["control_mode"] == "advisory_only")
            except (ValueError, KeyError):
                return False
        return predicate

    try:
        assert await bootstrap.async_from_config_dict(config, hass) is hass
        await hass.async_start()
        await get_instance(hass).async_block_till_done()
        if stage == "seed":
            await record(start, 100)
            await record(start + QUARTER, 102.8)
            await record(start + 2 * QUARTER, 103.8)

            # Exercise the actual config flow and platform registration.
            result = await hass.config_entries.flow.async_init(
                DOMAIN, context={"source": "user"}
            )
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"],
                {"source": SOURCE, "limit_kw": 25.0,
                 "warning_kw": 20.0, "stale_seconds": 180},
            )
            assert result["type"] == "create_entry", result["type"]
            entry = result["result"]
            eid = entity_id(entry)
            assert eid == "sensor.local_ems_monthly_peak_demand", eid
            state = await wait_for(hass, eid, matches(11.2, 2, 0), "Recorder reconstruction")
            assert state.attributes["unit_of_measurement"] == "kW"
            assert state.attributes["device_class"] == "power"
            assert state.attributes["state_class"] == "measurement"
            assert state.attributes["peak_quarter_start"] == start.isoformat()
            assert state.attributes["coverage"] == "complete"

            tid = target_entity(entry)
            await wait_for(hass, tid,
                           lambda s: s.state == "unknown" and s.attributes.get("reason") == "disabled",
                           "Economic target disabled by default")
            options = await hass.config_entries.options.async_init(entry.entry_id)
            assert options["type"] == "menu"
            options = await hass.config_entries.options.async_configure(
                options["flow_id"], {"next_step_id": "economic_target"}
            )
            assert options["type"] == "form" and options["step_id"] == "economic_target"
            options = await hass.config_entries.options.async_configure(
                options["flow_id"], {"economic_target_enabled": True, "economic_base_kw": 3.0}
            )
            assert options["type"] == "create_entry"
            await wait_for(hass, tid, target_matches(11.2, "observed_peak"),
                           "Economic target reuses exact completed peak")
            assert entry.options["limit_kw"] == 25.0 and entry.options["warning_kw"] == 20.0

            await record(start + 2 * QUARTER + timedelta(minutes=1), 105)
            await wait_for(hass, eid, matches(11.2, 2, 0), "Partial quarter ignored")
            await wait_for(hass, tid, target_matches(11.2, "observed_peak"),
                           "Partial quarter cannot increase economic target")
            await record(start + 3 * QUARTER, 107.8)
            await wait_for(hass, eid, matches(16, 3, 0), "New completed-quarter maximum")
            await wait_for(hass, tid, target_matches(16, "observed_peak"),
                           "New completed peak raises economic target")

            # An unchanged HA state emits state_reported, not state_changed.
            await record(start + 4 * QUARTER, 107.8)
            await wait_for(hass, eid, matches(16, 4, 0), "Unchanged counter heartbeat")
            await record(start + 4 * QUARTER + timedelta(minutes=5), "unavailable")
            await record(start + 5 * QUARTER, 108.8)
            state = await wait_for(hass, eid, matches(16, 4, 1), "Invalid quarter rejected")
            assert state.attributes["coverage"] == "partial"
            await wait_for(hass, tid, target_matches(16, "observed_peak_incomplete_coverage"),
                           "Known exact peak remains a lower bound with missing interval")

            assert await hass.config_entries.async_reload(entry.entry_id)
            assert entity_id(entry) == eid and target_entity(entry) == tid
            state = await wait_for(hass, eid, matches(16, 4, 1), "Config-entry reload")
            await wait_for(hass, tid, target_matches(16, "observed_peak_incomplete_coverage"),
                           "Economic target preserved on reload")
            assert state.attributes["checkpoint"]["cursor"] == (start + 5 * QUARTER).isoformat()
            entities = sorted((item.entity_id, item.unique_id) for item in
                              er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id))
            (Path(config_dir) / "fixture-identity.json").write_text(json.dumps({
                "entry_id": entry.entry_id, "data": dict(entry.data),
                "options": dict(entry.options), "entities": entities,
                "monthly_entity": eid,
            }), encoding="utf-8")
            await RestoreStateData.async_save_persistent_states(hass)
            print("SEED PASSED: actual HA events, Recorder recovery and reload", flush=True)
        else:
            entries = hass.config_entries.async_entries(DOMAIN)
            assert len(entries) == 1
            entry = entries[0]
            eid = entity_id(entry)
            tid = target_entity(entry)
            identity = json.loads((Path(config_dir) / "fixture-identity.json").read_text(encoding="utf-8"))
            assert entry.entry_id == identity["entry_id"]
            assert dict(entry.data) == identity["data"] and dict(entry.options) == identity["options"]
            assert eid == identity["monthly_entity"]
            entities = sorted([item.entity_id, item.unique_id] for item in
                              er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id))
            expected = identity["entities"]
            if legacy_upgrade:
                expected = sorted(expected + [[tid, f"{entry.entry_id}_economic_target_kw"]])
                await wait_for(hass, tid,
                               lambda s: s.state == "unknown" and s.attributes.get("reason") == "disabled",
                               "New advisory sensor disabled after b8 upgrade")
            assert entities == expected, (entities, expected)
            print("PASS: existing entry, options, entity and unique IDs preserved", flush=True)
            state = await wait_for(hass, eid, matches(16, 4, 1), "New HA process restored peak")
            assert state.attributes["coverage"] == "partial"
            assert state.attributes["peak_quarter_start"] == (start + 2 * QUARTER).isoformat()
            if legacy_upgrade:
                options = await hass.config_entries.options.async_init(entry.entry_id)
                assert options["type"] == "menu"
                options = await hass.config_entries.options.async_configure(
                    options["flow_id"], {"next_step_id": "economic_target"}
                )
                assert options["type"] == "form" and options["step_id"] == "economic_target"
                options = await hass.config_entries.options.async_configure(
                    options["flow_id"], {"economic_target_enabled": True, "economic_base_kw": 3.0}
                )
                assert options["type"] == "create_entry"
            await wait_for(hass, tid, target_matches(16, "observed_peak_incomplete_coverage"),
                           "Economic target reconstructed in fresh HA process")

            await record(start + 5 * QUARTER, 108.8)
            await record(start + 6 * QUARTER, 113.8)
            await wait_for(hass, eid, matches(20, 5, 1), "Live continuation after restart")

            # Move to the following calendar month, recording a real boundary.
            next_month = month_start_utc(start + timedelta(days=32), ZONE)
            await record(next_month, 200)
            state = await wait_for(
                hass, eid,
                lambda s: s.state == "unknown"
                and s.attributes.get("month") == next_month.astimezone(
                    real_dt.get_time_zone(ZONE)
                ).strftime("%Y-%m"),
                "Monthly reset",
            )
            assert state.attributes["previous_month"]["peak_kw"] == 20
            await wait_for(hass, tid,
                           lambda s: s.state == "3.0" and s.attributes.get("reason") in
                           ("no_completed_peak", "month_or_source_unavailable"),
                           "New month resets economic target to base")
            await record(next_month + QUARTER, 201)
            state = await wait_for(hass, eid, matches(4, 1, 0), "First new-month quarter")
            assert state.attributes["previous_month"]["peak_kw"] == 20
            await wait_for(hass, tid, target_matches(4, "observed_peak"),
                           "New month exact quarter raises target")
            print("RESTORE PASSED: actual HA process restart, continuation and month rollover",
                  flush=True)
    finally:
        await hass.async_stop(force=True)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(asyncio.wait_for(run(sys.argv[1], sys.argv[2]), timeout=180))
