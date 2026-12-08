from . import autorx_sensor, horus_sensor

async def async_setup_entry(hass, entry, async_add_entities):
    await (autorx_sensor if entry.data["source"] == "autorx" else horus_sensor).async_setup_entry(hass, entry, async_add_entities)
