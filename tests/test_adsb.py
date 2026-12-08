import unittest
from custom_components.balloon_tracker.adsb import AircraftFeed, endpoint_candidates, MAX_AIRCRAFT, MAX_POINTS

NOW = 1700000000

def aircraft(**fields):
    return dict(hex="abc123", lat=10, lon=20, seen_pos=1, flight=" TEST123 ", alt_baro=10000, gs=200, track=90) | fields

def document(*items, now=NOW):
    return {"now": now, "aircraft": list(items)}

class ADSBTests(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(AircraftFeed().convert(document(), NOW)["count"], 0)
    def test_units_and_point(self):
        result = AircraftFeed((10, 19)).convert(document(aircraft()), NOW)
        f = result["attributes"]["geojson"]["features"][0]
        self.assertEqual(result["count"], 1)
        self.assertEqual(f["geometry"]["coordinates"], [20, 10])
        self.assertEqual(f["properties"]["altitude_m"], 3048)
        self.assertEqual(f["properties"]["speed_kmh"], 370.4)
        self.assertEqual(f["properties"]["name"], "TEST123")
        self.assertGreater(f["properties"]["distance_km"], 100)
    def test_ground_and_missing(self):
        f = AircraftFeed().convert(document(aircraft(alt_baro="ground", gs=0)), NOW)["attributes"]["geojson"]["features"][0]
        self.assertTrue(f["properties"]["stationary"])
        self.assertNotIn("altitude_m", f["properties"])
    def test_invalid_and_stale(self):
        feed = AircraftFeed()
        self.assertEqual(feed.convert(document(aircraft(lat=91), aircraft(seen_pos=61),
                         aircraft(seen_pos=None), aircraft(hex="bad"), aircraft(lat=float("nan"))), NOW)["count"], 0)
        with self.assertRaises(ValueError):
            feed.convert(document(now=NOW-61), NOW)
    def test_track_and_expiry(self):
        feed = AircraftFeed()
        feed.convert(document(aircraft()), NOW)
        r = feed.convert(document(aircraft(lon=21), now=NOW+10), NOW+10)
        self.assertEqual(len(r["attributes"]["geojson"]["features"]), 2)
        self.assertEqual(feed.convert(document(now=NOW+11), NOW+11)["count"], 0)
        feed.convert(document(now=NOW+1000), NOW+1000)
        self.assertFalse(feed.tracks)
    def test_duplicate_and_mlat(self):
        r = AircraftFeed().convert(document(aircraft(hex="~abc123", mlat=["lat"]),
                                             aircraft(seen_pos=3), aircraft(seen_pos=1)), NOW)
        self.assertEqual(r["count"], 2)
        self.assertTrue(any(row["value"] == "mlat" for row in r["attributes"]["geojson"]["features"][1]["properties"]["details"])
                        or any(row["value"] == "mlat" for row in r["attributes"]["geojson"]["features"][0]["properties"]["details"]))
    def test_bounded(self):
        feed = AircraftFeed()
        r = feed.convert(document(*(aircraft(hex=f"{n:06x}") for n in range(MAX_AIRCRAFT+5))), NOW)
        self.assertEqual(r["count"], MAX_AIRCRAFT)
        self.assertLessEqual(len(feed.tracks), MAX_AIRCRAFT)
        for n in range(MAX_POINTS+10):
            feed.convert(document(aircraft(lon=20+n/1000), now=NOW+n+1), NOW+n+1)
        self.assertLessEqual(len(feed.tracks["abc123"]), MAX_POINTS)
    def test_endpoint_paths(self):
        endpoints = endpoint_candidates("http://receiver.local/tar1090")
        self.assertEqual(endpoints[0], "http://receiver.local/tar1090/data/aircraft.json")
        self.assertEqual(endpoint_candidates("http://receiver.local/custom/aircraft.json"), ["http://receiver.local/custom/aircraft.json"])
        self.assertTrue(all(x.startswith("http://receiver.local/") for x in endpoints))
        with self.assertRaises(ValueError):
            endpoint_candidates("http://user:secret@receiver.local")
