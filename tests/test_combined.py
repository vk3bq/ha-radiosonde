import unittest
from custom_components.balloon_tracker.combined import combine
from custom_components.balloon_tracker.feed import iso

NOW = 1700000000

def point(fid, kind, ts=NOW, **extra):
    return {"type": "Feature", "id": fid, "geometry": {"type": "Point", "coordinates": [20, 10]},
            "properties": {"name": fid, "kind": kind, "updated": iso(ts), **extra}}

def source(name, *features, **extra):
    return (name, {"map_feed_version": 1, "feed_type": "air", "updated": iso(NOW),
        "geojson": {"type": "FeatureCollection", "features": list(features)}, **extra})

def track(fid):
    return {"type": "Feature", "id": fid + ":track", "geometry": {"type": "LineString", "coordinates": [[19,10],[20,10]]},
            "properties": {"kind": "air.other", "point": fid}}

class CombinedTests(unittest.TestCase):
    def test_opt_in(self):
        feeds = [source("sensor.wx", point("sonde:1", "air.balloon")),
                 source("sensor.adsb", point("aircraft:abc123", "air.light"))]
        self.assertEqual(combine(feeds, NOW)["count"], 1)
        result = combine(feeds, NOW, True)
        self.assertEqual(result["count"], 2)
        self.assertEqual(result["attributes"]["aircraft_count"], 1)
        self.assertEqual(result["attributes"]["balloon_count"], 1)
    def test_idle(self):
        self.assertEqual(combine([], NOW, True)["count"], 0)
    def test_dedup_and_track(self):
        fid = "aircraft:abc123"
        feeds = [source("sensor.old", point(fid, "air.other", NOW-20)),
                 source("sensor.new", point(fid.upper().replace("AIRCRAFT", "aircraft"), "air.light"), track(fid.upper().replace("AIRCRAFT", "aircraft")))]
        result = combine(feeds, NOW, True)
        self.assertEqual(result["count"], 1)
        features = result["attributes"]["geojson"]["features"]
        self.assertEqual(len(features), 2)
        self.assertEqual(features[1]["properties"]["point"], features[0]["id"])
        self.assertEqual(features[0]["properties"]["kind"], "air.light")
    def test_exclude_self_and_stale(self):
        feeds = [source("sensor.combined", point("aircraft:abc123", "air.other"), balloon_tracker_combined=True),
                 source("sensor.stale", point("aircraft:abc123", "air.other", NOW-121)),
                 source("sensor.stale_balloon", point("sonde:1", "air.balloon", NOW-1801))]
        self.assertEqual(combine(feeds, NOW, True)["count"], 0)
    def test_autorx_archive_window(self):
        feeds = [source("sensor.wx", point("sonde:1", "air.balloon", NOW-86400), track("sonde:1"),
                        attribution="local Radiosonde Auto-RX"),
                 source("sensor.old", point("sonde:2", "air.balloon", NOW-86401),
                        attribution="local Radiosonde Auto-RX"),
                 source("sensor.horus", point("horus:TEST", "air.balloon", NOW-86400), attribution="local Horus reception"),
                 source("sensor.horus_old", point("horus:OLD", "air.balloon", NOW-86401), attribution="local Horus reception"),
                 source("sensor.plane", point("aircraft:abc123","air.light",NOW-121))]
        result = combine(feeds, NOW, True)
        self.assertEqual(result["count"], 2)
        self.assertEqual(len(result["attributes"]["geojson"]["features"]),3)
    def test_strip_actions(self):
        result = combine([source("sensor.air", point("aircraft:abc123", "air.other", detail_action={"action":"call-service"}))], NOW, True)
        self.assertNotIn("detail_action", result["attributes"]["geojson"]["features"][0]["properties"])
    def test_non_air(self):
        self.assertEqual(combine([source("sensor.ship", point("ship:1", "ship.other"), feed_type="ship")], NOW, True)["count"], 0)
