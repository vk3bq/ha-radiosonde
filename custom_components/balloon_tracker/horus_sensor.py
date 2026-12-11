from datetime import datetime
from homeassistant.components.sensor import SensorEntity, SensorDeviceClass
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.helpers.device_registry import DeviceInfo
from .const import DOMAIN

SENSORS = [
    ("active", "Balloon map", None), ("live_count", "Live balloons", None), ("total", "Packets since integration load", None),
    ("last_packet", "Last packet", None), ("latest_callsign", "Latest callsign", None),
    ("altitude", "Altitude", "m"), ("snr", "SNR", "dB"), ("frequency", "Frequency", "MHz"),
    ("speed", "Ground speed", "km/h"), ("ascent_rate", "Vertical speed", "m/s"),
    ("batt_voltage", "Battery voltage", "V"), ("sats", "GNSS satellites", None),
    ("ext_temperature", "External temperature", "°C"), ("ext_humidity", "External humidity", "%"),
    ("ext_pressure", "External pressure", "hPa"), ("history", "Flight archive", None),
]

async def async_setup_entry(hass, entry, async_add_entities):
    coordinator, _ = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([HorusSensor(coordinator, entry, *spec) for spec in SENSORS])

class HorusSensor(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True
    _unrecorded_attributes = frozenset({"geojson", "updated", "legend", "map_feed_version", "feed_type", "attribution", "flights", "list", "active_count"})

    def __init__(self, coordinator, entry, key, name, unit):
        super().__init__(coordinator)
        self.key = key
        self._attr_name = name
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_native_unit_of_measurement = unit
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.entry_id)}, name="Horus", manufacturer="VK3BQ (unofficial integration)", model="Horus UDP summary receiver")
        if key == "last_packet":
            self._attr_device_class = SensorDeviceClass.TIMESTAMP
        if key == "active":
            self._attr_icon = "mdi:balloon"

    @property
    def native_value(self):
        data = self.coordinator.data
        if self.key == "history":
            return len(data["history"])
        if self.key == "last_packet":
            return datetime.fromisoformat(data["last_packet"]) if data["last_packet"] else None
        if self.key == "active":
            return data["visible_count"]
        if self.key == "live_count":
            return data["active"]
        if self.key in ("total", "latest_callsign"):
            return data[self.key]
        return data["latest"].get(self.key)

    @property
    def extra_state_attributes(self):
        if self.key == "history":
            return {"flights":self.coordinator.data["history"]}
        return self.coordinator.data["map"] if self.key == "active" else None
