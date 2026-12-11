"""Combine available local Map Feed v1 entities without network discovery."""
from datetime import datetime
import re

from .feed import iso, position
from .flight_history import MAP_AGE

MAX_FEATURES_PER_FEED = 1200
MAX_POINTS = 500
MAX_TRACK_POINTS = 600
AIRCRAFT_AGE = 120
BALLOON_AGE = 1800


def timestamp(value):
    if not isinstance(value, str):
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return dt.timestamp() if dt.tzinfo is not None else None
    except (ValueError, OverflowError, OSError):
        return None


def fresh(value, now, age):
    ts = timestamp(value)
    return ts is not None and -30 <= now - ts <= age


def coords(value):
    if not isinstance(value, (list, tuple)) or len(value) < 2:
        return None
    return position(value[1], value[0])


def aircraft_id(fid):
    """Deduplicate known aircraft hex identifiers, not callsigns."""
    match = re.fullmatch(r"aircraft:(~?[0-9a-f]{6})", fid, re.I)
    return "aircraft:" + match.group(1).lower() if match else None


def combine(feeds, now, include_aircraft=False):
    """Collect balloon points, optionally aircraft, and their linked tracks."""
    candidates = {}
    tracks = {}
    legends = {}
    attributions = set()
    source_ids = []
    for entity_id, attributes in sorted(feeds, key=lambda item: item[0]):
        if (attributes.get("map_feed_version") != 1 or attributes.get("feed_type") != "air"
                or attributes.get("balloon_tracker_combined")):
            continue
        geo = attributes.get("geojson")
        if not isinstance(geo, dict) or geo.get("type") != "FeatureCollection":
            continue
        features = geo.get("features")
        if not isinstance(features, list):
            continue
        source_ids.append(entity_id)
        local_ids = {}
        for feature in features[:MAX_FEATURES_PER_FEED]:
            if not isinstance(feature, dict):
                continue
            geometry, props, fid = feature.get("geometry"), feature.get("properties"), feature.get("id")
            if not isinstance(geometry, dict) or not isinstance(props, dict) or not isinstance(fid, str) or len(fid) > 200:
                continue
            if geometry.get("type") != "Point":
                continue
            kind = props.get("kind")
            if not isinstance(kind, str) or not kind.startswith("air.") or kind == "air.area":
                continue
            balloon = kind == "air.balloon"
            if not balloon and not include_aircraft:
                continue
            pos = coords(geometry.get("coordinates"))
            updated = props.get("updated") or attributes.get("updated")
            # Only this integration's local balloon sources get the longer archive window.
            autorx = balloon and fid.startswith("sonde:") and attributes.get("attribution") == "local Radiosonde Auto-RX"
            horus = balloon and fid.startswith('horus:') and attributes.get('attribution') == 'local Horus reception'
            age = MAP_AGE if autorx or horus else (BALLOON_AGE if balloon else AIRCRAFT_AGE)
            if pos is None or not fresh(updated, now, age):
                continue
            key = None if balloon else aircraft_id(fid)
            key = key or entity_id + ":" + fid
            local_ids[fid] = key
            ts = timestamp(updated)
            prior = candidates.get(key)
            if prior is not None and ts <= prior[0]:
                continue
            # Keep standard map/list metadata; do not forward executable detail actions.
            safe = {k: v for k, v in props.items() if k in (
                "name", "kind", "heading", "stationary", "speed_kmh", "label", "subtitle",
                "color", "details", "notices", "footer", "list", "distance_km",
                "altitude_m", "altitude_ft", "opacity", "badge")}
            safe["updated"] = updated
            safe["name"] = safe.get("name") or fid
            candidates[key] = (ts, entity_id, fid, {"type": "Feature", "id": key,
                "geometry": {"type": "Point", "coordinates": pos}, "properties": safe})
        for feature in features[:MAX_FEATURES_PER_FEED]:
            if not isinstance(feature, dict):
                continue
            geometry, props = feature.get("geometry"), feature.get("properties")
            if not isinstance(geometry, dict) or not isinstance(props, dict) or geometry.get("type") != "LineString":
                continue
            original = props.get("point")
            if not isinstance(original, str) or original not in local_ids:
                continue
            key = local_ids[original]
            raw = geometry.get("coordinates")
            if not isinstance(raw, list):
                continue
            stride = max(1, (len(raw) + MAX_TRACK_POINTS - 1) // MAX_TRACK_POINTS)
            path = [p for v in raw[::stride] if (p := coords(v)) is not None]
            last = coords(raw[-1]) if raw else None
            if last is not None and path and last != path[-1]:
                path = (path + [last])[-MAX_TRACK_POINTS:]
            if len(path) >= 2:
                tracks[(entity_id, original)] = path
        legend = attributes.get("legend")
        if isinstance(legend, list):
            for item in legend[:50]:
                if isinstance(item, dict) and isinstance(item.get("color"), str) and isinstance(item.get("label"), str):
                    legends[(item["color"], item["label"])] = {"color": item["color"], "label": item["label"]}
        attribution = attributes.get("attribution")
        if isinstance(attribution, str) and attribution:
            attributions.add(attribution)
    # Prefer balloon targets when the combined display reaches its limit.
    selected = sorted(candidates.values(), key=lambda row: (row[3]["properties"]["kind"] != "air.balloon", -row[0], row[3]["id"]))[:MAX_POINTS]
    output = []
    aircraft = balloons = 0
    for _, entity_id, original, point in selected:
        output.append(point)
        props = point["properties"]
        if props["kind"] == "air.balloon":
            balloons += 1
        else:
            aircraft += 1
        path = tracks.get((entity_id, original))
        if path:
            track_props = {"name": str(props["name"]) + " track", "kind": props["kind"], "point": point["id"]}
            if "color" in props:
                track_props["color"] = props["color"]
            output.append({"type": "Feature", "id": point["id"] + ":track",
                           "geometry": {"type": "LineString", "coordinates": path}, "properties": track_props})
    return {"count": balloons + aircraft, "attributes": {
        "balloon_tracker_combined": True, "map_feed_version": 1, "feed_type": "air",
        "updated": iso(now), "attribution": " / ".join(sorted(attributions)) or "Local Home Assistant feeds",
        "source_entities": source_ids, "aircraft_count": aircraft, "balloon_count": balloons,
        "legend": list(legends.values()), "list": {"count": "airborne targets", "count_one": "airborne target"},
        "geojson": {"type": "FeatureCollection", "features": output}}}
