import json
import unittest
from custom_components.balloon_tracker.feed import convert
from custom_components.balloon_tracker.telemetry import Store
from custom_components.balloon_tracker.flight_history import FlightHistory, range_km, maidenhead
from custom_components.balloon_tracker.validation import valid_number

NOW = 1700000000

def packet(**changes):
    return json.dumps(dict(type='PAYLOAD_SUMMARY', callsign='TEST', latitude=10, longitude=20, altitude=500, **{}) | changes).encode()

class TelemetryTests(unittest.TestCase):
    def test_idle(self):
        self.assertEqual(Store().snapshot(NOW)['active'], 0)
        self.assertEqual(convert({}, NOW)['count'], 0)
    def test_horus_valid_and_track(self):
        s = Store()
        self.assertTrue(s.ingest(packet(), NOW))
        self.assertTrue(s.ingest(packet(latitude=11), NOW+10))
        result = s.snapshot(NOW+10)
        self.assertEqual(result['active'], 1)
        self.assertEqual(result['total'], 2)
        f = result['map']['geojson']['features']
        self.assertEqual(f[0]['geometry']['coordinates'], [20,11])
        self.assertEqual(f[0]['properties']['altitude_m'], 500)
        self.assertEqual(f[0]['properties']['color'], f[1]['properties']['color'])
        self.assertEqual(s.snapshot(NOW+1811)['active'], 0)
        self.assertEqual(s.snapshot(NOW+1811)['visible_count'], 1)
        self.assertIsNone(s.snapshot(NOW+1811)['latest_callsign'])
        self.assertEqual(s.snapshot(NOW+86410)['visible_count'],1)
        self.assertEqual(s.snapshot(NOW+86411)['visible_count'],0)
    def test_invalid_packets(self):
        s = Store()
        for p in [b'bad', packet(latitude=91), packet(altitude=float('nan')),packet(type='OTHER'),packet(latitude=0,longitude=0),packet(callsign='')]:
            self.assertFalse(s.ingest(p,NOW))
        self.assertEqual(s.count,0)
    def test_optional_sentinel(self):
        s = Store(); s.ingest(packet(speed=-1, sats=-1, snr=-10), NOW)
        latest = s.snapshot(NOW)['latest']
        self.assertNotIn('speed', latest)
        self.assertNotIn('sats', latest)
        self.assertEqual(latest['snr'], -10)
    def test_autorx(self):
        record = {'timestamp':NOW,'latest_telem':{'lat':10,'lon':20,'alt':1000,'snr':8},'path':[[9,19,900],[10,20,1000]]}
        result = convert({'TEST':record},NOW)
        self.assertEqual(result['count'],1)
        self.assertEqual(len(result['attributes']['geojson']['features']),2)
        self.assertEqual(len(convert({'TEST':record},NOW+300)['active']),1)
        archived = convert({'TEST':record},NOW+301)
        self.assertEqual(archived['count'],1)
        self.assertEqual(archived['active'],[])
        self.assertEqual(archived['attributes']['active_count'],0)
        self.assertIn('archived',archived['attributes']['geojson']['features'][0]['properties']['subtitle'])
        self.assertEqual(convert({'TEST':record},NOW+21600)['count'],1)
        h = FlightHistory('weather')
        convert({'TEST':record},NOW,h)
        restored = FlightHistory('weather',records=h.serialise()['records'])
        fallback = convert({},NOW+86400,restored)
        self.assertEqual(fallback['count'],1)
        self.assertEqual(fallback['active'],[])
        self.assertEqual(len(fallback['attributes']['geojson']['features']),1)
        self.assertEqual(convert({},NOW+86401,restored)['count'],0)
    def test_weekend_history_and_restart(self):
        h = FlightHistory('horus')
        s = Store(h)
        s.ingest(packet(), NOW)
        restored = Store(FlightHistory('horus',records=h.serialise()['records']))
        self.assertEqual(restored.snapshot(NOW+3600)['visible_count'],1)
        self.assertEqual(restored.snapshot(NOW+3600)['active'],0)
        self.assertEqual(restored.snapshot(NOW+3*86400)['visible_count'],0)
        self.assertEqual(len(restored.snapshot(NOW+3*86400)['history']),1)
        self.assertEqual(len(restored.snapshot(NOW+7*86400)['history']),1)
        self.assertEqual(len(restored.snapshot(NOW+7*86400+1)['history']),0)
        self.assertEqual(len(restored.history.serialise()['records']),1)
    def test_horus_track_limit(self):
        s = Store()
        for i in range(400):
            s.ingest(packet(latitude=10+i/1000), NOW+15*i)
        trail = s.snapshot(NOW+15*399)['map']['geojson']['features'][1]['geometry']['coordinates']
        self.assertEqual(len(trail),360)
        self.assertAlmostEqual(trail[-1][0],20)
        self.assertAlmostEqual(trail[-1][1],10.399)
    def test_autorx_track_limit(self):
        record = {'timestamp':NOW,'latest_telem':{'lat':11,'lon':21},'path':[[10+i/10000,20,500] for i in range(600)]}
        result = convert({'TEST':record},NOW)
        path = result['attributes']['geojson']['features'][1]['geometry']['coordinates']
        self.assertEqual(len(path),600)
        self.assertEqual(path[-1],[21,11])
    def test_archive(self):
        h=FlightHistory('horus', (10,20)); h.observe('TEST',NOW,[20,10],500,5)
        h.observe('TEST',NOW+1,[21,10],1000,2)
        r=FlightHistory('horus',(10,20),h.serialise()['records'])
        self.assertEqual(r.summary(NOW+1)[0]['max_altitude_m'],1000)
        r.observe('TEST',NOW+86402,[20,10],1)
        self.assertEqual(len(r.summary(NOW+86402)),2)
    def test_maidenhead(self):
        self.assertEqual(maidenhead([0,0]),'JJ00aa')
        self.assertEqual(maidenhead([145.25,-37.85]),'QF22pd')
        self.assertIsNone(maidenhead([181,0]))
    def test_range(self):
        self.assertAlmostEqual(range_km((0,0),[1,0]),111.195,places=2)
    def test_validation(self):
        self.assertIsNone(valid_number('alt',True))
        self.assertIsNone(valid_number('pressure',0))
        self.assertIsNone(valid_number('humidity',101))
        self.assertIsNone(valid_number('snr',float('inf')))
