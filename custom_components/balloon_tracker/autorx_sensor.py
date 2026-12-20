from homeassistant.components.sensor import SensorEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.helpers.device_registry import DeviceInfo
from .const import DOMAIN
from .validation import valid_number

async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id]
    specs = [('map','Radiosonde map',None,None),('active_count','Live sondes',None,None),('task','Receiver task',None,None),('decoders','Active decoders',None,None),('latest','Latest sonde',None,None),('alt','Latest altitude','m','alt'),('temp','Latest temperature','°C','temp'),('humidity','Latest humidity','%','humidity'),('pressure','Latest pressure','hPa','pressure'),('snr','Latest SNR','dB','snr'),('vel_v','Latest vertical speed','m/s','vel_v'),('freq','Latest frequency',None,'freq'),('history','Flight archive',None,None)]
    specs.append(("transport", "Telemetry source", None, None))
    specs.extend([
        ("http_status", "HTTP health", None, None),
        ("mqtt_status", "MQTT telemetry health", None, None),
        ("mqtt_rate", "MQTT accepted per minute", None, None),
        ("mqtt_age", "MQTT last frame age", "s", None),
        ("latency_ms", "MQTT last delivery delay", "ms", None),
    ])
    async_add_entities([AutoRXSensor(coordinator,entry,*s) for s in specs])

class AutoRXSensor(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True
    _unrecorded_attributes = frozenset({"geojson","updated","legend","map_feed_version","feed_type","attribution","list","flights","active_count"})
    def __init__(self, coordinator, entry, key, name, unit, field):
        super().__init__(coordinator)
        self.key, self.field = key, field
        self._attr_name = name
        self._attr_unique_id = f'{entry.entry_id}_{key}'
        self._attr_native_unit_of_measurement = unit
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN,entry.entry_id)},name='Auto-RX',manufacturer='VK3BQ (unofficial integration)',model='Radiosonde Auto-RX')
        if key in ('alt','temp','humidity','pressure','snr','vel_v'):
            # Latest values may represent different payloads; not a fixed measurement series.
            pass
    @property
    def native_value(self):
        d = self.coordinator.data
        if self.key in d["quality"]: return d["quality"][self.key]
        if self.key in ("task", "decoders") and d["quality"]["http_status"] != "ok": return None
        if self.key == "transport": return d["transport"]
        if self.key == 'map': return d['count']
        if self.key == 'active_count': return len(d['active'])
        if self.key == 'history': return len(d['history'])
        if self.key == 'task':
            return ('; '.join(str(v.get('task','Unknown')) for v in d['tasks'].values() if isinstance(v,dict)) or 'No SDR tasks')[:250]
        if self.key == 'decoders': return sum(1 for v in d['tasks'].values() if isinstance(v,dict) and str(v.get('task','')).startswith('Decoding'))
        if not d['active']: return None
        _, serial, t = d['active'][0]
        if self.key == 'latest': return serial
        if self.key == 'freq': return t.get('freq') if isinstance(t.get('freq'),str) else None
        n = valid_number(self.field,t.get(self.field))
        if n is None: return None
        return round(n,2)
    @property
    def extra_state_attributes(self):
        if self.key == "mqtt_status":
            return {k: v for k, v in self.coordinator.data["quality"].items()
                    if k in ("duplicates", "reordered", "accepted", "fallback_events", "feed_resumptions", "broker_connected", "observed_reconnects")}
        if self.key == 'history': return {'flights':self.coordinator.data['history']}
        return self.coordinator.data['attributes'] if self.key == 'map' else None
    @property
    def available(self):
        return super().available
