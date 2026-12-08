"""Store reception summaries without changing existing config entries."""
import time
import logging
from homeassistant.helpers.storage import Store
from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from .const import DOMAIN
from .flight_history import FlightHistory

_LOGGER=logging.getLogger(__name__)

class Archive:
    def __init__(self,hass,entry,kind):
        self.hass=hass
        self.store=Store(hass,1,f"{DOMAIN}.{entry.entry_id}.flights")
        self.kind=kind
        self.history=None
        self.last_save=0
        self.unsubscribe=None

    async def load(self):
        data=await self.store.async_load() or {}
        self.history=FlightHistory(self.kind,(self.hass.config.latitude,self.hass.config.longitude),data.get('records',[]))
        async def stop(event):
            await self.save(force=True)
        self.unsubscribe=self.hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP,stop)
        return self.history

    async def save(self,force=False):
        if not self.history or not self.history.dirty or (not force and time.monotonic()-self.last_save<60):
            return
        self.history.prune(time.time())
        self.history.dirty=False
        try:
            await self.store.async_save(self.history.serialise())
        except Exception:
            self.history.dirty=True
            _LOGGER.exception('Could not save balloon history')
        else:
            self.last_save=time.monotonic()

    async def close(self):
        if self.unsubscribe:
            self.unsubscribe()
            self.unsubscribe=None
        await self.save(force=True)
