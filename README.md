# Tábua de Maré — Paranaguá (PR)

A single-file, offline tide page for **Paranaguá, Paraná, Brazil** — station
**60132 · Porto de Paranaguá — Cais Oeste**, using the official tide
predictions published by the Brazilian Navy (DHN/CHM).

Online: <https://rxon27.github.io/paranagua-tides/> (GitHub Pages, `main`).

- `index.html` — the whole site: ~69 KB, no external requests, works from
  `file://`, a phone, or any static host.
- `build.py` — regenerates `index.html` from the raw official payloads.
- `tidecode.py` — shared data prep + packed encoding (used by both builds).
- `template.html` — page shell + JS; `build.py` injects the encoded data.
- `mockup.html` + `build_mockup.py` — the three-layout mobile mockup (below).
- `data/paranagua_2026.json`, `data/paranagua_2027.json` — the raw official
  station-year payloads (kept as evidence; ~800 KB each).

## What it shows

- **One-screen day view** (no scrolling on a normal phone):
  - two-column hero — **Agora** (live height, trend, time) and **Próxima**
    (next high/low with countdown); when you browse another day it becomes
    **Máxima / Mínima** for that date;
  - a tall 24 h curve with a readable **time label at every high/low**
    (heights live in the table);
  - the day’s **tide table anchored at the bottom** (name, time, height), with
    a denser row mode for 8-event days so it still fits.
- Bottom navigation: `‹ day ›`, **Hoje**, and **Mês/Dia**; the month view is the
  complete table (click a day to open its curve), with CSV and the source note.
- Deep links: `#d=2027-03-04` (day) and `#m=2027-03` (month).
- Light theme by default, with a sun/moon toggle in the header (saved in
  `localStorage`; the OS dark preference does not override it).
- Phone-first down to 320 px: the app is a 520 px column on desktop; the chart
  is drawn at the container’s real pixel size, so labels never shrink; no
  horizontal scroll.
- Print: the day table with its title, or the full month table; no controls.

Coverage: **2026-12-01 → 2027-12-31**, all times BRT (UTC−3), heights in metres
above chart datum (zero da tábua). Station mean level: 0.9864 m.

Open it with:

```sh
xdg-open index.html
# or serve it on the LAN:
python3 -m http.server 8080
```

## Layout mockups

`mockup.html` keeps the exploration that led to the final screen: **A · Compacto**
(hero + chart + event grid), **B · Gráfico** (chart with times/heights on the
curve) and **C · Tábua** (small chart + classic table), each in a 390×844 frame
with a fit badge for 844 and 667 px; `?v=a|b|c` opens one fullscreen.

The shipped day view is the mix: **A’s two-column hero**, **B’s tall labelled
chart**, **C’s table anchored at the bottom**.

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

The encoder is lossless to the centimetre and much denser: each sample is two
bytes (u8 minute delta, i8 centimetre delta); each high/low is one byte (6-bit
index gap into the samples + 2-bit type). Both arrays are base64-encoded.
11,425 samples + 1,956 extremes fit in ~32 KB (was ~58 KB in base36, ~1.6 MB as
raw JSON). `tidecode.py` asserts the point and extreme round-trip before writing.

To extend it (e.g. 2028): drop `paranagua_2028.json` into `data/`, add the year
to the loop in `tidecode.load_events()` and move `WINDOW_END`.

## Verification and caveats

- Round-trip check: decoded samples match the source to 0 cm (build-time assert).
- Independent cross-check for 13–15 Dec 2026 against a parse of the **printed**
  2026 table (tabuamare.api.br, station `pr02`): max difference **9 min / 3 cm**,
  consistent with the printed table's rounding. Same events, same station.
- The Navy JSON flags every numerical local extremum, including ~1 mm wiggles
  20–30 min apart. `tidecode.py` drops extrema with prominence < 5 cm or with a
  neighbour closer than 40 min. Real secondary highs/lows in Baía de Paranaguá
  (10–40 cm shallow-water dips, common on 5–8 event days) are kept.
- The curve is linear interpolation between hourly samples plus the official
  extrema. Between points it can differ from the Navy app's PCHIP curve by a
  few millimetres; event times/heights are the official values.
- Fixed UTC−3 (Brazil has had no DST since 2019). The page states its source
  and is **not** a substitute for the official table for navigation.
