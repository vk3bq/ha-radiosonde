"""Conservative plausibility limits; missing fields never invalidate a position."""
import math

LIMITS = {
    "alt": (-500, 100000), "altitude": (-500, 100000),
    "temp": (-120, 100), "ext_temperature": (-120, 100),
    "humidity": (0, 100), "ext_humidity": (0, 100),
    "pressure": (0, 1200), "ext_pressure": (0, 1200),
    "snr": (-100, 100), "vel_v": (-300, 300),
    "ascent_rate": (-300, 300), "vel_h": (0, 300),
    "speed": (0, 1080), "heading": (0, 360),
    "frequency": (0, 100000), "batt_voltage": (0, 100),
    "sats": (0, 255),
}

def valid_number(key, value):
    if isinstance(value, bool):
        return None
    try:
        n = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if not math.isfinite(n):
        return None
    lo, hi = LIMITS[key]
    if not lo <= n <= hi:
        return None
    if key in ("pressure", "ext_pressure", "frequency") and n == 0:
        return None
    return n
