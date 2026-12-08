"""Independent ADS-B polling coordinator."""
from datetime import timedelta
import logging
import time
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from .adsb import AircraftFeed
from .adsb_api import fetch_aircraft
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass, entry):
    feed = AircraftFeed((hass.config.latitude, hass.config.longitude))
    session = async_get_clientsession(hass)

    async def update():
        try:
            data = await fetch_aircraft(session, entry.data["url"])
            return feed.convert(data, time.time())
        except Exception as exc:
            raise UpdateFailed("ADS-B receiver update failed: " + type(exc).__name__) from exc

    coordinator = DataUpdateCoordinator(hass, _LOGGER, name="Local ADS-B",
                                        update_method=update, update_interval=timedelta(seconds=10),
                                        config_entry=entry)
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
