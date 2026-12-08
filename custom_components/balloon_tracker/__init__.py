"""Local airborne reception integration."""

async def async_setup_entry(hass, entry):
    from . import autorx_runtime, horus_runtime, adsb_runtime, combined_runtime
    runtimes = {"autorx": autorx_runtime, "horus": horus_runtime, "adsb": adsb_runtime, "combined": combined_runtime}
    return await runtimes[entry.data["source"]].async_setup_entry(hass, entry)

async def async_unload_entry(hass, entry):
    from . import autorx_runtime, horus_runtime, adsb_runtime, combined_runtime
    runtimes = {"autorx": autorx_runtime, "horus": horus_runtime, "adsb": adsb_runtime, "combined": combined_runtime}
    return await runtimes[entry.data["source"]].async_unload_entry(hass, entry)
