"""Bounded local reception summaries; no network or Home Assistant dependencies."""
from datetime import datetime, timezone
import hashlib
import math

# Distinct marker colours. Assignment persists in the archive; no use of Python's
# process-randomized hash. More simultaneous payloads than colours can collide.
PALETTE = ('#0072b2','#e69f00','#009e73','#cc79a7','#d55e00','#56b4e9',
           '#7a52c7','#8a6d3b','#d62728','#22a6a1','#84a41e','#e36da1',
           '#3449c4','#f0c419','#a64d35','#7b9eaa','#b52d7e','#3b8346',
           '#e76f51','#6355a5','#007f86','#c78d22','#6c757d','#d94fbb')
MAX_RECORDS = 250
RETENTION = 365 * 86400
MAP_AGE = 86400
LIST_AGE = 7 * 86400


def finite(value):
    if isinstance(value, bool):
        return None
    try:
        v = float(value)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError, OverflowError):
        return None


def iso(ts):
    return datetime.fromtimestamp(ts, timezone.utc).isoformat()


def range_km(home, coords):
    if home is None or coords is None:
        return None
    lat, lon = map(math.radians, home)
    lon2, lat2 = map(math.radians, coords)
    a = math.sin((lat2-lat)/2)**2 + math.cos(lat)*math.cos(lat2)*math.sin((lon2-lon)/2)**2
    return 6371.0088 * 2 * math.asin(math.sqrt(min(1, max(0, a))))


