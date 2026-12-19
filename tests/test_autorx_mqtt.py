import json
import unittest
from datetime import datetime, timezone

from custom_components.balloon_tracker.autorx_mqtt import PushFeed
from custom_components.balloon_tracker.feed import convert

NOW = 1800000000


class AutoRXMQTT(unittest.TestCase):
    def setUp(self):
        self.feed = PushFeed()

    def send(self, offset=0, topic="sonde/A123", retained=False, now=NOW, **fields):
        stamp = datetime.fromtimestamp(NOW+offset, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
        data = dict(software_name="radiosonde_auto_rx", software_version="1.9.1",
                    uploader_callsign="TEST", serial="A123", type="RS41",
                    time_received=stamp, frame=20, frequency=402.5,
                    lat=10, lon=20, alt=1000, snr=17)
        data.update(fields)
        return self.feed.receive("TEST", topic, json.dumps(data), retained, now)

    def test_map(self):
        self.assertTrue(self.send())
        d = convert(self.feed.merge({}, NOW), NOW)
        self.assertEqual(d['active'][0][2]['freq'], '402.500 MHz')
        self.assertEqual(d['history'][0]['max_snr_db'], 17)
        self.assertEqual(d['attributes']['geojson']['features'][0]['geometry']['coordinates'], [20,10])

    def test_filter(self):
        for params in [dict(retained=True),dict(uploader_callsign='OTHER'),dict(offset=-61),
                       dict(offset=10),dict(topic='sonde/B'),dict(alt=False),dict(frame=None),
                       dict(time_received='no'),dict(lat=92),dict(software_name='other')]:
            self.assertFalse(self.send(**params))
        for raw in ['{}','[',b'\xff','x'*33000]:
            self.assertFalse(self.feed.receive("TEST","sonde/A123",raw,False,NOW))

    def test_order(self):
        self.assertTrue(self.send(-2))
        self.assertFalse(self.send(-1))
        self.assertFalse(self.send(-3,frame=19))
        self.assertTrue(self.send(frame=21))

    def test_merge(self):
        archive={"DFM-A123":{"timestamp":NOW-1,"latest_telem":{"frame":19},"path":[[1,2,3]]}}
        self.assertEqual(self.feed.merge(archive,NOW),archive)
        self.send()
        merged=self.feed.merge(archive,NOW)
        self.assertEqual(list(merged),["DFM-A123"])
        self.assertEqual(merged["DFM-A123"]["path"],[[1,2,3]])
        self.assertEqual(merged["DFM-A123"]["latest_telem"]["frame"],20)
        self.assertEqual(self.feed.merge(archive,NOW+301),archive)
        self.assertFalse(self.feed.latest)

    def test_cache_reclaims_expired_sondes_without_http_poll(self):
        # The 32-slot cache must not block new sondes after earlier flights expire.
        for index in range(32):
            serial = f"R{index}"
            self.assertTrue(self.send(topic=f"sonde/{serial}", serial=serial))
        self.assertEqual(len(self.feed.latest), 32)
        self.assertFalse(self.send(topic="sonde/EXTRA", serial="EXTRA"))
        self.assertTrue(self.send(offset=301, now=NOW+301, topic="sonde/NEW", serial="NEW"))
        self.assertEqual(list(self.feed.latest), ["NEW"])

    def test_http_catches_up(self):
        self.send()
        for ts,frame in [(NOW-1,20),(NOW+1,21)]:
            archive={"A123":{"timestamp":ts,"latest_telem":{"frame":frame}}}
            self.assertEqual(self.feed.merge(archive,NOW),archive)
