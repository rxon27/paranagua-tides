#!/usr/bin/env python3
"""Build the self-contained Paranaguá tide page from the official DHN/CHM JSON.

Input : data/paranagua_2026.json, data/paranagua_2027.json
        (out_json/<year>/60132.json from pam.marinha.mil.br/tabuamares)
Output: index.html  (single file, data packed as base64; see tidecode.py)

Usage: python3 build.py
"""
import json
from pathlib import Path

import tidecode as T

ROOT = Path(__file__).resolve().parent


def main() -> None:
    meta, events = T.load_events(ROOT)
    samples = T.make_series(events)
    data, st = T.pack(meta, samples)
    print(f"samples {st['points']:,}  extremes {st['extremes']:,}  "
          f"{st['kb']:.1f} KB base64  (max dt {st['max_dt']} min, max dh {st['max_dh']} cm)")

    template = (ROOT / "template.html").read_text()
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    html = template.replace("__TIDE_DATA__", payload)
    (ROOT / "index.html").write_text(html)
    print(f"index.html {len(html)/1024:.0f} KB  (data {len(payload)/1024:.0f} KB)")


if __name__ == "__main__":
    main()
