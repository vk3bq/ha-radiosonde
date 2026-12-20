"""Small in-memory transport diagnostics, independent of the map refresh."""
from collections import deque


class Quality:
    def __init__(self):
        self.arrivals = deque(maxlen=6000)
        self.accepted = self.duplicates = self.reordered = 0
        self.fallbacks = self.resumptions = 0
        self.latency = self.last = self.http = None
        self.fallback = False

    def accept(self, now, stamp):
        self.accepted += 1
        self.arrivals.append(now)
        self.last = now
        self.latency = round((now - stamp) * 1000)
        if self.fallback:
            self.resumptions += 1
            self.fallback = False

    def snapshot(self, now, listening, active):
        while self.arrivals and self.arrivals[0] <= now - 60:
            self.arrivals.popleft()
        age = None if self.last is None else max(0, now - self.last)
        fresh = age is not None and age < 60
        if listening and active and age is not None and not fresh and not self.fallback:
            self.fallbacks += 1
            self.fallback = True
        return dict(mqtt_status="disabled" if not listening else "fresh" if fresh
                    else "waiting" if age is None else "stale" if active else "idle",
                    http_status="ok" if self.http is not None and now-self.http < 45 else "stale",
                    mqtt_age=None if age is None or age > 300 else int(age),
                    mqtt_rate=len(self.arrivals), latency_ms=self.latency,
                    accepted=self.accepted, duplicates=self.duplicates,
                    reordered=self.reordered, fallback_events=self.fallbacks,
                    feed_resumptions=self.resumptions)


def observe_frame(record, frame):
    """RS41 increments once per frame. Ignore resets within a serial."""
    if type(frame) is not int or not 0 <= frame <= 65535:
        return
    last = record.get("mqtt_last_frame")
    if last is not None and frame <= last:
        return
    record.setdefault("mqtt_first_frame", frame)
    record["mqtt_last_frame"] = frame
    count = record["mqtt_frames"] = record.get("mqtt_frames", 0) + 1
    record["mqtt_coverage_pct"] = round(100 * count / (frame-record["mqtt_first_frame"]+1), 2)
