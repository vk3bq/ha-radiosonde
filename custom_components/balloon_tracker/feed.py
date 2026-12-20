"""Convert Auto-RX 1.9.0 local telemetry to map-feed format 1."""
import math
from typing import NamedTuple
from datetime import datetime, timezone
from .validation import valid_number
from .flight_history import FlightHistory, add_stats, range_km, append_archived_points

LIVE_AGE = 300
# Six-hour map retention suggested by Thierry (F4NFR).
MAX_AGE = 21600
MAX_POINTS = 600

def number(v):
    if isinstance(v, bool):
        return None
    try:
        n = float(v)
        return n if math.isfinite(n) else None
    except (TypeError, ValueError, OverflowError):
        return None

def position(lat, lon):
    a, b = number(lat), number(lon)
    if a is None or b is None or not -90 <= a <= 90 or not -180 <= b <= 180 or (a == 0 and b == 0):
        return None
    return [b, a]

def iso(ts):
    return datetime.fromtimestamp(ts, timezone.utc).isoformat()

def convert(archive, now, history=None):
    if history is None: history = FlightHistory("weather")
    features, active, legend = [], [], []
    used = set()
    seen = set()
    for serial, record in sorted(archive.items(), key=lambda x: str(x[0])):
        if not isinstance(record, dict):
            continue
        ts = number(record.get('timestamp'))
        if ts is None or not -30 <= now-ts <= MAX_AGE:
            continue
        t = record.get('latest_telem')
        if not isinstance(t, dict):
            continue
        pos = position(t.get('lat'), t.get('lon'))
        if pos is None:
            continue
        ident = 'sonde:' + str(serial)
        if len(str(serial)) > 100: continue
        prepared = record.get("_prepared")
        if not isinstance(prepared, Prepared):
            prepared = prepare_path(record.get("path"), history.home)
        peak_alt, peak_range, path = prepared
        alt=valid_number('alt',t.get('alt')); snr=valid_number('snr',t.get('snr'))
        summary=history.observe(str(serial),ts,pos,alt if alt is not None and -500<=alt<=100000 else None,snr if snr is not None and snr>-999 else None,peak_alt,peak_range,used)
        color=summary['color']; used.add(color); legend.append({'color':color,'label':'WX '+str(serial)})
        rows = []
        for key, label, unit in [('alt','Altitude','m'),('vel_v','Vertical speed','m/s'),('temp','Temperature','°C'),('humidity','Humidity','%'),('pressure','Pressure','hPa'),('snr','SNR','dB')]:
            n = valid_number(key,t.get(key))
            if n is not None:
                rows.append({'label':label,'value':round(n,1),'unit':unit})
        if isinstance(t.get('freq'), str):
            rows.append({'label':'Frequency','value':t['freq']})
        props = {'name':str(serial),'label':'WX '+str(serial),'kind':'air.balloon','updated':iso(ts),'subtitle':str(t.get('type') or 'Radiosonde'),'details':rows,'color':color}
        is_live = now-ts <= LIVE_AGE
        if not is_live:
            props['subtitle'] += ' • Last heard (archived)'
            props['opacity'] = 0.65
            rows.append({'label':'Reception status','value':'Archived (not live)'})
        add_stats(props,summary,history.home,pos,valid_number('vel_v',t.get('vel_v')))
        alt = valid_number('alt',t.get('alt'))
        if alt is not None:
            props['altitude_m'] = alt
        heading = valid_number('heading',t.get('heading'))
        if heading is not None and 0 <= heading <= 360:
            props['heading'] = heading
        speed = valid_number('vel_h',t.get('vel_h'))
        if speed is not None and speed >= 0:
            props['speed_kmh'] = round(speed*3.6,1)
        features.append({'type':'Feature','id':ident,'geometry':{'type':'Point','coordinates':pos},'properties':props})
        if path and path[-1] != pos:
            path = path[:MAX_POINTS-1] + [pos]
        if len(path) >= 2:
            features.append({'type':'Feature','id':ident+':track','geometry':{'type':'LineString','coordinates':path},'properties':{'name':str(serial)+' track','kind':'air.balloon','point':ident,'color':color}})
        seen.add(ident)
        if is_live:
            active.append((ts,str(serial),t))
    append_archived_points(history, now, features, legend, seen, 'sonde:', 'WX ')
    active.sort(key=lambda x:x[0], reverse=True)
    return {'count':len(legend),'active':active,'history':history.summary(now),'attributes':{'map_feed_version':1,'feed_type':'air','attribution':'local Radiosonde Auto-RX','active_count':len(active),'updated':iso(now),'legend':legend,'list':{'count':'radiosondes','count_one':'radiosonde','sort':[{'key':'altitude','label':'Altitude','property':'altitude_m','order':'desc'},{'key':'recent','label':'Most recent','property':'updated','order':'desc'}]},'geojson':{'type':'FeatureCollection','features':features}}}


class Prepared(NamedTuple):
    altitude: float | None
    distance: float | None
    path: list


def prepare_path(raw, home, limit=MAX_POINTS):
    altitude = distance = None
    points = []
    if isinstance(raw, list):
        for row in raw:
            if not isinstance(row, (list, tuple)) or len(row) < 2:
                continue
            pt = position(*row[:2])
            if pt is None:
                continue
            points.append(pt)
            if len(row) >= 3:
                a = valid_number('alt', row[2])
                if a is not None:
                    altitude = a if altitude is None else max(altitude, a)
                d = range_km(home, pt)
                if d is not None:
                    distance = d if distance is None else max(distance, d)
    if len(points) > limit:
        # Preserve endpoints and allocate a quarter of the budget to recent motion.
        tail = limit // 4
        n = limit - tail
        points = [points[round(i*(len(points)-tail-1)/(n-1))] for i in range(n)] + points[-tail:]
    return Prepared(altitude, distance, points)


def prepare_archive(archive, home):
    # Called once per HTTP response on a worker. Never mutate the source.
    return {k: dict(v, _prepared=prepare_path(v.get("path"), home, 180))
            for k, v in archive.items() if isinstance(v, dict)}
