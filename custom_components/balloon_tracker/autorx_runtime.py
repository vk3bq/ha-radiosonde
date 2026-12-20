"""Poll receiver status independently of optional MQTT map updates."""
from datetime import timedelta
import logging
import time

import aiohttp
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import fetch
from .autorx_mqtt import PushFeed
from .const import DOMAIN
from .feed import convert, prepare_archive
from .quality import observe_frame
from homeassistant.util import dt as dt_util
from datetime import datetime
from .persistence import Archive

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass, entry):
    session = async_get_clientsession(hass)
    base = entry.data["url"]
    store = Archive(hass, entry, "weather")
    history = await store.load()
    push = PushFeed()
    archive, tasks = {}, {}
    station = None
    pending = None

    last_map = None
    broker_state = None
    broker_reconnects = 0
    connected = None

    def snapshot():
        nonlocal last_map, broker_state, broker_reconnects
        now = time.time()
        result = convert(push.merge(archive, now), now, history)
        if last_map and now-last_map[0] < 9 and last_map[1]["legend"] == result["attributes"]["legend"] and last_map[1]["active_count"] == len(result["active"]):
            result["attributes"] = last_map[1]
        else:
            last_map = (now, result["attributes"])
        for row in result["history"]:
            for field in ("first_received", "last_received", "probable_burst_utc"):
                if row.get(field):
                    row[field.removesuffix("_utc")+"_local"] = dt_util.as_local(datetime.fromisoformat(row[field])).isoformat(timespec="seconds")
        result["quality"] = push.quality.snapshot(now, bool(station), bool(result["active"]))
        if connected:
            state = connected(hass)
            if broker_state is False and state is True:
                broker_reconnects += 1
            broker_state = state
        result["quality"].update(broker_connected=broker_state, observed_reconnects=broker_reconnects)
        result["tasks"] = tasks
        result["transport"] = ("HTTP" if not station else
            "MQTT + HTTP" if push.last_received and now - push.last_received < 60
            else "HTTP (MQTT listening)")
        if push.quality.http is None:
            result["transport"] = "MQTT (HTTP unavailable)"
        return result

    async def update():
        nonlocal archive, tasks
        try:
            raw, current = await fetch(session, base)
            archive = await hass.async_add_executor_job(prepare_archive, raw, history.home)
            tasks = current
            push.quality.http = time.time()
        except Exception as exc:
            push.quality.http = None
            if push.last_received and time.time() - push.last_received < 60:
                tasks = {}
                result = snapshot()
                await store.save()
                return result
            raise UpdateFailed(f"Auto-RX read failed: {type(exc).__name__}") from exc
        result = snapshot()
        await store.save()
        return result

    coordinator = DataUpdateCoordinator(hass, _LOGGER, name="Auto-RX", update_method=update,
        update_interval=timedelta(seconds=15), config_entry=entry)

    @callback
    def flush(_):
        nonlocal pending
        pending = None
        if push.last_received:
            # async_set_updated_data would reset the HTTP timer on every packet.
            data = snapshot()
            if coordinator.last_update_success:
                coordinator.data = data
                coordinator.async_update_listeners()
            else:
                coordinator.async_set_updated_data(data)

    @callback
    def receive(msg):
        nonlocal pending
        now = time.time()
        if not push.receive(station, msg.topic, msg.payload, msg.retain, now):
            return
        serial = msg.topic.split("/")[-1]
        packet = push.latest[serial]
        t = packet["latest_telem"]
        aliases = [s for s in archive if s.endswith("-" + serial)]
        key = aliases[0] if serial not in archive and len(aliases) == 1 else serial
        record = history.observe(key, packet["timestamp"], [t["lon"], t["lat"]], t["alt"], t.get("snr"))
        if t.get("type", "").startswith("RS41"):
            observe_frame(record, t["frame"])
            history.dirty = True
        if pending is None:
            pending = async_call_later(hass, 3, flush)

    @callback
    def stop():
        if pending:
            pending()

    async def subscribe():
        nonlocal station, connected
        if "mqtt" not in hass.config.components:
            return
        from homeassistant.components import mqtt
        async with session.get(base + "/get_config", timeout=aiohttp.ClientTimeout(total=5),
                               allow_redirects=False) as response:
            if response.status != 200:
                return
            config = await response.json(content_type=None)
        name = config.get("habitat_uploader_callsign")
        if not config.get("mqtt_enabled") or not isinstance(name, str) or name.strip().upper() in ("", "CHANGEME"):
            return
        unsubscribe = await mqtt.async_subscribe(hass, "sonde/+", receive)
        entry.async_on_unload(unsubscribe)
        entry.async_on_unload(stop)
        station = name
        connected = getattr(mqtt, "is_connected", None)
        coordinator.data["transport"] = "HTTP (MQTT listening)"

    try:
        await coordinator.async_config_entry_first_refresh()
        try:
            await subscribe()
        except Exception as exc:
            _LOGGER.warning("Auto-RX MQTT unavailable (%s), continuing HTTP polling", type(exc).__name__)
        hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
        coordinator.flight_archive = store
        await hass.config_entries.async_forward_entry_setups(entry, ["sensor"])
    except Exception:
        hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
        await store.close()
        raise
    return True


async def async_unload_entry(hass, entry):
    ok = await hass.config_entries.async_unload_platforms(entry, ["sensor"])
    if ok:
        coordinator = hass.data[DOMAIN].pop(entry.entry_id, None)
        if coordinator is not None:
            await coordinator.flight_archive.close()
    return ok
