from datetime import timedelta
import time
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from .const import DOMAIN
from .api import fetch
from .feed import convert
from .persistence import Archive
import logging

_LOGGER = logging.getLogger(__name__)

async def async_setup_entry(hass, entry):
    session = async_get_clientsession(hass)
    archive_store=Archive(hass,entry,"weather")
    history=await archive_store.load()
    async def update():
        try:
            archive, tasks = await fetch(session, entry.data['url'])
            result = convert(archive, time.time(), history)
            await archive_store.save()
            result['tasks'] = tasks
            return result
        except Exception as exc:
            raise UpdateFailed(f'Auto-RX read failed: {type(exc).__name__}') from exc
    coordinator = DataUpdateCoordinator(hass, _LOGGER, name='Auto-RX', update_method=update, update_interval=timedelta(seconds=15), config_entry=entry)
    try:
        await coordinator.async_config_entry_first_refresh()
        hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
        await hass.config_entries.async_forward_entry_setups(entry, ['sensor'])
    except Exception:
        hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
        await archive_store.close()
        raise
    coordinator.flight_archive=archive_store
    return True

async def async_unload_entry(hass, entry):
    ok = await hass.config_entries.async_unload_platforms(entry, ['sensor'])
    if ok:
        coordinator=hass.data[DOMAIN].pop(entry.entry_id, None)
        if coordinator is not None: await coordinator.flight_archive.close()
    return ok
