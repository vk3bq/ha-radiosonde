"""Single combined map feed for native tables or Map Feed Card."""
from homeassistant.components.sensor import SensorEntity
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from .const import DOMAIN


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([CombinedMap(hass.data[DOMAIN][entry.entry_id], entry)])


class CombinedMap(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True
    _attr_name = "Combined map"
    _attr_icon = "mdi:map-marker-multiple"
    _unrecorded_attributes = frozenset({"geojson", "updated", "legend", "map_feed_version",
        "feed_type", "attribution", "list", "source_entities", "balloon_tracker_combined"})

    def __init__(self, coordinator, entry):
        super().__init__(coordinator)
        self._attr_unique_id = entry.entry_id + "_combined_map"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.entry_id)}, name="Balloon Tracker",
            manufacturer="VK3BQ (unofficial integration)", model="Combined map")

    @property
    def native_value(self):
        return self.coordinator.data["count"]

    @property
    def extra_state_attributes(self):
        return self.coordinator.data["attributes"]
