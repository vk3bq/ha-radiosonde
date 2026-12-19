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
from .feed import convert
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

    def snapshot():
        now = time.time()
        result = convert(push.merge(archive, now), now, history)
        result["tasks"] = tasks
        result["transport"] = ("HTTP" if not station else
            "MQTT + HTTP" if push.last_received and now - push.last_received < 60
            else "HTTP (MQTT listening)")
        return result

    async def update():
        nonlocal archive, tasks
        try:
            archive, tasks = await fetch(session, base)
            result = snapshot()
            await store.save()
            return result
        except Exception as exc:
            raise UpdateFailed(f"Auto-RX read failed: {type(exc).__name__}") from exc

    coordinator = DataUpdateCoordinator(hass, _LOGGER, name="Auto-RX", update_method=update,
        update_interval=timedelta(seconds=15), config_entry=entry)

    @callback
    def flush(_):
        nonlocal pending
        pending = None
        if coordinator.last_update_success:
            # async_set_updated_data would reset the HTTP timer on every packet.
            coordinator.data = snapshot()
            coordinator.async_update_listeners()

    @callback
    def receive(msg):
        nonlocal pending
        if push.receive(station, msg.topic, msg.payload, msg.retain, time.time()) and pending is None:
            pending = async_call_later(hass, 3, flush)

    @callback
    def stop():
        if pending:
            pending()

    async def subscribe():
        nonlocal station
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
