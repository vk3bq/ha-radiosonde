import unittest
from custom_components.balloon_tracker.quality import Quality, observe_frame
from custom_components.balloon_tracker.flight_history import FlightHistory
from custom_components.balloon_tracker.feed import prepare_archive, convert


class Diagnostics(unittest.TestCase):
    def test_recovery(self):
        q = Quality()
        q.accept(100, 99.9)
        self.assertEqual(q.snapshot(101, True, True)['latency_ms'], 100)
        self.assertEqual(q.snapshot(160, True, True)['mqtt_rate'], 0)
        self.assertEqual(q.snapshot(161, True, True)['fallback_events'], 1)
        q.accept(165, 165)
        self.assertEqual(q.resumptions, 1)
        self.assertIsNone(q.snapshot(500, True, False)['mqtt_age'])

    def test_frames(self):
        record = {}
        for frame in [10, 10, 9, 12, 13]:
            observe_frame(record, frame)
        self.assertEqual(record['mqtt_coverage_pct'], 75)

    def test_burst(self):
        h = FlightHistory('weather')
        for ts, alt in enumerate([800, 24000, 24500, 24400, 24300, 24100]):
            h.observe('A', ts, [1, 1], alt, 9)
        row = h.summary(6)[0]
        self.assertEqual(row['first_altitude_m'], 800)
        self.assertEqual(row['probable_burst_utc'], row['peak_time_utc'])
        self.assertEqual(row['first_snr_db'], 9)

    def test_path(self):
        path = [[10, 20+i/10000, 700] for i in range(8000)]
        path[3][2] = 25000
        raw = {'A':dict(timestamp=100, latest_telem=dict(lat=10, lon=21, alt=710), path=path)}
        data = convert(prepare_archive(raw, None), 100)
        points = data['attributes']['geojson']['features'][1]['geometry']['coordinates']
        self.assertLessEqual(len(points), 181)
        self.assertEqual(points[0], [20, 10])
        self.assertEqual(points[-1], [21, 10])
        self.assertEqual(data['history'][0]['max_altitude_m'], 25000)
