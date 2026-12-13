#!/usr/bin/env python3
"""Build the self-contained Paranaguá tide page from the official DHN/CHM JSON.

Input : data/paranagua_2026.json, data/paranagua_2027.json
        (out_json/<year>/60132.json from pam.marinha.mil.br/tabuamares)
Output: index.html  (single file, data embedded as compact base36 strings)

Usage: python3 build.py
"""
import json
import math
import datetime as dt
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = dt.datetime(2026, 12, 1, 0, 0)          # local BRT, first embedded sample
WINDOW_END = dt.datetime(2028, 1, 1, 0, 0)      # exclusive
STATION = "60132"

B36 = "0123456789abcdefghijklmnopqrstuvwxyz"


def b36(n: int, width: int) -> str:
    out = []
    for _ in range(width):
        out.append(B36[n % 36])
        n //= 36
    assert n == 0, f"value too large for {width} chars"
    return "".join(reversed(out))


def load_events() -> tuple[dict, list[tuple]]:
    meta = None
    events = []
    for year in (2026, 2027):
        doc = json.loads((ROOT / "data" / f"paranagua_{year}.json").read_text())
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


def main() -> None:
    meta, events = load_events()
    win = [(t, h, k) for (t, h, k) in events if BASE <= t < WINDOW_END]
    hourly = [(t, h) for (t, h, k) in win if not k]
    extremes = filter_extremes(win)

    # samples = hourly points + official extremes (keeps peaks exact)
    samples = sorted({(t, h) for (t, h) in hourly} | {(t, h) for (t, h, k) in extremes})
    # drop duplicates that only differ by height at the same minute
    dedup = []
    for t, h in samples:
        if dedup and dedup[-1][0] == t:
            continue
        dedup.append((t, h))
    samples = dedup

    assert samples[0][0] == BASE, samples[0]
    t_str, h_str = [], []
    prev_min = 0
    for t, h in samples:
        minute = int(round((t - BASE).total_seconds() / 60))
        cm = int(round(h * 100))
        delta = minute - prev_min
        assert 0 <= delta < 1296, (t, delta)
        assert 0 <= cm + 50 < 1296, (t, cm)
        t_str.append(b36(delta, 2))
        h_str.append(b36(cm + 50, 2))
        prev_min = minute
    last_min = prev_min

    e_t, e_h, e_k = [], [], []
    for t, h, k in extremes:
        minute = int(round((t - BASE).total_seconds() / 60))
        e_t.append(b36(minute, 4))
        e_h.append(b36(int(round(h * 100)) + 50, 2))
        e_k.append(k[0])  # P or B

    data = {
        "base": BASE.strftime("%Y-%m-%dT%H:%M:%S-03:00"),
        "lastMinute": last_min,
        "meta": {
            "stationId": str(meta["station_id"]),
            "station": meta["station_name"],
            "lat": meta.get("latitude_str") or "",
            "lon": meta.get("longitude_str") or "",
            "meanLevelM": meta.get("nivel_medio_m"),
            "tzOffset": meta.get("tz_offset", -3),
        },
        "samples": {"t": "".join(t_str), "h": "".join(h_str)},
        "extremes": {"t": "".join(e_t), "h": "".join(e_h), "k": "".join(e_k)},
        "built": dt.date.today().isoformat(),
    }

    # ---- round-trip check -------------------------------------------------
    acc = 0
    decoded = []
    for i in range(len(data["samples"]["t"]) // 2):
        acc += int(data["samples"]["t"][2 * i:2 * i + 2], 36)
        decoded.append((acc, int(data["samples"]["h"][2 * i:2 * i + 2], 36) - 50))
    assert len(decoded) == len(samples)
    worst = 0.0
    for (t, h), (m, cm) in zip(samples, decoded):
        assert int(round((t - BASE).total_seconds() / 60)) == m
        worst = max(worst, abs(h * 100 - cm))

    # extremes round-trip
    for i, (t, h, k) in enumerate(extremes):
        m = int(data["extremes"]["t"][4 * i:4 * i + 4], 36)
        c = int(data["extremes"]["h"][2 * i:2 * i + 2], 36) - 50
        assert m == int(round((t - BASE).total_seconds() / 60)), (i, m)
        assert c == int(round(h * 100)), (i, c)
        assert data["extremes"]["k"][i] == k[0], i
    print(f"samples {len(samples):,}  extremes {len(extremes):,}  "
          f"last minute {last_min:,} (~{last_min/1440:.0f} days)  max cm round-trip {worst:.0f}")

    template = (ROOT / "template.html").read_text()
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    html = template.replace("__TIDE_DATA__", payload)
    (ROOT / "index.html").write_text(html)
    print(f"index.html {len(html)/1024:.0f} KB  (data {len(payload)/1024:.0f} KB)")


if __name__ == "__main__":
    main()
