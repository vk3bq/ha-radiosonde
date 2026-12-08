"""Local readsb/dump1090 aircraft.json adapter. No HA dependency."""
from collections import deque
import math
import re
from urllib.parse import urlsplit, urlunsplit

from .feed import iso, position
from .flight_history import range_km

MAX_AGE = 60
MAX_TRACK_AGE = 900
MAX_AIRCRAFT = 300
MAX_POINTS = 120
PATHS = ("/tar1090/data/aircraft.json", "/data/aircraft.json",
         "/dump1090-fa/data/aircraft.json", "/dump1090/data/aircraft.json",
         "/readsb/data/aircraft.json", "/aircraft.json")


def endpoint_candidates(url):
    """Probe only known paths on the explicitly configured receiver."""
    p = urlsplit(url.strip())
    if (p.scheme not in ("http", "https") or not p.hostname or p.username
            or p.password or p.query or p.fragment):
        raise ValueError("Expected HTTP(S) receiver URL without credentials")
    _ = p.port  # Reject malformed ports.
    if p.path.rstrip("/").endswith("/aircraft.json"):
        return [urlunsplit((p.scheme, p.netloc, p.path.rstrip("/"), "", ""))]
    root = p.path.rstrip("/")
    paths = ([root + "/data/aircraft.json", root + "/aircraft.json"] if root else [])
    paths.extend(PATHS)
    return list(dict.fromkeys(urlunsplit((p.scheme, p.netloc, path, "", "")) for path in paths))


def num(value, low, high):
    if isinstance(value, bool):
        return None
    try:
        n = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return n if math.isfinite(n) and low <= n <= high else None


def text_field(value, limit=32):
    return value.strip()[:limit] if isinstance(value, str) else ""


def validate_document(document, now):
    if not isinstance(document, dict) or not isinstance(document.get("aircraft"), list):
        raise ValueError("Expected aircraft.json object with aircraft list")
    timestamp = num(document.get("now"), now - MAX_AGE, now + 15)
    if timestamp is None:
        raise ValueError("Missing or stale receiver timestamp")
    return timestamp


def altitude_color(alt, ground):
    if ground:
        return "#64748b"
    if alt is None:
        return "#94a3b8"
    if alt < 1500:
        return "#0f766e"
    if alt < 6000:
        return "#2563eb"
    return "#1e40af"


