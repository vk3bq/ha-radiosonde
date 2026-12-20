"""Bounded Auto-RX 1.9.1 push cache. No broker credentials or raw packets stored."""
from datetime import datetime
import json
import re

from .quality import Quality
from .feed import LIVE_AGE, number, position
from .validation import valid_number


class PushFeed:
    def __init__(self):
        self.latest = {}
        self.quality = Quality()
        self.last_received = None

    def receive(self, station, topic, payload, retained, now):
        if retained or not station or not isinstance(payload, (str, bytes)) or len(payload) > 32768:
            return False
        try:
            data = json.loads(payload)
            if not isinstance(data, dict) or data.get("software_name") != "radiosonde_auto_rx":
                return False
            if data.get("uploader_callsign") != station:
                return False
            serial = data["serial"]
            if not re.fullmatch(r"[a-zA-Z0-9_.-]{1,100}", serial) or topic != "sonde/" + serial:
                return False
            stamp = datetime.fromisoformat(data["time_received"].replace("Z", "+00:00"))
            if stamp.tzinfo is None:
                return False
            ts = stamp.timestamp()
            frame = data["frame"]
            if type(frame) is not int or frame < 0 or not -5 <= now - ts <= 60:
                return False
            pos = position(data["lat"], data["lon"])
            if pos is None or valid_number("alt", data["alt"]) is None:
                return False
        except (ValueError, TypeError, KeyError, AttributeError, OverflowError, OSError, RecursionError):
            return False
        # Expire entries before enforcing the bounded cache. An idle receiver
        # may not call merge() for a while if HTTP polling is unavailable.
        for key, packet in list(self.latest.items()):
            if now - packet["timestamp"] > LIVE_AGE:
                del self.latest[key]
        old = self.latest.get(serial)
        if old and frame == old["latest_telem"]["frame"]:
            self.quality.duplicates += 1
            return False
        if old and (ts <= old["timestamp"] or
                    (str(data.get("type")).startswith("RS41") and frame < old["latest_telem"]["frame"])):
            self.quality.reordered += 1
            return False
        if len(self.latest) >= 32 and not old:
            return False
        t = {"frame": frame, "lat": pos[1], "lon": pos[0]}
        for key in ("alt", "temp", "humidity", "pressure", "vel_v", "vel_h", "heading", "snr"):
            if (value := valid_number(key, data.get(key))) is not None:
                t[key] = value
        if isinstance(data.get("type"), str):
            t["type"] = data["type"][:40]
        if (freq := valid_number("frequency", data.get("frequency"))) is not None:
            t["freq"] = f"{freq:.3f} MHz"
        self.latest[serial] = {"timestamp": ts, "latest_telem": t}
        self.last_received = now
        self.quality.accept(now, ts)
        return True

    def merge(self, archive, now):
        result = dict(archive)
        for serial, packet in list(self.latest.items()):
            if now - packet["timestamp"] > LIVE_AGE:
                del self.latest[serial]
                continue
            # Some HTTP identifiers include a model prefix stripped by SondeHub.
            key = serial
            if key not in archive:
                aliases = [s for s in archive if s.endswith("-" + serial)]
                if len(aliases) == 1:
                    key = aliases[0]
            prior = archive.get(key)
            prior = prior if isinstance(prior, dict) else {}
            last = prior.get("latest_telem")
            if isinstance(last, dict) and (last.get("frame") == packet["latest_telem"]["frame"]
                                           or (number(prior.get("timestamp")) or 0) >= packet["timestamp"]):
                continue
            result[key] = {**prior, **packet}
        return result
