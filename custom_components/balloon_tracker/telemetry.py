"""Pure Horus UDP parser and map feed store. No HA dependency."""
import json
import math
from collections import deque
from datetime import datetime, timezone
from .validation import valid_number
from .flight_history import FlightHistory, add_stats, MAP_AGE, append_archived_points

LIVE_AGE = 1800  # seconds since last received packet
MAX_AGE = MAP_AGE
TRACK_INTERVAL = 15
MAX_TRACK = 360
MAX_PAYLOADS = 100
MAX_PACKET = 32768

def number(value):
    if isinstance(value, bool):
        return None
    try:
        value = float(value)
        return value if math.isfinite(value) else None
    except (ValueError, TypeError, OverflowError):
        return None

def iso(ts):
    return datetime.fromtimestamp(ts, timezone.utc).isoformat()

FIELDS = {
    "altitude": ("Altitude", "m"), "snr": ("SNR", "dB"),
    "frequency": ("Frequency", "MHz"), "speed": ("Ground speed", "km/h"),
    "ascent_rate": ("Vertical speed", "m/s"), "batt_voltage": ("Battery", "V"),
    "sats": ("GNSS satellites", ""), "ext_temperature": ("External temperature", "°C"),
    "ext_humidity": ("External humidity", "%"), "ext_pressure": ("External pressure", "hPa"),
}

class Store:
    def __init__(self, history=None):
        self.history = history if history is not None else FlightHistory("horus")
        self.items = {}
        self.count = 0
        self.last = None

    def ingest(self, data, now):
        if len(data) > MAX_PACKET:
            return False
        try:
            p = json.loads(data)
        except (ValueError, UnicodeError, RecursionError):
            return False
        if not isinstance(p, dict) or p.get("type") != "PAYLOAD_SUMMARY":
            return False
        call = p.get("callsign")
        if not isinstance(call, str) or not call.strip() or len(call) > 100:
            return False
        call = call.strip()
        lat, lon, alt = (number(p.get(k)) for k in ("latitude", "longitude", "altitude"))
        if lat is None or lon is None or alt is None or not -90 <= lat <= 90 or not -180 <= lon <= 180 or (lat == lon == 0):
            return False
        if not -500 <= alt <= 100000:
            return False
        self.prune(now)
        if call not in self.items and len(self.items) >= MAX_PAYLOADS:
            del self.items[min(self.items, key=lambda k: self.items[k]["received"])]
        fields = {"altitude": alt}
        for key in FIELDS:
            if key == "altitude":
                continue
            v = valid_number(key,p.get(key))
            if v is None:
                continue
            fields[key] = v
        prev = self.items.get(call)
        track = prev["track"] if prev and now-prev["received"] < MAP_AGE else deque(maxlen=MAX_TRACK)
        coords = [lon, lat]
        if not track or (track[-1][1] != coords and now-track[-1][0] >= TRACK_INTERVAL):
            track.append((now, coords))
        self.items[call] = {"fields": fields, "received": now, "coords": coords, "track": track}
        used = {r.get("color") for r in self.history.records if r.get("identity") in self.items and r.get("identity") != call and now-r.get("last_ts",0) <= MAX_AGE}
        self.history.observe(call,now,coords,alt,fields.get("snr"),used=used)
        self.count += 1
        self.last = now
        return True

    def prune(self, now):
        self.items = {k:v for k,v in self.items.items() if now-v["received"] <= MAX_AGE}
        for v in self.items.values():
            while v["track"] and now-v["track"][0][0] > MAX_AGE:
                v["track"].popleft()

    def snapshot(self, now):
        self.prune(now)
        features, legend = [], []
        used = set()
        live = [k for k,p in self.items.items() if now-p["received"] <= LIVE_AGE]
        latest = max(live, key=lambda k:self.items[k]["received"], default=None)
        seen = set()
        for call, p in sorted(self.items.items()):
            fields = p["fields"]
            record = self.history.observe(call,p["received"],p["coords"],fields.get("altitude"),fields.get("snr"),used=used)
            color=record["color"]; used.add(color); legend.append({"color":color,"label":"HAM "+call})
            details = [{"label": FIELDS[k][0], "value": round(v, 3), "unit": FIELDS[k][1]} for k,v in fields.items()]
            props = {"name":call,"label":"HAM "+call,"kind":"air.balloon","updated":iso(p["received"]),"details":details,"color":color,"subtitle":"Local Horus reception","altitude_m":fields["altitude"]}
            if call not in live:
                props["subtitle"] += " • Last heard (archived)"
                props["opacity"] = 0.65
                details.append({"label":"Reception status","value":"Archived (not live)"})
            add_stats(props,record,self.history.home,p["coords"],fields.get("ascent_rate"))
            if "speed" in fields:
                props["speed_kmh"] = fields["speed"]
            point_id = "horus:" + call
            features.append({"type":"Feature","id":point_id,"geometry":{"type":"Point","coordinates":p["coords"]},"properties":props})
            seen.add(point_id)
            trail = [xy for _, xy in p["track"]]
            if trail and trail[-1] != p["coords"]:
                trail = (trail + [p["coords"]])[-MAX_TRACK:]
            if len(trail) >= 2:
                features.append({"type":"Feature","id":point_id+":trail","geometry":{"type":"LineString","coordinates":trail},"properties":{"name":call+" trail","kind":"air.balloon","point":point_id,"color":color}})
        append_archived_points(self.history, now, features, legend, seen, "horus:", "HAM ")
        return {"history":self.history.summary(now),"active":len(live),"visible_count":len(legend),"total":self.count,"last_packet":iso(self.last) if self.last is not None else None,"latest_callsign":latest,"latest":self.items[latest]["fields"].copy() if latest else {},"map":{"map_feed_version":1,"feed_type":"air","attribution":"local Horus reception","active_count":len(live),"geojson":{"type":"FeatureCollection","features":features},"updated":iso(now),"legend":legend}}
