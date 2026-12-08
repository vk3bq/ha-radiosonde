"""Listen to Horus PAYLOAD_SUMMARY UDP broadcasts; never transmit packets."""
import asyncio
import logging
import time
from datetime import timedelta
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from .const import DOMAIN
from .telemetry import Store
from .persistence import Archive

_LOGGER = logging.getLogger(__name__)
PLATFORMS = ["sensor"]

class Receiver(asyncio.DatagramProtocol):
    def __init__(self, host, store):
        self.host = host
        self.store = store

    def datagram_received(self, data, addr):
        if addr[0] == self.host:
            self.store.ingest(data, time.time())

async def async_setup_entry(hass, entry):
    archive=Archive(hass,entry,"horus")
    store = Store(await archive.load())
    try:
        transport, _ = await asyncio.get_running_loop().create_datagram_endpoint(
            lambda: Receiver(entry.data["host"], store),
            local_addr=("0.0.0.0", entry.data["port"]), family=2,
        )
    except OSError as exc:
        await archive.close()
        raise ConfigEntryNotReady(f"Cannot bind Horus UDP port: {exc}") from exc

    async def refresh():
        result=store.snapshot(time.time())
        await archive.save()
        return result

    coordinator = DataUpdateCoordinator(hass, _LOGGER, name=DOMAIN,
        update_interval=timedelta(seconds=15), update_method=refresh, config_entry=entry)
    coordinator.flight_archive=archive
    coordinator.async_set_updated_data(store.snapshot(time.time()))
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = (coordinator, transport)
    try:
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    except Exception:
        transport.close()
        await archive.close()
        hass.data[DOMAIN].pop(entry.entry_id, None)
        raise
    return True

async def async_unload_entry(hass, entry):
    if await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        coordinator, transport = hass.data[DOMAIN].pop(entry.entry_id)
        transport.close()
        await coordinator.flight_archive.close()
        return True
    return False
