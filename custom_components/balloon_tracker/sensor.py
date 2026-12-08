from . import autorx_sensor, horus_sensor, adsb_sensor, combined_sensor

async def async_setup_entry(hass, entry, async_add_entities):
    platforms = {"autorx": autorx_sensor, "horus": horus_sensor, "adsb": adsb_sensor, "combined": combined_sensor}
    await platforms[entry.data["source"]].async_setup_entry(hass, entry, async_add_entities)