class AircraftFeed:
    """Bounded, in-memory tracks; no archive of aircraft or registrations."""
    def __init__(self, home=None):
        self.home = home
        self.tracks = {}

    def convert(self, document, now):
        timestamp = validate_document(document, now)
        active = {}
        for a in document["aircraft"]:
            if not isinstance(a, dict):
                continue
            ident = text_field(a.get("hex")).lower()
            if not re.fullmatch(r"~?[0-9a-f]{6}", ident):
                continue
            age = num(a.get("seen_pos"), 0, MAX_AGE)
            if age is None:
                continue
            ts = min(timestamp - age, now)
            if now - ts > MAX_AGE:
                continue
            pos = position(a.get("lat"), a.get("lon"))
            if pos is None:
                continue
            if ident not in active or ts > active[ident][0]:
                active[ident] = (ts, pos, a)
        # Limit displayed targets and memory to freshest positions.
        selected = sorted(active.items(), key=lambda item: (-item[1][0], item[0]))[:MAX_AIRCRAFT]
        for ident, points in list(self.tracks.items()):
            while points and now - points[0][0] > MAX_TRACK_AGE:
                points.popleft()
            if not points:
                del self.tracks[ident]
        features = []
        for ident, (ts, pos, a) in selected:
            trail = self.tracks.setdefault(ident, deque(maxlen=MAX_POINTS))
            if not trail or ts > trail[-1][0]:
                if trail and trail[-1][1] == pos:
                    trail[-1] = (ts, pos)
                else:
                    trail.append((ts, pos))
            elif ts < trail[-1][0]:
                # An out-of-order snapshot must not rewind a displayed marker.
                continue
            fid = "aircraft:" + ident
            ground = a.get("alt_baro") == "ground" or a.get("altitude") == "ground"
            alt_ft = num(a.get("alt_baro", a.get("altitude")), -2000, 100000)
            geom_ft = num(a.get("alt_geom"), -2000, 100000)
            alt = alt_ft * 0.3048 if alt_ft is not None else (geom_ft * 0.3048 if geom_ft is not None and not ground else None)
            speed = num(a.get("gs", a.get("speed")), 0, 2000)
            heading = num(a.get("track"), 0, 360)
            rate = num(a.get("baro_rate", a.get("vert_rate", a.get("geom_rate"))), -30000, 30000)
            signal = num(a.get("rssi"), -120, 10)
            name = text_field(a.get("flight"), 12) or ident.upper()
            source = text_field(a.get("type"))
            if not source and isinstance(a.get("mlat"), list) and "lat" in a["mlat"]:
                source = "mlat"
            rows = [{"label": "Address", "value": ident.upper()}]
            color = altitude_color(alt, ground)
            props = {"name": name, "label": name, "kind": "air.other",
                     "updated": iso(ts), "color": color, "details": rows,
                     "subtitle": text_field(a.get("t")) or source or "Local aircraft"}
            if ground:
                rows.append({"label": "Altitude", "value": "Ground"})
            elif alt is not None:
                props["altitude_m"] = round(alt, 1)
                rows.append({"label": "Altitude" if alt_ft is not None else "Geometric altitude",
                             "value": round(alt_ft if alt_ft is not None else geom_ft), "unit": "ft"})
            if speed is not None:
                props["speed_kmh"] = round(speed * 1.852, 1)
                rows.append({"label": "Ground speed", "value": round(speed, 1), "unit": "kt"})
            if heading is not None:
                props["heading"] = heading % 360
            if ground and speed is not None and speed < 5:
                props["stationary"] = True
            if rate is not None:
                rows.append({"label": "Vertical rate", "value": round(rate), "unit": "ft/min"})
            if signal is not None:
                rows.append({"label": "RSSI", "value": signal, "unit": "dBFS"})
            distance = range_km(self.home, pos)
            if distance is not None:
                props["distance_km"] = round(distance, 1)
                rows.append({"label": "Ground range", "value": round(distance, 1), "unit": "km"})
            for key, label in (("r", "Registration"), ("t", "Aircraft type")):
                value = text_field(a.get(key))
                if value:
                    rows.append({"label": label, "value": value})
            if source:
                rows.append({"label": "Position source", "value": source})
            features.append({"type": "Feature", "id": fid, "geometry": {"type": "Point", "coordinates": pos}, "properties": props})
            if len(trail) >= 2:
                features.append({"type": "Feature", "id": fid + ":track",
                                 "geometry": {"type": "LineString", "coordinates": [p for _, p in trail]},
                                 "properties": {"name": name + " track", "kind": "air.other", "point": fid, "color": color}})
        # Remove least recently observed tracks even when many addresses rotate.
        if len(self.tracks) > MAX_AIRCRAFT:
            keep = set(sorted(self.tracks, key=lambda k: self.tracks[k][-1][0], reverse=True)[:MAX_AIRCRAFT])
            self.tracks = {k: v for k, v in self.tracks.items() if k in keep}
        count = sum(f["geometry"]["type"] == "Point" for f in features)
        return {"count": count, "attributes": {
            "map_feed_version": 1, "feed_type": "air", "attribution": "Local ADS-B receiver (readsb/dump1090)",
            "updated": iso(now), "legend": [
                {"color": "#64748b", "label": "Aircraft ground"},
                {"color": "#0f766e", "label": "Aircraft below 1,500 m"},
                {"color": "#2563eb", "label": "Aircraft 1,500–6,000 m"},
                {"color": "#1e40af", "label": "Aircraft 6,000 m and above"},
                {"color": "#94a3b8", "label": "Aircraft altitude unknown"}],
            "list": {"count": "aircraft", "count_one": "aircraft", "sort": [
                {"key": "distance", "label": "Ground range", "property": "distance_km"},
                {"key": "altitude", "label": "Altitude", "property": "altitude_m", "order": "desc"}]},
            "geojson": {"type": "FeatureCollection", "features": features}}}