def maidenhead(coords):
    """Six-character Maidenhead locator from GeoJSON longitude/latitude."""
    if not isinstance(coords, (list, tuple)) or len(coords) != 2:
        return None
    lon, lat = map(finite, coords)
    if lon is None or lat is None or not -180 <= lon <= 180 or not -90 <= lat <= 90:
        return None
    x = min(lon + 180, math.nextafter(360.0, 0.0))
    y = min(lat + 90, math.nextafter(180.0, 0.0))
    # Integer subsquare indices avoid accumulated remainder rounding.
    ix, iy = min(4319, int(x * 12)), min(4319, int(y * 24))
    return (chr(65 + ix // 240) + chr(65 + iy // 240)
            + str(ix // 24 % 10) + str(iy // 24 % 10)
            + chr(97 + ix % 24) + chr(97 + iy % 24))


class FlightHistory:
    def __init__(self, kind, home=None, records=None):
        self.kind = kind
        self.home = home
        self.records = [dict(r) for r in (records or []) if isinstance(r, dict) and isinstance(r.get('identity'), str) and isinstance(r.get('last_ts'), (int, float)) and finite(r.get('last_ts')) is not None and isinstance(r.get('first_ts'), (int, float)) and finite(r.get('first_ts')) is not None][-MAX_RECORDS:]
        self.dirty = False

    def prune(self, now):
        old = len(self.records)
        self.records = sorted((r for r in self.records if now-r['last_ts'] <= RETENTION), key=lambda r: r['last_ts'])[-MAX_RECORDS:]
        self.dirty |= old != len(self.records)

    def observe(self, identity, ts, coords, altitude=None, snr=None, peak_alt=None, peak_range=None, used=()):
        # A weather serial identifies a single physical sonde. Amateur callsigns
        # may be reused: start a new session after >=24 hours without reception.
        identity = str(identity)
        palette = PALETTE[:16] if self.kind == "weather" else PALETTE[16:]
        old = next((r for r in reversed(self.records) if r['identity'] == identity), None)
        record = old if old and (self.kind == 'weather' or ts-old['last_ts'] < 86400) else None
        if record is None:
            start = int.from_bytes(hashlib.sha256((self.kind+':'+identity).encode()).digest()[:8], 'big') % len(palette)
            choices = palette[start:]+palette[:start]
            color = old.get('color') if old and old.get('color') in palette else choices[0]
            if color in used:
                color = next((c for c in choices if c not in used), color)
            record = {'identity':identity,'first_ts':ts,'last_ts':ts,'color':color,'max_altitude_m':None,'max_range_km':None,'max_snr_db':None,'last_position':list(coords),'last_altitude_m':None}
            self.records.append(record)
            self.dirty = True
        elif record.get('color') not in palette or record.get('color') in used:
            start = int.from_bytes(hashlib.sha256((self.kind+':'+identity).encode()).digest()[:8], 'big') % len(palette)
            choices = palette[start:]+palette[:start]
            record['color'] = next((c for c in choices if c not in used), choices[0])
            self.dirty = True
        before = dict(record)
        if self.kind == "weather" and ts == record["first_ts"]:
            for key, value in (("first_altitude_m", altitude), ("first_snr_db", snr)):
                if finite(value) is not None:
                    record.setdefault(key, round(float(value), 2))
        if self.kind == "weather" and ts > record["last_ts"] and finite(altitude) is not None:
            peak = record.get("max_altitude_m") or 0
            previous = record.get("last_altitude_m")
            if altitude >= peak:
                record["peak_time_utc"] = iso(ts)
            falling = previous is not None and altitude < previous and peak-altitude >= 100
            record["_drops"] = min(3, record.get("_drops", 0)+1) if falling else 0
            if record["_drops"] == 3 and peak >= 5000 and record.get("peak_time_utc"):
                record.setdefault("probable_burst_utc", record["peak_time_utc"])
        if ts >= record['last_ts']:
            record.update(last_ts=ts,last_position=list(coords),last_altitude_m=finite(altitude))
        for key, vals in [('max_altitude_m',(altitude,peak_alt)),('max_range_km',(range_km(self.home,coords),peak_range)),('max_snr_db',(snr,))]:
            nums = [v for x in (record.get(key),*vals) if (v:=finite(x)) is not None]
            record[key] = max(nums) if nums else None
        self.dirty |= before != record
        return record

    def summary(self, now):
        self.prune(now)
        result=[]
        for r in reversed(self.records):
            if now-r['last_ts'] > LIST_AGE:
                continue
            out={k:v for k,v in r.items() if not k.startswith('_') and k not in ('first_ts','last_ts')}
            out['last_locator']=maidenhead(r.get('last_position'))
            out['first_received']=iso(r['first_ts'])
            out['last_received']=iso(r['last_ts'])
            out['span_minutes']=round(max(0,r['last_ts']-r['first_ts'])/60,1)
            for key in ('max_altitude_m','max_range_km','max_snr_db','last_altitude_m'):
                if out.get(key) is not None: out[key]=round(out[key],2)
            result.append(out)
        return result

    def serialise(self):
        return {'records': [dict(r) for r in self.records]}


def add_stats(props, record, home, coords, ascent):
    props['color'] = record['color']
    rows=props.setdefault('details',[])
    v=finite(ascent)
    if v is not None:
        phase='Ascending' if v>0.5 else 'Descending' if v<-0.5 else 'Near level'
        rows.append({'label':'Flight phase','value':phase})
    values=[('Range from HA home',range_km(home,coords),'km'),('Maximum observed altitude',record.get('max_altitude_m'),'m'),('Maximum observed range',record.get('max_range_km'),'km'),('Best observed SNR',record.get('max_snr_db'),'dB')]
    for label,value,unit in values:
        if value is not None: rows.append({'label':label,'value':round(value,1),'unit':unit})
    rows.extend([{'label':'First received (UTC)','value':iso(record['first_ts'])},{'label':'Last received (UTC)','value':iso(record['last_ts'])}])


def append_archived_points(history, now, features, legend, seen, prefix, label):
    """Restore last-heard markers from compact summaries, not raw telemetry."""
    history.prune(now)
    for record in reversed(history.records):
        identity = record['identity']
        ts = record['last_ts']
        ident = prefix + identity
        if ident in seen or not -30 <= now-ts <= MAP_AGE:
            continue
        pos = record.get('last_position')
        if not isinstance(pos, (list, tuple)) or len(pos) != 2:
            continue
        lon, lat = map(finite, pos)
        if lon is None or lat is None or not -180 <= lon <= 180 or not -90 <= lat <= 90 or (lon == lat == 0):
            continue
        pos = [lon, lat]
        color = record.get('color') or PALETTE[0]
        record = dict(record, color=color)
        props = {'name':identity, 'label':label+identity, 'kind':'air.balloon',
                 'updated':iso(ts), 'subtitle':'Last heard (archived)',
                 'color':color, 'opacity':0.65,
                 'details':[{'label':'Reception status','value':'Archived (not live)'}]}
        alt = finite(record.get('last_altitude_m'))
        if alt is not None:
            props['altitude_m'] = alt
        add_stats(props,record,history.home,pos,None)
        features.append({'type':'Feature','id':ident,'geometry':{'type':'Point','coordinates':pos},'properties':props})
        legend.append({'color':color,'label':label+identity})
        seen.add(ident)
