"""Local balloon reception integration."""

async def async_setup_entry(hass, entry):
    from . import autorx_runtime, horus_runtime
    return await (autorx_runtime if entry.data["source"] == "autorx" else horus_runtime).async_setup_entry(hass, entry)

async def async_unload_entry(hass, entry):
    from . import autorx_runtime, horus_runtime
    return await (autorx_runtime if entry.data["source"] == "autorx" else horus_runtime).async_unload_entry(hass, entry)
