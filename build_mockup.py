#!/usr/bin/env python3
"""Build mockup.html: three compact mobile layouts on the real data.

Uses the same dense encoding as the main page (see tidecode.py).

Input : data/paranagua_2026.json, data/paranagua_2027.json
Output: mockup.html
"""
import json
from pathlib import Path

import tidecode as T

ROOT = Path(__file__).resolve().parent


def main():
    meta, events = T.load_events(ROOT)
    samples = T.make_series(events)
    data, st = T.pack(meta, samples)
    print(f"points {st['points']:,}  payload {st['bytes_points']:,} B + {st['bytes_extremes']:,} B  "
          f"base64 {st['kb']:.1f} KB  (max dt {st['max_dt']} min, max dh {st['max_dh']} cm)")

    template = (ROOT / "mockup_template.html").read_text()
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    html = template.replace("__TIDE_DATA__", payload).replace("__DATA_KB__", f"{st['kb']:.0f}")
    (ROOT / "mockup.html").write_text(html)
    print(f"mockup.html {len(html)/1024:.0f} KB")


if __name__ == "__main__":
    main()
