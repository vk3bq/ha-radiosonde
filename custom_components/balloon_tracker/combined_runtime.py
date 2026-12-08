"""Read existing HA entities only. No external requests or dependencies."""
from datetime import timedelta
import logging
import time
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from .combined import combine
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass, entry):
    async def update():
        feeds = [(state.entity_id, state.attributes)
                 for state in hass.states.async_all("sensor")
                 if state.state not in ("unknown", "unavailable")
                 and state.attributes.get("map_feed_version") == 1]
        return combine(feeds, time.time(), entry.data.get("include_aircraft", False))

    coordinator = DataUpdateCoordinator(hass, _LOGGER, name="Combined airborne map",
        config_entry=entry, update_method=update, update_interval=timedelta(seconds=10))
    await coordinator.async_config_entry_first_refresh()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    try:
        await hass.config_entries.async_forward_entry_setups(entry, ["sensor"])
    except Exception:
        hass.data[DOMAIN].pop(entry.entry_id, None)
        raise
    return True


async def async_unload_entry(hass, entry):
    ok = await hass.config_entries.async_unload_platforms(entry, ["sensor"])
    if ok:
        hass.data[DOMAIN].pop(entry.entry_id, None)
    return ok
