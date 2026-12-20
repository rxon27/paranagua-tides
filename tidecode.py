"""Shared data prep and dense encoding for the Paranaguá tide page.

Encoding v2 (lossless at 1 cm):
  points  : 2 bytes each — u8 minute delta (max observed 120), i8 height delta (max ±78 cm)
  extremes: 1 byte each  — 6-bit index gap into points + 2-bit type (PM=1, BM=2)
Both base64-encoded. 11,425 points + 1,956 extremes -> ~32 KB of base64.
"""
import base64
import datetime as dt
import json
from pathlib import Path

STATION = "60132"
BASE = dt.datetime(2026, 12, 1, 0, 0)          # local BRT, first embedded sample
WINDOW_END = dt.datetime(2028, 1, 1, 0, 0)      # exclusive


def load_events(root) -> tuple[dict, list[tuple]]:
    meta = None
    events = []
    for year in (2026, 2027):
        doc = json.loads((Path(root) / "data" / f"paranagua_{year}.json").read_text())
        md = doc["metadata"]
        assert str(md["station_id"]) == STATION, md
        meta = meta or md
        for e in doc["events"]:
            t = dt.datetime.fromisoformat(e["dt"])
            events.append((t, float(e["height_m"]), e.get("type")))
    events.sort()
    return meta, events


def filter_extremes(events, min_prominence=0.05, min_gap_min=40):
    """Drop sub-5 cm numerical wiggles from the app's raw extreme list.

    The Navy JSON flags every local extremum, including ~1 mm jitter 20 min
    apart. Real secondary highs/lows in Baía de Paranaguá (10-40 cm shallow
    water dips) survive.
    """
    cur = [e for e in events if e[2]]
    while True:
        changed = False
        out = []
        n = len(cur)
        for i, (t, h, k) in enumerate(cur):
            prev = cur[i - 1] if i else None
            nxt = cur[i + 1] if i + 1 < n else None
            dp = abs(h - prev[1]) if prev else 9.9
            dn = abs(h - nxt[1]) if nxt else 9.9
            gp = (t - prev[0]).total_seconds() / 60 if prev else 9e9
            gn = (nxt[0] - t).total_seconds() / 60 if nxt else 9e9
            keep = min(dp, dn) >= min_prominence and gp >= min_gap_min and gn >= min_gap_min
            if not keep:
                changed = True
            else:
                out.append((t, h, k))
        cur = out
        if not changed:
            return cur


def make_series(events, base=BASE, end=WINDOW_END):
    """Hourly samples + filtered official extremes, deduped, as (t, h, type)."""
    win = [(t, h, k) for (t, h, k) in events if base <= t < end]
    hourly = [(t, h) for (t, h, k) in win if not k]
    extremes = filter_extremes(win)
    samples = sorted({(t, h, "") for (t, h) in hourly} | {(t, h, k) for (t, h, k) in extremes})
    dedup = []
    for s in samples:
        if dedup and dedup[-1][0] == s[0]:
            if s[2] and not dedup[-1][2]:
                dedup[-1] = s
            continue
        dedup.append(s)
    return dedup


def pack(meta, samples, base=BASE):
    pts = [(int(round((t - base).total_seconds() / 60)), int(round(h * 100)), k)
           for t, h, k in samples]

    buf = bytearray()
    prev_t = prev_h = 0
    max_dt = max_dh = 0
    for t, h, k in pts:
        delta_t, delta_h = t - prev_t, h - prev_h
        max_dt, max_dh = max(max_dt, delta_t), max(max_dh, abs(delta_h))
        assert 0 <= delta_t < 256, (t, prev_t)
        assert -128 <= delta_h <= 127, (t, h)
        buf += bytes([delta_t, delta_h & 0xFF])
        prev_t, prev_h = t, h

    idxs = [i for i, p in enumerate(pts) if p[2]]
    gaps = [b - a for a, b in zip([-1] + idxs, idxs)]
    assert max(gaps) < 64, max(gaps)
    ebuf = bytearray()
    for gap, i in zip(gaps, idxs):
        typ = 1 if pts[i][2] == "PM" else 2
        ebuf += bytes([gap | (typ << 6)])

    # ---- round-trip check -------------------------------------------------
    t = h = 0
    dec = []
    for i in range(0, len(buf), 2):
        t += buf[i]
        dh = buf[i + 1]
        dh = dh - 256 if dh > 127 else dh
        h += dh
        dec.append((t, h))
    assert dec == [(p[0], p[1]) for p in pts], "point round-trip failed"

    idx = -1
    for b in ebuf:
        idx += b & 0x3F
        assert pts[idx][2] == ("PM" if (b >> 6) == 1 else "BM"), "extreme round-trip failed"

    data = {
        "base": base.strftime("%Y-%m-%dT%H:%M:%S-03:00"),
        "meta": {
            "stationId": str(meta["station_id"]),
            "station": meta["station_name"],
            "lat": meta.get("latitude_str") or "",
            "lon": meta.get("longitude_str") or "",
            "meanLevelM": meta.get("nivel_medio_m"),
            "tzOffset": meta.get("tz_offset", -3),
        },
        "points": base64.b64encode(bytes(buf)).decode(),
        "extremes": base64.b64encode(bytes(ebuf)).decode(),
        "count": len(pts),
        "built": dt.date.today().isoformat(),
    }
    stats = {
        "points": len(pts),
        "extremes": len(idxs),
        "bytes_points": len(buf),
        "bytes_extremes": len(ebuf),
        "kb": (len(data["points"]) + len(data["extremes"])) / 1024,
        "max_dt": max_dt,
        "max_dh": max_dh,
        "last_minute": pts[-1][0],
    }
    return data, stats
