# Tábua de Maré — Paranaguá (PR)

A single-file, offline tide page for **Paranaguá, Paraná, Brazil** — station
**60132 · Porto de Paranaguá — Cais Oeste**, using the official tide
predictions published by the Brazilian Navy (DHN/CHM).

- `index.html` — the whole site: ~90 KB, no external requests, works from
  `file://`, a phone, or any static host.
- `build.py` — regenerates `index.html` from the raw official payloads.
- `template.html` — page shell + JS; `build.py` injects the encoded data.
- `data/paranagua_2026.json`, `data/paranagua_2027.json` — the raw official
  station-year payloads (kept as evidence; ~800 KB each).

## What it shows

- Live panel: current predicted height (interpolated), rising/falling trend,
  next high or low with a countdown.
- Day view: 24 h curve, official highs/lows with times and heights, amplitude.
- Month view: the classic tide table — every day of the month with its events;
  click a day to open its curve. CSV export for the day or the month.
- Deep links: `#d=2027-03-04` (day) and `#m=2027-03` (month).
- Light theme by default, with a sun/moon toggle in the header (choice saved in
  `localStorage`; the OS dark preference does not override it).
- Phone layout down to 320 px: the chart is drawn at the container's real pixel
  width, so axis labels stay legible instead of shrinking; 44 px tap targets;
  16 px date field (no iOS focus zoom); no horizontal scroll.
- Print stylesheet: prints the month table with its title, without controls or
  highlight bands.

Coverage: **2026-12-01 → 2027-12-31**, all times BRT (UTC−3), heights in metres
above chart datum (zero da tábua). Station mean level: 0.9864 m.

Open it with:

```sh
xdg-open index.html
# or serve it on the LAN:
python3 -m http.server 8080
```

## Where the data comes from

The Navy's own tide-table viewer (`Tábua de Marés`, CHM/DHN) serves one JSON
file per station and year:

```
https://pam.marinha.mil.br/tabuamares/out_json/2026/60132.json
https://pam.marinha.mil.br/tabuamares/out_json/2027/60132.json
```

Each contains `metadata` (station, coordinates, mean level, tz −3) and
`events`: hourly heights plus high/low events tagged `PM` (preamar) and
`BM` (baixamar). The 2027 table was already published when this was built
(2026-12-13).

`pam.marinha.mil.br` sits behind Cloudflare, which challenges plain `curl`
and headless browsers. The files used here were fetched from a real Chromium
session (throwaway profile, CDP) by calling `fetch()` from the app's own
origin, then saved into `data/`.

## Rebuilding

```sh
python3 build.py        # reads data/*.json, writes index.html
```

The encoder is compact and lossless to the centimetre: samples are fixed-width
base36 strings (minute delta, height in cm + 50), events carry an absolute
minute and a P/B flag. 396 days fit in ~58 KB instead of ~1.6 MB of raw JSON.
`build.py` asserts a full round-trip before writing.

To extend it (e.g. 2028): drop `paranagua_2028.json` into `data/`, add the year
to the loop in `load_events()` and move `WINDOW_END`.

## Verification and caveats

- Round-trip check: decoded samples match the source to 0 cm (build-time assert).
- Independent cross-check for 13–15 Dec 2026 against a parse of the **printed**
  2026 table (tabuamare.api.br, station `pr02`): max difference **9 min / 3 cm**,
  consistent with the printed table's rounding. Same events, same station.
- The Navy JSON flags every numerical local extremum, including ~1 mm wiggles
  20–30 min apart. `build.py` drops extrema with prominence < 5 cm or with a
  neighbour closer than 40 min. Real secondary highs/lows in Baía de Paranaguá
  (10–40 cm shallow-water dips, common on 5–8 event days) are kept.
- The curve is linear interpolation between hourly samples plus the official
  extrema. Between points it can differ from the Navy app's PCHIP curve by a
  few millimetres; event times/heights are the official values.
- Fixed UTC−3 (Brazil has had no DST since 2019). The page states its source
  and is **not** a substitute for the official table for navigation.
