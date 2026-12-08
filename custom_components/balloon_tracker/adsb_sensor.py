"""Aircraft count and Map Feed v1 attributes."""
from homeassistant.components.sensor import SensorEntity
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from .const import DOMAIN


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([AircraftMap(hass.data[DOMAIN][entry.entry_id], entry)])


class AircraftMap(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True
    _attr_name = "Aircraft map"
    _attr_icon = "mdi:airplane"
    _unrecorded_attributes = frozenset({"geojson", "updated", "legend", "map_feed_version",
                                        "feed_type", "attribution", "list"})

    def __init__(self, coordinator, entry):
        super().__init__(coordinator)
        self._attr_unique_id = entry.entry_id + "_aircraft_map"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.entry_id)},
                                            name="Local ADS-B", manufacturer="VK3BQ (unofficial integration)",
                                            model="readsb/dump1090")

    @property
    def native_value(self):
        return self.coordinator.data["count"]

    @property
    def extra_state_attributes(self):
        return self.coordinator.data["attributes"]
