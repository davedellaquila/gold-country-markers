#!/usr/bin/env python3
"""Generate the browsable collections for the Gold Country Markers Catalogue.

Reads the 8 staged county JSON files and writes, into this repo:
  <county-slug>/index.html        - the county's marker list (search + family filter)
  <county-slug>/<marker-slug>.html - one detail page per marker (1,305)

It also makes three surgical additions to the summary page (index.html),
each guarded so re-running is safe:
  1. county names in the §6 ledger table link to their list pages
  2. a "§9 Browse the collections" section with one card per county
  3. a "Details ->" link in each summary-map popup (only if every map
     point matches exactly one record on (coords, name); otherwise skipped)

Run:  python3 build_collections.py
"""
import datetime
import html
import json
import re
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parent
DATA = Path.home() / "workspace/goals/event-manager/hidden_files/event-buddy/staged-locations"

# First (marker/plaque) photo per marker, harvested from HMdb by
# harvest_photos.py: {hmdbId: {photoUrl, credit, caption}}. The photos
# are hotlinked from HMdb, never copied; the credit prints underneath.
PHOTOS_FILE = REPO / "photos.json"
PHOTOS = {}
if PHOTOS_FILE.exists():
    PHOTOS = {str(k): v for k, v in json.loads(PHOTOS_FILE.read_text()).items()}


def photo_for(r):
    return PHOTOS.get(str(r["hmdbId"]))

COUNTY_ORDER = ["El Dorado", "Nevada", "Placer", "Amador",
                "Tuolumne", "Calaveras", "Mariposa", "Sierra"]

# markerType value in the records -> (display label, colour, filter key)
FAMILIES = {
    "California Historical Landmark": ("State landmark (CHL)", "#b8860b", "chl"),
    "E Clampus Vitus":                ("E Clampus Vitus", "#9a3b26", "ecv"),
    "Native Sons/Daughters":          ("Native Sons/Daughters", "#2e5e4e", "ns"),
    "County/Local":                   ("County / Local", "#31597f", "county"),
    "Other organization":             ("Other organizations", "#8a8378", "other"),
}

BASE_CSS = """
  :root { --paper:#faf6ee; --ink:#2b2620; --muted:#6f6656; --rule:#d8cfba; --accent:#9a3b26; --gold:#b8860b; color-scheme:light dark; }
  * { box-sizing:border-box; }
  body { margin:0; background:var(--paper); color:var(--ink); font-family:Georgia,'Times New Roman',serif; line-height:1.55; }
  .wrap { max-width:860px; margin:0 auto; padding:0 18px 48px; }
  header { text-align:center; padding:34px 0 18px; border-bottom:3px double var(--ink); }
  .kicker { font-family:Helvetica,Arial,sans-serif; font-size:12px; letter-spacing:2.5px; text-transform:uppercase; color:var(--accent); margin:0 0 8px; }
  h1 { font-size:clamp(26px,6vw,40px); margin:0 0 8px; line-height:1.15; }
  .sub { color:var(--muted); font-style:italic; margin:0; font-size:clamp(15px,3.5vw,18px); }
  h2 { font-size:22px; margin:30px 0 4px; border-bottom:1px solid var(--rule); padding-bottom:6px; }
  a { color:var(--accent); }
  .crumbs { font-family:Helvetica,Arial,sans-serif; font-size:13.5px; padding:14px 0 0; }
  .crumbs a { text-decoration:none; }
  .crumbs a:hover { text-decoration:underline; }
  .badges { margin:12px 0 2px; display:flex; flex-wrap:wrap; gap:6px; justify-content:center; }
  .badge { font-family:Helvetica,Arial,sans-serif; font-size:12px; letter-spacing:.4px; border:1px solid var(--rule); background:#fffdf8; border-radius:20px; padding:3px 10px; }
  .badge .dot { display:inline-block; width:9px; height:9px; border-radius:50%; margin-right:6px; }
  .badge.chl { border-color:var(--gold); color:#7a5c06; font-weight:bold; }
  .note { background:#fffdf8; border:1px solid var(--rule); border-radius:6px; padding:14px 16px; margin:14px 0; }
  .note h3 { margin:0 0 4px; font-size:16px; }
  .note p { margin:0; }
  .flag { border-left:3px solid var(--accent); padding:2px 0 2px 14px; margin:14px 0; }
  .flag h3 { margin:0 0 2px; font-size:16px; }
  .flag p { margin:0; }
  .plaque { background:#fffdf8; border:1px solid var(--rule); border-radius:6px; padding:16px 18px; margin:12px 0; font-size:16.5px; }
  .plaque p { margin:0 0 10px; }
  .plaque p:last-child { margin-bottom:0; }
  .partial-tag { font-family:Helvetica,Arial,sans-serif; font-size:12px; letter-spacing:1px; text-transform:uppercase; color:var(--accent); margin:0 0 8px; }
  #minimap { height:280px; border:1px solid var(--rule); border-radius:6px; margin:12px 0 4px; z-index:0; }

  /* Map legend (Dave, Jan 1, 2027): mirrors the Places pages' legend
     control — collapsed Legend button on every map; the panel explains
     this map's own marks, then the base-map symbols. */
  .map-legend-btn{height:34px;border:1px solid var(--rule);background:#fffdf8;color:#2b2620;font-size:13px;font-weight:700;line-height:1;cursor:pointer;border-radius:8px;box-shadow:0 1px 5px rgba(0,0,0,.35);display:flex;align-items:center;justify-content:center;padding:0 10px}
  #map .map-legend-btn{height:44px;font-size:15px;border-radius:12px}
  .map-legend-panel{margin-top:8px;width:248px;max-width:74vw;background:#fffdf8;color:#2b2620;border:1px solid var(--rule);border-radius:12px;box-shadow:0 6px 22px rgba(0,0,0,.32);padding:10px 12px 11px;font-size:13px;line-height:1.35}
  .map-legend-panel[hidden]{display:none}
  .map-legend-head{display:flex;align-items:center;justify-content:space-between;font-weight:800;font-size:14px;margin-bottom:6px}
  .map-legend-x{border:0;background:transparent;color:#2b2620;font-size:17px;line-height:1;cursor:pointer;padding:2px 4px}
  .map-legend-sec{font-weight:700;font-size:11px;letter-spacing:.06em;text-transform:uppercase;color:#6f6656;margin:8px 0 4px}
  .map-legend-row{display:flex;align-items:center;gap:9px;padding:2.5px 0}
  .map-legend-sw{flex:0 0 36px;width:36px;height:24px;border-radius:5px;overflow:hidden;display:flex;align-items:center;justify-content:center;background:#fffdf8}
  .map-legend-sw svg{display:block}
  #minimap .map-legend-panel{max-height:246px;overflow-y:auto}
  .map-legend-note{margin-top:8px;font-size:12px;color:#6f6656}
  .coords { font-variant-numeric:tabular-nums; }
  footer { border-top:3px double var(--ink); margin-top:36px; padding-top:14px; color:var(--muted); font-size:14px; text-align:center; }
  /* county list pages */
  .fambreak { display:flex; flex-wrap:wrap; gap:6px 16px; font-family:Helvetica,Arial,sans-serif; font-size:13px; margin:14px 0 4px; }
  .fambreak .dot { display:inline-block; width:10px; height:10px; border-radius:50%; margin-right:6px; }
  .filters { margin:16px 0 6px; }
  .filters input { width:100%; font-size:16px; font-family:Helvetica,Arial,sans-serif; padding:10px 12px; border:1px solid var(--rule); border-radius:6px; background:#fffdf8; color:var(--ink); }
  .fbtns { display:flex; flex-wrap:wrap; gap:6px; margin-top:8px; }
  .fbtn { font-family:Helvetica,Arial,sans-serif; font-size:13px; border:1px solid var(--rule); background:#fffdf8; color:var(--ink); border-radius:20px; padding:5px 12px; cursor:pointer; }
  .fbtn.on { background:var(--ink); color:var(--paper); border-color:var(--ink); }
  .fbtn .fcount { opacity:.72; font-weight:600; }
  /* Places UX parity (Dec 13, 2026): zero-count pills quieted, search
     clear button, Near me controls, empty state with escapes. */
  .fbtn.zero { opacity:.55; }
  .fbtn.zero.on { opacity:1; }
  .searchwrap { position:relative; }
  .filters .searchwrap input { padding-right:46px; }
  .clear-q { position:absolute; top:50%; right:8px; transform:translateY(-50%); width:30px; height:30px; border:1px solid var(--rule); border-radius:50%; background:#fffdf8; color:var(--muted); font-size:14px; line-height:1; cursor:pointer; display:none; padding:0; }
  .searchwrap.has-q .clear-q { display:block; }
  #q::-webkit-search-cancel-button,#q::-webkit-search-decoration{-webkit-appearance:none;appearance:none;display:none}
  .nearbar { display:flex; flex-wrap:wrap; gap:7px; margin-top:10px; }
  .nearmsg { font-family:Helvetica,Arial,sans-serif; font-size:13.5px; color:var(--accent); margin:8px 0 0; }
  .mrow .dist { color:var(--accent); font-weight:700; }
  .emptystate { border:1px dashed var(--rule); border-radius:10px; padding:22px 18px; text-align:center; font-family:Helvetica,Arial,sans-serif; margin-top:14px; }
  .emptystate h2 { font-size:19px; margin:0 0 6px; }
  .emptystate p { color:var(--muted); margin:0 0 12px; }
  .emptystate .escapes { display:flex; flex-wrap:wrap; gap:8px; justify-content:center; }
  .emptystate .escapes button { border:1px solid var(--rule); background:#fffdf8; border-radius:999px; padding:8px 14px; min-height:38px; font-size:13.5px; font-weight:600; cursor:pointer; font-family:inherit; color:var(--ink); }
  /* favorites (Dave, Dec 6, 2026): the saved-stars mechanism the events
     viewer and Places carry, in the catalogue's own dress — a star on
     every row, an on-device saved set shared across the catalogue's
     pages (same origin, keyed by marker slug), and a ★ Saved toggle
     beside the family pills. */
  .fav { flex:none; margin-left:auto; font-size:21px; line-height:1; color:var(--muted); cursor:pointer; padding:6px 4px; }
  .fav.on { color:var(--gold); }
  .fav:focus-visible { outline:2px solid var(--gold); outline-offset:2px; }
  .favbtn[aria-pressed="true"] { background:var(--ink); color:var(--paper); border-color:var(--ink); }
  .showing { font-family:Helvetica,Arial,sans-serif; font-size:12.5px; color:var(--muted); margin:8px 0 0; }
  /* minimized filter panel (Dave, Dec 6, 2026 — the fleet scroll model,
     first settled on the Places pages): the filter block lives in the
     flow and scrolls away naturally; this fixed panel slides down over
     the top edge once the block has scrolled past, and slides away as
     it returns. The block itself never resizes. */
  .minibar { display:flex; position:fixed; top:max(8px, env(safe-area-inset-top)); left:50%; transform:translate(-50%,-130%); width:min(824px, calc(100% - 36px)); z-index:55; align-items:center; gap:10px; background:transparent; border:1px solid transparent; border-radius:999px; padding:9px 8px 9px 16px; font-family:Helvetica,Arial,sans-serif; font-size:14px; color:var(--ink); cursor:pointer; text-align:left; min-height:44px; box-shadow:none; pointer-events:none; transition:transform .24s ease; }
  .minibar.show { transform:translate(-50%,0); pointer-events:auto; }
  .minibar-text { flex:1 1 auto; display:flex; align-items:center; gap:6px; white-space:nowrap; overflow:hidden; font-weight:600; background:transparent; border:none; padding:0; box-shadow:none; min-width:0; }
  .mb-pill { border:1px solid var(--rule); background:#fffdf8; color:var(--ink); border-radius:20px; padding:5px 12px; font:inherit; font-size:13px; cursor:pointer; white-space:nowrap; box-shadow:0 2px 8px rgba(0,0,0,.20); }
  .mb-pill { display:inline-flex; align-items:center; min-width:0; }
  .pill-label { min-width:0; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.mb-pill .car { flex:none; margin-left:6px; font-size:0; line-height:0; display:inline-flex; align-items:center; justify-content:center; width:15px; height:15px; }
  .mb-pill .car::after { content:''; display:block; width:8px; height:8px; border-right:2.4px solid currentColor; border-bottom:2.4px solid currentColor; border-radius:1.5px; transform:rotate(45deg); margin-top:-3.5px; }
  .mb-pill .pillx { flex:none; }
  .mb-extras { display:inline-flex; align-items:center; min-width:0; }
  .mb-extras .pillx { flex:none; }
  .mb-pill.on { border-color:var(--accent); }
  .mb-pill.open { outline:2px solid var(--accent); outline-offset:-2px; }

  .pillx { display:inline-flex; align-items:center; justify-content:center; width:21px; height:21px; margin-left:7px; border:1.5px solid currentColor; border-radius:50%; font-size:11px; line-height:1; font-weight:700; vertical-align:middle; cursor:pointer; flex:none; opacity:.8; }
  .pillx:hover { opacity:1; }
  .mb-extras { background:#fffdf8; border:1px solid var(--rule); border-radius:20px; padding:5px 12px; box-shadow:0 2px 8px rgba(0,0,0,.20); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; font-size:13px; }
  #mb-menu { position:absolute; top:calc(100% + 8px); left:0; right:auto; width:max-content; max-width:100%; max-height:52vh; overflow-y:auto; overflow-x:hidden; box-sizing:border-box; -webkit-mask-image:none; mask-image:none; background:#fffdf8; border:1px solid var(--rule); border-radius:14px; box-shadow:0 10px 30px rgba(0,0,0,.25); padding:6px; z-index:70; text-align:left; }
  #mb-menu[hidden] { display:none; }
  .mb-item { display:flex; align-items:center; gap:8px; width:100%; box-sizing:border-box; border:none; background:none; color:var(--ink); font:inherit; font-size:14.5px; padding:9px 10px; border-radius:9px; cursor:pointer; text-align:left; min-height:40px; }
  .mb-item:hover { background:var(--paper); }
  .mb-item .fi-label { flex:1 1 auto; }
  
  .mb-item .fi-check { color:var(--accent); font-weight:700; }
  .mb-item.sel { font-weight:700; }
  .mb-item.zero { opacity:.55; }
  .minibar-cta { flex:none; display:inline-flex; align-items:center; gap:6px; font-weight:700; color:var(--ink); border:1px solid var(--rule); border-radius:20px; padding:5px 12px; background:var(--paper); box-shadow:0 2px 8px rgba(0,0,0,.20); font-size:13px; }
  @media (max-width:560px) { .minibar { gap:6px; padding-left:8px; padding-right:6px; } }
  .minibar-n { background:var(--ink); color:var(--paper); border-radius:999px; padding:0 7px; font-size:12px; line-height:18px; }
  .minibar.fs-fit1 .minibar-text { font-size:12.5px; }
  .minibar.fs-fit2 .minibar-text { font-size:11px; }
  /* Scrolling mini-bar trial (Dave, Dec 28, 2026): the pill row scrolls
     sideways at full label size instead of truncating; a soft fade marks
     whichever edge hides more pills, and the next pill peeks at the cut.
     The Filters CTA stays pinned outside the scroller. */
  .minibar-text { overflow-x:auto; overflow-y:hidden; scrollbar-width:none; -webkit-overflow-scrolling:touch; }
  .minibar-text::-webkit-scrollbar { display:none; }
  .minibar-text .mb-pill, .minibar-text .mb-extras { flex:none; }
  .minibar-text .pill-label { overflow:visible; text-overflow:clip; }
  .minibar-text.fade-r { -webkit-mask-image:linear-gradient(to right,#000 calc(100% - 26px),transparent); mask-image:linear-gradient(to right,#000 calc(100% - 26px),transparent); }
  .minibar-text.fade-l { -webkit-mask-image:linear-gradient(to right,transparent,#000 26px); mask-image:linear-gradient(to right,transparent,#000 26px); }
  .minibar-text.fade-lr { -webkit-mask-image:linear-gradient(to right,transparent,#000 26px,#000 calc(100% - 26px),transparent); mask-image:linear-gradient(to right,transparent,#000 26px,#000 calc(100% - 26px),transparent); }

  @media (prefers-reduced-motion: reduce) { .minibar { transition:none; } }
  a.mrow { display:block; text-decoration:none; color:var(--ink); border-bottom:1px solid var(--rule); padding:10px 4px; }
  a.mrow:hover { background:#fffdf8; }
  a.mrow .nm { font-size:17px; }
  a.mrow .meta { font-family:Helvetica,Arial,sans-serif; font-size:12.5px; color:var(--muted); margin-top:2px; }
  a.mrow .meta .dot { display:inline-block; width:9px; height:9px; border-radius:50%; margin-right:5px; }
  .chltag { color:#7a5c06; font-weight:bold; }
  .hidden { display:none; }
  /* must out-specify a.mrow's display (0,1,1) or filtered rows never hide */
  a.mrow.hidden { display:none; }
  /* plaque photos (hotlinked from HMdb, credit underneath) */
  .plaque-photo { margin:18px 0 4px; text-align:center; }
  .plaque-photo img { max-width:100%; height:auto; max-height:540px; border:1px solid var(--rule); border-radius:6px; background:#fffdf8; }
  .plaque-photo figcaption { font-family:Helvetica,Arial,sans-serif; font-size:12.5px; color:var(--muted); margin-top:6px; }
  .plaque-photo img { cursor:zoom-in; }
  /* full-screen photo viewer — the inherited newspaper standard (Dave, Nov 3, 2026):
     tap a photo -> full-screen overlay, caption beneath, close via the 56px
     close button / backdrop tap / Esc; prev/next + position count when the
     page's photo group has more than one photo. Dark in both colour modes. */
  .lb { position:fixed; inset:0; z-index:60; background:rgba(12,10,8,.94); display:flex; flex-direction:column; align-items:center; justify-content:center; padding:18px; box-sizing:border-box; }
  .lb[hidden] { display:none; }
  .lb img { max-width:100%; max-height:calc(100vh - 140px); object-fit:contain; border-radius:4px; }
  .lb-cap { color:#e8e0cf; font-family:Helvetica,Arial,sans-serif; font-size:14px; text-align:center; margin:12px 8px 0; max-width:720px; }
  .lb-count { color:#b8ab8f; font-family:Helvetica,Arial,sans-serif; font-size:12.5px; margin-top:4px; min-height:1em; }
  .lb-close { position:absolute; top:10px; right:12px; width:56px; height:56px; border:none; border-radius:50%; background:rgba(255,255,255,.12); color:#fff; font-size:26px; line-height:1; cursor:pointer; }
  .lb-nav { position:absolute; top:50%; transform:translateY(-50%); width:48px; height:48px; border:none; border-radius:50%; background:rgba(255,255,255,.12); color:#fff; font-size:26px; line-height:1; cursor:pointer; }
  .lb-prev { left:10px; }
  .lb-next { right:10px; }
  a.mrow { display:flex; align-items:center; gap:12px; }
  a.mrow img.thumb { width:56px; height:56px; object-fit:cover; border-radius:6px; border:1px solid var(--rule); flex:0 0 auto; background:#fffdf8; }
  a.mrow .txt { flex:1; min-width:0; }
  /* dark mode — driven by the visitor's system setting (Dave, Nov 16, 2026).
     Light theme above is untouched; here the palette variables swap and the
     hard-coded light surfaces follow. Captions/pills ride the variables. */
  @media (prefers-color-scheme: dark) {
    :root { --paper:#16130f; --ink:#ede4d3; --muted:#a79b85; --rule:#453d2f; --accent:#e08a6d; --gold:#d9a92c; }
    .badge, .note, .plaque, .filters input, .fbtn { background:#221e18; }
    .mb-pill, .mb-extras { background:#221e18; }
    #mb-menu { background:#221e18; }
    .badge.chl, .chltag { color:var(--gold); }
    a.mrow:hover { background:#221e18; }
    .plaque-photo img, a.mrow img.thumb { background:#221e18; }
  }
"""


def snorm(s):
    s = (s or '').lower().replace('\u2018', "'").replace('\u2019', "'").replace("'", '')
    s = s.replace('&', ' and ')
    for ch in '-./':
        s = s.replace(ch, ' ')
    return ' '.join(s.split())

def esc(s):
    return html.escape(str(s), quote=True)


def county_slug(name):
    return name.lower().replace(" ", "-")


def load_records():
    counties = {}
    for county in COUNTY_ORDER:
        f = DATA / f"markers-{county.lower().replace(' ', '-')}-county-staged.json"
        recs = json.loads(f.read_text())
        # browsable list: alphabetical by name
        recs.sort(key=lambda r: r["name"].lower())
        counties[county] = recs
    return counties


BUILD_STAMP = datetime.datetime.now().strftime("%Y%m%d%H%M")


def head(title, desc, leaflet=False):
    leaf = '<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">\n' if leaflet else ""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
{leaf}<style>{BASE_CSS}</style>
<script async src="https://visitor-counter.dave-5d7.workers.dev/beacon.js" data-site="gold-country-markers"></script>
<script>window.__GC_BUILD__='{BUILD_STAMP}';</script>
<script async src="/update-check.js"></script>
</head>
<body>
<div class="wrap">
"""


def badges_html(r):
    label, color, _ = FAMILIES[r["markerType"]]
    out = [f'<span class="badge"><span class="dot" style="background:{color}"></span>{esc(label)}</span>']
    if r.get("chlNumber") not in (None, ""):
        out.append(f'<span class="badge chl">California Historical Landmark No. {esc(r["chlNumber"])}</span>')
    out.append(f'<span class="badge">{esc(r["county"])} County</span>')
    return '<div class="badges">' + "".join(out) + "</div>"


def detail_page(r, cslug):
    label, color, _ = FAMILIES[r["markerType"]]
    lat, lon = r["latitude"], r["longitude"]
    art = "an" if label[0].lower() in "aeiou" else "a"
    parts = [head(f'{r["name"]} — {r["county"]} County · Reading the Roadside',
                  f'{r["name"]}: {art} {label} marker in {r["city"]}, {r["county"]} County — its location and the words on its face.',
                  leaflet=True)]
    parts.append(f"""<p class="crumbs"><a href="../index.html">&larr; The catalogue</a> &nbsp;·&nbsp; <a href="index.html">&larr; {esc(r['county'])} County markers</a></p>
<header>
  <p class="kicker">Gold Country · {esc(r['county'])} County</p>
  <h1>{esc(r['name'])}</h1>
  {badges_html(r)}
</header>
""")
    photo = photo_for(r)
    if photo and photo.get("photoUrl"):
        credit = (photo.get("credit") or "").strip()
        credit_html = f"{esc(credit)} · " if credit else ""
        alt = r["name"]
        cap = (photo.get("caption") or "").strip()
        cap_full = cap + (f" — {credit}" if credit and cap else credit) or alt
        parts.append(f"""
<figure class="plaque-photo">
  <img src="{esc(photo['photoUrl'])}" alt="Photograph of the {esc(alt)} marker" loading="lazy" data-cap="{esc(cap_full)}">
  <figcaption>{credit_html}Photo via the <a href="{esc(r['hmdbUrl'])}">Historical Marker Database</a></figcaption>
</figure>
<div class="lb" id="lb" hidden role="dialog" aria-label="Photo viewer">
  <button class="lb-close" id="lbClose" aria-label="Close">&times;</button>
  <button class="lb-nav lb-prev" id="lbPrev" aria-label="Previous photo">&lsaquo;</button>
  <img id="lbImg" src="" alt="">
  <p class="lb-cap" id="lbCap"></p>
  <p class="lb-count" id="lbCount"></p>
  <button class="lb-nav lb-next" id="lbNext" aria-label="Next photo">&rsaquo;</button>
</div>
<script>
(function() {{
  var imgs = Array.prototype.slice.call(document.querySelectorAll('.plaque-photo img'));
  if (!imgs.length) return;
  var lb = document.getElementById('lb'), big = document.getElementById('lbImg'),
      cap = document.getElementById('lbCap'), count = document.getElementById('lbCount'),
      prev = document.getElementById('lbPrev'), next = document.getElementById('lbNext'), i = 0;
  function show(n) {{
    i = (n + imgs.length) % imgs.length;
    big.src = imgs[i].src; big.alt = imgs[i].alt;
    cap.textContent = imgs[i].getAttribute('data-cap') || imgs[i].alt;
    var multi = imgs.length > 1;
    count.textContent = multi ? (i + 1) + ' of ' + imgs.length : '';
    prev.style.display = next.style.display = multi ? '' : 'none';
  }}
  function open(n) {{ show(n); lb.hidden = false; document.body.style.overflow = 'hidden'; }}
  function close() {{ lb.hidden = true; document.body.style.overflow = ''; }}
  imgs.forEach(function(im, n) {{ im.addEventListener('click', function() {{ open(n); }}); }});
  document.getElementById('lbClose').addEventListener('click', close);
  prev.addEventListener('click', function(e) {{ e.stopPropagation(); show(i - 1); }});
  next.addEventListener('click', function(e) {{ e.stopPropagation(); show(i + 1); }});
  lb.addEventListener('click', function(e) {{ if (e.target === lb) close(); }});
  document.addEventListener('keydown', function(e) {{
    if (lb.hidden) return;
    if (e.key === 'Escape') close();
    if (e.key === 'ArrowLeft') show(i - 1);
    if (e.key === 'ArrowRight') show(i + 1);
  }});
}})();
</script>""")
    parts.append(f"""
<h2>Where it stands</h2>
<p>{esc(r['address'])}</p>
<p class="coords"><strong>Coordinates:</strong> {lat:.6f}, {lon:.6f} &nbsp;·&nbsp; <a href="https://www.google.com/maps?q={lat},{lon}">View on map &rarr;</a></p>""")
    if not r.get("coordinatesVerified"):
        parts.append("""<div class="flag"><h3>Coordinates approximate</h3>
<p>These coordinates stand approximate, exactly as the contributor published them — the one record in the
catalogue whose position could not be page-verified. Treat the pin as close, not exact.</p></div>""")
    if r.get("ecvChapter"):
        parts.append(f"<p><strong>Erected by:</strong> {esc(r['ecvChapter'])}</p>")
    parts.append('<div id="minimap"></div>')

    # plaque text
    txt = (r.get("short_description") or "").strip()
    paras = [p.replace("\n", " ").strip() for p in re.split(r"\n\s*\n", txt) if p.strip()]
    if not paras and txt:
        paras = [txt.replace("\n", " ")]
    if paras:
        partial = r.get("plaqueTextType") == "partial"
        tag = '<p class="partial-tag">Partial transcription — the catalogue holds only part of the inscription, kept as found</p>' if partial else ""
        body = "".join(f"<p>{esc(p)}</p>" for p in paras)
        parts.append(f"""
<h2>The words on the plaque</h2>
<div class="plaque">{tag}{body}</div>""")

    # catalogue note (possibleDuplicateOf)
    dup = r.get("possibleDuplicateOf")
    if dup:
        if len(dup) < 60 and "." not in dup:
            note = (f"This marker stands at the same spot as the &ldquo;{esc(dup)}&rdquo; point of interest "
                    "already staged in Dave&rsquo;s locations catalogue. The two are flagged to be merged "
                    "when the catalogue takes its permanent home &mdash; not listed twice.")
        else:
            note = esc(dup)
        parts.append(f"""
<div class="note"><h3>A note on this marker</h3><p>{note}</p></div>""")

    src = (f'Catalogued from the <a href="{esc(r["hmdbUrl"])}">Historical Marker Database</a> '
           f'(marker No. {esc(r["hmdbId"])})')
    if r.get("chlNumber") not in (None, "") or r["markerType"] == "California Historical Landmark":
        src += ", cross-checked against the California Office of Historic Preservation&rsquo;s landmark lists."
    else:
        src += "."
    parts.append(f"""
<h2>Source</h2>
<p>{src}</p>

<footer>Reading the Roadside · The Gold Country Markers Catalogue · Compiled Nov 16, 2026 · From the <a href="https://fiddletowngazette.com/">Fiddletown Gazette</a><br>
<a href="index.html">{esc(r['county'])} County markers</a> · <a href="../index.html">The catalogue</a></footer>
</div>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<script>
var m = L.map('minimap').setView([{lat}, {lon}], 13);
var ROAD_LUT = (function(){{ var lut = new Uint8ClampedArray(256);
  var pts = [[0,0],[217,217],[230,216],[242,226],[249,240],[255,255]];
  for (var i = 0; i < 256; i++) {{ var y = i;
    for (var j = 0; j < pts.length - 1; j++) {{ var a = pts[j], b = pts[j+1];
      if (i >= a[0] && i <= b[0]) {{ var t = (i - a[0]) / ((b[0] - a[0]) || 1); t = t * t * (3 - 2 * t); y = a[1] + (b[1] - a[1]) * t; break; }} }}
    lut[i] = y; }}
  return lut; }})();
(function(){{
  var layer = L.gridLayer({{ maxZoom: 18, attribution: '&copy; OpenStreetMap contributors' }});
  layer.createTile = function(coords, done){{
    var tile = document.createElement('canvas'); tile.width = 256; tile.height = 256;
    var img = new Image(); img.crossOrigin = 'anonymous';
    img.onload = function(){{
      var ctx = tile.getContext('2d');
      try {{
        ctx.drawImage(img, 0, 0);
        var id = ctx.getImageData(0, 0, 256, 256), d = id.data;
        for (var i = 0; i < d.length; i += 4) {{ d[i] = ROAD_LUT[d[i]]; d[i+1] = ROAD_LUT[d[i+1]]; d[i+2] = ROAD_LUT[d[i+2]]; }}
        ctx.putImageData(id, 0, 0);
      }} catch (e) {{ try {{ ctx.drawImage(img, 0, 0); }} catch (e2) {{}} }}
      done(null, tile);
    }};
    img.onerror = function(){{ done(new Error('tile load error'), tile); }};
    img.src = 'https://tile.openstreetmap.org/' + coords.z + '/' + coords.x + '/' + coords.y + '.png';
    return tile;
  }};
  return layer;
}})().addTo(m);
L.circleMarker([{lat}, {lon}], {{ radius: 7, weight: 2, color: '#2b2620', fillColor: '{color}', fillOpacity: 0.9 }}).addTo(m);
/* Map legend control (Dave, Jan 1, 2027) — the Places pages' legend,
   mirrored: one control factory, added to every map the page builds.
   ownRows carries the calling map's own "On this map" rows; the
   blue-dot row and the base-map group are shared verbatim. */
function legendSw(kind){{
  var S={{
  me:'<svg width="36" height="24" viewBox="0 0 36 24"><circle cx="18" cy="12" r="11" fill="#2f7cf6" opacity="0.18"/><circle cx="18" cy="12" r="6.5" fill="#2f7cf6" stroke="#ffffff" stroke-width="2.5"/></svg>',
  wood:'<svg width="36" height="24" viewBox="0 0 36 24"><rect width="36" height="24" fill="#a9d29b"/><path d="M9 19 L13.5 7 L18 19 Z" fill="#5d8a4f"/><path d="M19 19 L23.5 7 L28 19 Z" fill="#4e7a42"/><rect x="12.9" y="18" width="1.6" height="3" fill="#6b4a2b"/><rect x="22.9" y="18" width="1.6" height="3" fill="#6b4a2b"/></svg>',
  water:'<svg width="36" height="24" viewBox="0 0 36 24"><rect width="36" height="24" fill="#aad3df"/><path d="M0 9 C6 6, 10 12, 16 9 S28 6, 36 9" fill="none" stroke="#6aa9c9" stroke-width="2.4"/><path d="M0 17 C6 14, 10 20, 16 17 S28 14, 36 17" fill="none" stroke="#6aa9c9" stroke-width="2.4"/></svg>',
  peak:'<svg width="36" height="24" viewBox="0 0 36 24"><rect width="36" height="24" fill="#f2efe9"/><path d="M18 5 L25 19 L11 19 Z" fill="none" stroke="#8a6d3b" stroke-width="1.8"/></svg>',
  mainroad:'<svg width="36" height="24" viewBox="0 0 36 24"><rect width="36" height="24" fill="#f2efe9"/><line x1="0" y1="12" x2="36" y2="12" stroke="#ffffff" stroke-width="8"/><line x1="0" y1="12" x2="36" y2="12" stroke="#f7c873" stroke-width="5"/></svg>',
  minorroad:'<svg width="36" height="24" viewBox="0 0 36 24"><rect width="36" height="24" fill="#f2efe9"/><line x1="0" y1="8" x2="36" y2="8" stroke="#c9c2b8" stroke-width="3.4"/><line x1="0" y1="8" x2="36" y2="8" stroke="#ffffff" stroke-width="2.2"/><line x1="0" y1="18" x2="36" y2="18" stroke="#a68a64" stroke-width="1.6" stroke-dasharray="4 3"/></svg>',
  built:'<svg width="36" height="24" viewBox="0 0 36 24"><rect width="36" height="24" fill="#ddd5cf"/><rect x="5" y="6" width="8" height="6" fill="#b3a696"/><rect x="16" y="5" width="7" height="7" fill="#a89a89"/><rect x="26" y="7" width="6" height="5" fill="#b3a696"/><rect x="9" y="15" width="7" height="5" fill="#a89a89"/><rect x="20" y="15" width="8" height="5" fill="#b3a696"/></svg>',
  farm:'<svg width="36" height="24" viewBox="0 0 36 24"><rect width="36" height="24" fill="#eef0d5"/><circle cx="8" cy="7" r="1.6" fill="#9db87c"/><circle cx="18" cy="7" r="1.6" fill="#9db87c"/><circle cx="28" cy="7" r="1.6" fill="#9db87c"/><circle cx="8" cy="13" r="1.6" fill="#9db87c"/><circle cx="18" cy="13" r="1.6" fill="#9db87c"/><circle cx="28" cy="13" r="1.6" fill="#9db87c"/><circle cx="8" cy="19" r="1.6" fill="#9db87c"/><circle cx="18" cy="19" r="1.6" fill="#9db87c"/><circle cx="28" cy="19" r="1.6" fill="#9db87c"/></svg>'
  }};
  return S[kind]||'';
}}
function legendRow(kind, base, label){{
  return '<div class="map-legend-row"><span class="map-legend-sw'+(base?' lg-base':'')+'" aria-hidden="true">'+legendSw(kind)+'</span><span>'+label+'</span></div>';
}}
function legendDotRow(color, stroke, sw, label){{
  return '<div class="map-legend-row"><span class="map-legend-sw" aria-hidden="true"><svg width="36" height="24" viewBox="0 0 36 24"><circle cx="18" cy="12" r="7" fill="'+color+'" stroke="'+stroke+'" stroke-width="'+sw+'"/></svg></span><span>'+label+'</span></div>';
}}
function legendPanelHTML(ownRows){{
  return '<div class="map-legend-head"><span>Map legend</span><button type="button" class="map-legend-x" aria-label="Close legend">\u00d7</button></div>'
  + '<div class="map-legend-sec">On this map</div>'
  + ownRows
  + legendRow('me', false, 'You are here \u2014 shown when you share your location')
  + '<div class="map-legend-sec">The base map</div>'
  + legendRow('wood', true, 'Woodland \u2014 trees and forest')
  + legendRow('water', true, 'Water \u2014 streams, ponds and reservoirs')
  + legendRow('peak', true, 'Summit \u2014 a peak, often labelled with its elevation')
  + legendRow('mainroad', true, 'Highways and main roads \u2014 the heavier lines')
  + legendRow('minorroad', true, 'Minor roads \u2014 thinner lines; dashed brown is a track or unpaved road')
  + legendRow('built', true, 'Built-up areas \u2014 towns and settlements')
  + legendRow('farm', true, 'Farmland and open ground \u2014 fields, vineyards and meadows')
  + '<div class="map-legend-note">Map buttons: + / \u2212 zoom. Base map \u00a9 OpenStreetMap contributors.</div>';
}}
function addLegendControl(map, pos, ownRows){{
  var LC=L.Control.extend({{ options:{{position: pos || 'topright'}}, onAdd:function(){{
    var wrap=document.createElement('div'); wrap.className='map-legend-wrap';
    var b=document.createElement('button'); b.type='button'; b.className='map-legend-btn';
    b.textContent='Legend'; b.setAttribute('aria-label','Show map legend'); b.setAttribute('aria-expanded','false');
    var panel=document.createElement('div'); panel.className='map-legend-panel'; panel.hidden=true; panel.innerHTML=legendPanelHTML(ownRows);
    L.DomEvent.disableClickPropagation(wrap); L.DomEvent.disableScrollPropagation(wrap);
    function setOpen(open){{ panel.hidden=!open; b.setAttribute('aria-expanded', open?'true':'false'); b.setAttribute('aria-label', open?'Hide map legend':'Show map legend'); }}
    b.addEventListener('click', function(){{ setOpen(panel.hidden); }});
    panel.querySelector('.map-legend-x').addEventListener('click', function(){{ setOpen(false); }});
    wrap.appendChild(b); wrap.appendChild(panel);
    return wrap;
  }}}});
  map.addControl(new LC());
}}
addLegendControl(m, 'topright', legendDotRow('{color}', '#2b2620', 2, 'This marker \u2014 {label}'));
var dotLayer = L.layerGroup().addTo(m);
function paintDot(lat, lng) {{ dotLayer.clearLayers(); L.circleMarker([lat, lng], {{ radius: 14, stroke: false, fillColor: '#2f7cf6', fillOpacity: 0.18, interactive: false }}).addTo(dotLayer); L.circleMarker([lat, lng], {{ radius: 7, weight: 2.5, color: '#ffffff', fillColor: '#2f7cf6', fillOpacity: 1, interactive: false }}).addTo(dotLayer); try {{ if (m.distance([lat, lng], [{lat}, {lon}]) <= 40234) m.fitBounds(L.latLngBounds([[lat, lng], [{lat}, {lon}]]), {{ padding: [30, 30], maxZoom: 13 }}); }} catch(e) {{}} }}
function geoGrantedBefore() {{ try {{ return localStorage.getItem('gcloc.geoGranted.v1')==='1'; }} catch(e) {{ return false; }} }}
function fetchDot() {{ if (!navigator.geolocation) return; navigator.geolocation.getCurrentPosition(function(p) {{ try {{ localStorage.setItem('gcloc.geoGranted.v1','1'); }} catch(e) {{}} paintDot(p.coords.latitude, p.coords.longitude); }}, function(err) {{ if (err && err.code===1) {{ try {{ localStorage.removeItem('gcloc.geoGranted.v1'); }} catch(e) {{}} }} }}, {{ enableHighAccuracy: false, timeout: 10000, maximumAge: 300000 }}); }}
if (navigator.permissions && navigator.permissions.query) {{ navigator.permissions.query({{ name: 'geolocation' }}).then(function(st) {{ if (st.state==='granted' || (st.state==='prompt' && geoGrantedBefore())) fetchDot(); else if (st.state==='denied') {{ try {{ localStorage.removeItem('gcloc.geoGranted.v1'); }} catch(e) {{}} }} }}).catch(function() {{ if (geoGrantedBefore()) fetchDot(); }}); }} else if (geoGrantedBefore()) fetchDot();
</script>
</body>
</html>""")
    return "".join(parts)


def county_page(county, recs, cslug):
    fam_counts = Counter(r["markerType"] for r in recs)
    chips = []
    for mtype in FAMILIES:
        if fam_counts.get(mtype):
            label, color, _ = FAMILIES[mtype]
            chips.append(f'<span><span class="dot" style="background:{color}"></span>{esc(label)} — <strong>{fam_counts[mtype]}</strong></span>')
    btns = ['<button class="fbtn on" data-fam="all" data-label="All Families">All families<span class="fcount"></span></button>']
    for mtype, (label, color, key) in sorted(FAMILIES.items(), key=lambda kv: kv[1][0].lower()):
        if fam_counts.get(mtype):
            btns.append(f'<button class="fbtn" data-fam="{key}" data-label="{esc(label)}">{esc(label)}<span class="fcount"></span></button>')
    rows = []
    for r in recs:
        label, color, key = FAMILIES[r["markerType"]]
        chl = f' · <span class="chltag">CHL No. {esc(r["chlNumber"])}</span>' if r.get("chlNumber") not in (None, "") else ""
        text = snorm(f'{r["name"]} {r["city"]} {r.get("address") or ""} {r.get("short_description") or ""}')
        photo = photo_for(r)
        thumb = (f'<img class="thumb" src="{esc(photo["photoUrl"])}" alt="" loading="lazy">'
                 if photo and photo.get("photoUrl") else "")
        rows.append(
            f'<a class="mrow" href="{esc(r["slug"])}.html" data-fam="{key}" data-text="{esc(text)}" data-lat="{r["latitude"]}" data-lng="{r["longitude"]}">'
            f'{thumb}<span class="txt"><span class="nm">{esc(r["name"])}</span>'
            f'<span class="meta" style="display:block"><span class="dot" style="background:{color}"></span>{esc(label)}{chl} · {esc(r["city"])}<span class="dist"></span></span><span class="fav" data-fav="{esc(r["slug"])}" role="button" tabindex="0" aria-pressed="false" aria-label="Save this marker">☆</span></a>')
    return f"""{head(f'{county} County markers — Reading the Roadside',
                     f'All {len(recs)} catalogued historical markers in {county} County, California — search the list and read each plaque.')}
<p class="crumbs"><a href="../index.html">&larr; The catalogue</a></p>
<header>
  <p class="kicker">Gold Country · California</p>
  <h1>{esc(county)} County</h1>
  <p class="sub">{len(recs)} markers catalogued — tap any marker to read the words on its face.</p>
</header>
<div class="fambreak">{''.join(chips)}</div>
<div class="filters">
  <div class="searchwrap" id="searchwrap"><input type="search" id="q" placeholder="Search by name, plaque text or place…" aria-label="Search markers"><button class="clear-q" id="clearq" type="button" aria-label="Clear search" title="Clear search">&#10005;</button></div>
  <div class="fbtns">{''.join(btns)}<button class="fbtn favbtn" id="favbtn" type="button" aria-pressed="false">★ Saved</button><button class="fbtn nearbtn" id="nearbtn" type="button" aria-pressed="false">📍 Near me</button></div>
  <div class="nearbar" id="nearbar" hidden><button class="fbtn" data-near-radius="5" type="button">5 mi</button><button class="fbtn" data-near-radius="10" type="button">10 mi</button><button class="fbtn" data-near-radius="25" type="button">25 mi</button><button class="fbtn" data-near-radius="50" type="button">50 mi</button><button class="fbtn" data-near-radius="nearest" type="button">Nearest 50</button></div>
  <p class="nearmsg" id="nearmsg" hidden></p>
  <p class="showing" id="showing">Showing {len(recs)} of {len(recs)} markers · listed A–Z by name</p>
</div>
<div class="minibar" id="minibar" aria-label="Back to the filters">
  <span class="minibar-text" id="minibar-text">All Families</span>
  <span class="minibar-cta" id="minibar-cta">Filters <span class="minibar-n" id="minibar-n" hidden>0</span> <span aria-hidden="true">&#9652;</span></span>
  <div id="mb-menu" hidden></div>
</div>
<div id="list">
{''.join(rows)}
</div>
<div class="emptystate" id="emptystate" hidden><h2>Nothing matches those filters</h2><p id="emptytext"></p><div class="escapes" id="emptyescapes"></div></div>
<footer>Reading the Roadside · The Gold Country Markers Catalogue · Compiled Nov 16, 2026 · From the <a href="https://fiddletowngazette.com/">Fiddletown Gazette</a><br>
<a href="../index.html">Back to the catalogue</a></footer>
</div>
<script>
var q = document.getElementById('q'), fam = 'all',
    rows = Array.prototype.slice.call(document.querySelectorAll('.mrow')),
    showing = document.getElementById('showing'), total = rows.length;
rows.forEach(function(row, i) {{ row._idx = i; }});
function sNorm(s) {{ return (s || '').toLowerCase().replace(/[\u2018\u2019]/g, "'").replace(/'/g, '').replace(/&/g, ' and ').replace(/[-.\/]/g, ' ').replace(/\s+/g, ' ').trim(); }}
function apply() {{
  var needle = sNorm(q.value), n = 0;
  rows.forEach(function(row) {{
    var ok = (fam === 'all' || row.getAttribute('data-fam') === fam) &&
             (!needle || row.getAttribute('data-text').indexOf(needle) !== -1) &&
             (!savedOnly || savedSet[row.querySelector('.fav').getAttribute('data-fav')]) &&
             nearOk(row);
    row.classList.toggle('hidden', !ok);
    if (ok) n++;
  }});
  showing.textContent = 'Showing ' + n + ' of ' + total + ' markers · ' + (nearOn ? 'nearest first' : 'listed A–Z by name');
  updateMinibar(); updateCounts(); updateEmpty(n);
}}
function updateCounts() {{
  /* Faceted counts (Dec 12, 2026, matching the Places pages): each family
     pill's number reflects the search text and the Saved toggle — every
     other filter — while ignoring the family selection itself. */
  var needle = sNorm(q.value), tally = {{all: 0}};
  rows.forEach(function(row) {{
    if (needle && row.getAttribute('data-text').indexOf(needle) === -1) return;
    if (savedOnly && !savedSet[row.querySelector('.fav').getAttribute('data-fav')]) return;
    tally.all++;
    var f = row.getAttribute('data-fam'); tally[f] = (tally[f] || 0) + 1;
  }});
  document.querySelectorAll('.fbtn[data-fam]').forEach(function(b) {{
    var k = b.getAttribute('data-fam'), sp = b.querySelector('.fcount');
    if (sp) sp.textContent = ' (' + (k === 'all' ? tally.all : (tally[k] || 0)) + ')';
    b.classList.toggle('zero', (k === 'all' ? tally.all : (tally[k] || 0)) === 0);
  }});
}}
q.addEventListener('input', function() {{ document.getElementById('searchwrap').classList.toggle('has-q', !!q.value); apply(); }});
/* Enter in the text filter lands on the results — fleet standing rule (Dave, 2026-12-17). */
q.addEventListener('keydown', function(e) {{ if(e.key === 'Enter'){{ e.preventDefault(); scrollToResultsTop(); }} }});
document.getElementById('clearq').addEventListener('click', function() {{ q.value = ''; document.getElementById('searchwrap').classList.remove('has-q'); apply(); q.focus(); }});
/* Cmd-F (macOS) / Ctrl-F (Windows) focuses the text filter instead of
   the browser's native find — fleet standing rule (Dave, 2026-12-16). */
document.addEventListener('keydown', function(e){{
  if((e.metaKey || e.ctrlKey) && (e.key === 'f' || e.key === 'F')){{
    e.preventDefault();
    var inp = document.getElementById('q');
    if(inp){{ inp.focus(); inp.select(); }}
  }}
}});
document.querySelectorAll('.fbtn[data-fam]').forEach(function(b) {{
  b.addEventListener('click', function() {{
    document.querySelectorAll('.fbtn[data-fam]').forEach(function(x) {{ x.classList.remove('on'); }});
    b.classList.add('on'); fam = b.getAttribute('data-fam'); apply(); scrollToResultsTop();
  }});
}});
var mbBar = document.getElementById('minibar'),
    mbText = document.getElementById('minibar-text'),
    mbBadge = document.getElementById('minibar-n'), mbTicking = false;
function mbEsc(s) {{ return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;'); }}
function paintFamX() {{
  document.querySelectorAll('.fbtn[data-fam] .pillx').forEach(function(x) {{ x.remove(); }});
  if (fam === 'all') return;
  var on = document.querySelector('.fbtn[data-fam].on');
  if (!on) return;
  var x = document.createElement('span');
  x.className = 'pillx'; x.setAttribute('role', 'button'); x.setAttribute('aria-label', 'Clear family filter'); x.innerHTML = '&#10005;';
  x.addEventListener('click', function(e) {{
    e.stopPropagation(); e.preventDefault();
    document.querySelectorAll('.fbtn[data-fam]').forEach(function(b2) {{ b2.classList.toggle('on', b2.getAttribute('data-fam') === 'all'); }});
    fam = 'all'; apply(); scrollToResultsTop();
  }});
  on.appendChild(x);
}}
function scrollToResultsTop() {{
  /* Pill-clear landing (Dave, Dec 28, 2026): after a circled-x clear,
     land at the top of the results \u2014 the list top under the sticky
     minibar. The search clear never scrolls. */
  var lst = document.getElementById('list'); if (!lst) return;
  requestAnimationFrame(function() {{ requestAnimationFrame(function() {{
    var bh = (mbBar && mbBar.classList.contains('show')) ? mbBar.offsetHeight : 0;
    var y = lst.getBoundingClientRect().top + (window.scrollY || 0) - bh - 8;
    window.scrollTo({{top: Math.max(0, y), behavior: 'smooth'}});
  }}); }});
}}
function clearMbFilter(kind) {{
  if (kind === 'fam') {{
    document.querySelectorAll('.fbtn[data-fam]').forEach(function(b2) {{ b2.classList.toggle('on', b2.getAttribute('data-fam') === 'all'); }});
    fam = 'all'; closeMbMenu(); apply(); scrollToResultsTop();
  }} else if (kind === 'q') {{
    q.value = ''; document.getElementById('searchwrap').classList.remove('has-q'); closeMbMenu(); apply();
  }} else if (kind === 'saved') {{
    savedOnly = false; var fb = document.getElementById('favbtn'); if (fb) fb.setAttribute('aria-pressed', 'false'); closeMbMenu(); apply(); scrollToResultsTop();
  }}
}}
function updateMinibar() {{
  /* Every section named with its selected value, defaults included
     (Dave, Dec 6, 2026): All Families at default, plus the search
     term when present. The family segment is a pill that doubles as
     a menu (fleet rollout, Dave, Dec 26, 2026); the rest rides as a
     trailing text chip. */
  var famLabel = 'All Families';
  document.querySelectorAll('.fbtn[data-fam]').forEach(function(x) {{ if (x.classList.contains('on')) famLabel = x.getAttribute('data-label') || x.textContent.trim(); }});
  var needle = q.value.trim(), n = 0;
  if (fam !== 'all') n++;
  var extras = [];
  if (nearOn) {{ extras.push('Near me \u00B7 ' + (nearRadius === 'nearest' ? 'Nearest 50' : nearRadius + ' mi')); n++; }}
  if (needle) n++;
  if (savedOnly) n++;
  var chips = '';
  if (needle) chips += '<span class="mb-extras"><span class="pill-label">\u201C' + mbEsc(needle) + '\u201D</span><span class="pillx" data-clearx="q" role="button" aria-label="Clear search filter">&#10005;</span></span>';
  if (savedOnly) chips += '<span class="mb-extras"><span class="pill-label">\u2605 Saved</span><span class="pillx" data-clearx="saved" role="button" aria-label="Clear saved-only filter">&#10005;</span></span>';
  mbText.innerHTML = '<button type="button" class="mb-pill' + (fam !== 'all' ? ' on' : '') + (mbMenuOpen ? ' open' : '') + '" data-seg="fam" aria-expanded="' + (mbMenuOpen ? 'true' : 'false') + '">' + '<span class="pill-label">' + mbEsc(fam === 'all' ? 'All Families' : famLabel) + '</span><span class="car">&#9662;</span>' + (fam !== 'all' ? '<span class="pillx" data-clearx="fam" role="button" aria-label="Clear family filter">&#10005;</span>' : '') + '</button>' + chips + (extras.length ? '<span class="mb-extras"><span class="pill-label">' + mbEsc(extras.join(' \u00B7 ')) + '</span></span>' : '');
  var pill = mbText.querySelector('.mb-pill');
  if (pill) pill.addEventListener('click', function(e) {{ e.stopPropagation(); toggleMbMenu(); }});
  mbText.querySelectorAll('.pillx').forEach(function(x) {{ x.addEventListener('click', function(e) {{ e.stopPropagation(); e.preventDefault(); clearMbFilter(x.getAttribute('data-clearx')); }}); }});
  paintFamX();
  mbBadge.hidden = n === 0; mbBadge.textContent = n;
  mbBar.classList.remove('fs-fit1'); mbBar.classList.remove('fs-fit2');
  updateMbFades();
}}
/* Scrolling mini-bar trial (Dave, Dec 28, 2026): fade whichever edge of
   the pill row hides more content; both fades clear at the ends. */
var mbFadesWired = false;
function updateMbFades() {{
  var t = document.getElementById('minibar-text'); if (!t) return;
  if (!mbFadesWired) {{ mbFadesWired = true;
    t.addEventListener('scroll', function() {{ updateMbFades(); }}, {{ passive: true }});
    window.addEventListener('resize', function() {{ updateMbFades(); }});
  }}
  var max = t.scrollWidth - t.clientWidth;
  var L = max > 1 && t.scrollLeft > 1, R = max > 1 && t.scrollLeft < max - 1;
  t.classList.toggle('fade-l', L && !R);
  t.classList.toggle('fade-r', R && !L);
  t.classList.toggle('fade-lr', L && R);
}}
/* ---------- Minimized-bar family menu ---------- */
var mbMenuOpen = false;
function buildMbMenu() {{
  var menu = document.getElementById('mb-menu'); if (!menu) return;
  var needle = sNorm(q.value), tally = {{all: 0}};
  rows.forEach(function(row) {{
    if (needle && row.getAttribute('data-text').indexOf(needle) === -1) return;
    if (savedOnly && !savedSet[row.querySelector('.fav').getAttribute('data-fav')]) return;
    tally.all++;
    var f = row.getAttribute('data-fam'); tally[f] = (tally[f] || 0) + 1;
  }});
  var html = '';
  document.querySelectorAll('.fbtn[data-fam]').forEach(function(b) {{
    var k = b.getAttribute('data-fam'), label = b.getAttribute('data-label') || b.textContent.trim();
    var count = k === 'all' ? tally.all : (tally[k] || 0);
    var sel = fam === k;
    html += '<button type="button" class="mb-item' + (sel ? ' sel' : '') + ((count === 0 && !sel) ? ' zero' : '') + '" data-v="' + k + '"><span class="fi-label">' + mbEsc(label) + ' (' + count + ')</span>' + (sel ? '<span class="fi-check">&#10003;</span>' : '') + '</button>';
  }});
  menu.innerHTML = html;
  menu.querySelectorAll('button.mb-item').forEach(function(b) {{
    b.addEventListener('click', function(e) {{
      e.stopPropagation();
      var v = b.getAttribute('data-v');
      document.querySelectorAll('.fbtn[data-fam]').forEach(function(x) {{ x.classList.toggle('on', x.getAttribute('data-fam') === v); }});
      fam = v; closeMbMenu(); apply(); scrollToResultsTop();
    }});
  }});
}}
function placeMbMenu() {{ if (!mbMenuOpen) return; var bar = document.getElementById('minibar'), menu = document.getElementById('mb-menu'); var pill = mbText ? mbText.querySelector('.mb-pill') : null; if (!bar || !menu || !pill || menu.hidden) return; var br = bar.getBoundingClientRect(), pr = pill.getBoundingClientRect(); var left = Math.round(pr.left - br.left); left = Math.max(0, Math.min(left, Math.max(0, bar.clientWidth - menu.offsetWidth))); menu.style.left = left + 'px'; menu.scrollLeft = 0; }}
mbText.addEventListener('scroll', function() {{ if (mbMenuOpen) placeMbMenu(); }});
window.addEventListener('resize', function() {{ if (mbMenuOpen) placeMbMenu(); }});
function toggleMbMenu() {{ if (mbMenuOpen) closeMbMenu(); else {{ var p = mbText.querySelector('.mb-pill'); if (p && p.scrollIntoView) p.scrollIntoView({{ block: 'nearest', inline: 'nearest' }}); buildMbMenu(); document.getElementById('mb-menu').hidden = false; mbMenuOpen = true; paintMbOpen(); placeMbMenu(); }} }}
function paintMbOpen() {{ var pill = mbText.querySelector('.mb-pill'); if (pill) {{ pill.classList.toggle('open', mbMenuOpen); pill.setAttribute('aria-expanded', mbMenuOpen ? 'true' : 'false'); }} }}
function closeMbMenu() {{ mbMenuOpen = false; var m = document.getElementById('mb-menu'); if (m) m.hidden = true; paintMbOpen(); }}
document.addEventListener('click', function(e) {{ if (mbBar && !mbBar.contains(e.target)) closeMbMenu(); }});
document.addEventListener('keydown', function(e) {{ if (e.key === 'Escape') closeMbMenu(); }});
function onMinibarScroll() {{
  if (mbTicking) return;
  mbTicking = true;
  requestAnimationFrame(function() {{
    mbTicking = false;
    var f = document.querySelector('.filters'); if (!f) return;
    var bottom = f.getBoundingClientRect().bottom;
    if (bottom <= 72) mbBar.classList.add('show');
    else if (bottom > 140) {{ mbBar.classList.remove('show'); closeMbMenu(); }}
  }});
}}
window.addEventListener('scroll', onMinibarScroll, {{passive: true}});
window.addEventListener('pageshow', onMinibarScroll);
onMinibarScroll();
window.addEventListener('touchmove', onMinibarScroll, {{passive: true}});
mbBar.addEventListener('click', function(e) {{
  if (e.target.closest && (e.target.closest('.mb-pill') || e.target.closest('#mb-menu') || e.target.closest('.pillx'))) return;
  closeMbMenu();
  /* Panel tap lands in the search box (Dave, Dec 13, 2026): focus first,
     inside the tap gesture so iOS raises the keyboard, then glide so the
     search box sits at the viewport top. preventScroll keeps the focus
     itself from jumping the page. */
  var q = document.getElementById('q'); if (!q) return;
  q.focus({{preventScroll: true}});
  var y = q.getBoundingClientRect().top + (window.scrollY || 0);
  window.scrollTo({{top: Math.max(0, y - 12), behavior: 'smooth'}});
}});
var SAVEDK = 'gcmarkers.saved.v1', savedSet = {{}}, savedOnly = false;
try {{ savedSet = JSON.parse(localStorage.getItem(SAVEDK) || '{{}}') || {{}}; }} catch (e) {{ savedSet = {{}}; }}
var favBtn = document.getElementById('favbtn');
function paintFavs() {{
  document.querySelectorAll('.fav').forEach(function(s) {{
    var on = !!savedSet[s.getAttribute('data-fav')];
    s.textContent = on ? '\u2605' : '\u2606';
    s.setAttribute('aria-pressed', on ? 'true' : 'false');
    s.classList.toggle('on', on);
  }});
  var n = Object.keys(savedSet).length;
  favBtn.textContent = '\u2605 Saved' + (n ? ' (' + n + ')' : '');
  favBtn.setAttribute('aria-pressed', savedOnly ? 'true' : 'false');
}}
function toggleFav(slug) {{
  if (savedSet[slug]) delete savedSet[slug]; else savedSet[slug] = true;
  try {{ localStorage.setItem(SAVEDK, JSON.stringify(savedSet)); }} catch (e) {{}}
  paintFavs(); apply();
}}
document.querySelectorAll('.fav').forEach(function(s) {{
  s.addEventListener('click', function(ev) {{ ev.preventDefault(); ev.stopPropagation(); toggleFav(s.getAttribute('data-fav')); }});
  s.addEventListener('keydown', function(ev) {{ if (ev.key === 'Enter' || ev.key === ' ') {{ ev.preventDefault(); ev.stopPropagation(); toggleFav(s.getAttribute('data-fav')); }} }});
}});
favBtn.addEventListener('click', function() {{ savedOnly = !savedOnly; paintFavs(); apply(); scrollToSearch(); }});

/* ---------- Places UX parity (Dec 13, 2026): scroll reset, empty state, Near me ---------- */
function scrollToSearch() {{
  var w = document.getElementById('searchwrap'); if (!w) return;
  var y = w.getBoundingClientRect().top + (window.scrollY || 0);
  window.scrollTo({{top: Math.max(0, y), behavior: 'smooth'}});
}}
function updateEmpty(n) {{
  var es = document.getElementById('emptystate'); if (!es) return;
  var list = document.getElementById('list');
  if (n > 0) {{ es.hidden = true; list.style.minHeight = ''; return; }}
  var blockers = [], esc = '';
  var needle = q.value.trim();
  if (needle) {{ blockers.push('search \u201C' + needle + '\u201D'); esc += '<button type="button" data-empty="q">Clear search</button>'; }}
  if (fam !== 'all') {{ var on = document.querySelector('.fbtn[data-fam].on'); blockers.push('family: ' + (on ? (on.getAttribute('data-label') || fam) : fam)); esc += '<button type="button" data-empty="fam">All families</button>'; }}
  if (savedOnly) {{ blockers.push('saved only'); esc += '<button type="button" data-empty="saved">Show all markers</button>'; }}
  if (nearOn) {{ blockers.push('Near me (' + (nearRadius === 'nearest' ? 'nearest 50' : nearRadius + ' mi') + ')'); esc += '<button type="button" data-empty="near">Turn off Near me</button>'; }}
  document.getElementById('emptytext').textContent = 'Held back by: ' + (blockers.join(' \u00B7 ') || 'the current filters') + '. Lift one and the list comes back:';
  document.getElementById('emptyescapes').innerHTML = esc + '<button type="button" data-empty="all">Clear all filters</button>';
  es.hidden = false;
  var w = document.getElementById('searchwrap');
  if (w) {{ var qTop = w.getBoundingClientRect().top + (window.scrollY || 0); var gTop = list.getBoundingClientRect().top + (window.scrollY || 0); list.style.minHeight = Math.max(0, qTop + window.innerHeight - gTop) + 'px'; }}
  es.querySelectorAll('[data-empty]').forEach(function(b) {{
    b.addEventListener('click', function() {{
      var k = b.getAttribute('data-empty');
      if (k === 'q' || k === 'all') {{ q.value = ''; document.getElementById('searchwrap').classList.remove('has-q'); }}
      if (k === 'fam' || k === 'all') {{ fam = 'all'; document.querySelectorAll('.fbtn[data-fam]').forEach(function(x) {{ x.classList.toggle('on', x.getAttribute('data-fam') === 'all'); }}); }}
      if (k === 'saved' || k === 'all') {{ savedOnly = false; paintFavs(); }}
      if (k === 'near' || k === 'all') {{ if (nearOn) {{ setNearOff(); return; }} }}
      apply(); scrollToResultsTop();
    }});
  }});
}}
var NEARK = 'gcmarkers.near.v1', nearOn = false, nearPos = null, nearRadius = '25', nearSet = null;
try {{ var _np = JSON.parse(localStorage.getItem(NEARK) || 'null'); if (_np) {{ nearOn = !!_np.on; nearRadius = String(_np.radius || '25'); }} }} catch (e) {{}}
var nearBtn = document.getElementById('nearbtn'), nearBar = document.getElementById('nearbar'), nearMsg = document.getElementById('nearmsg');
function saveNear() {{ try {{ localStorage.setItem(NEARK, JSON.stringify({{on: nearOn, radius: nearRadius}})); }} catch (e) {{}} }}
function distMi(a, b, c, d) {{ var R = 3958.8, t = Math.PI / 180, dLa = (c - a) * t, dLo = (d - b) * t; var h = Math.pow(Math.sin(dLa / 2), 2) + Math.cos(a * t) * Math.cos(c * t) * Math.pow(Math.sin(dLo / 2), 2); return 2 * R * Math.asin(Math.sqrt(h)); }}
function fmtD(d) {{ return d < 10 ? d.toFixed(1) : String(Math.round(d)); }}
function nearOk(row) {{
  if (!nearOn || !nearPos) return true;
  if (row._dist == null) return false;
  if (nearRadius === 'nearest') return !!nearSet[row.querySelector('.fav').getAttribute('data-fav')];
  return row._dist <= +nearRadius;
}}
function sortRows() {{
  var sorted = rows.slice().sort(function(a, b) {{
    if (nearOn && nearPos) {{ var da = a._dist == null ? 1e9 : a._dist, db = b._dist == null ? 1e9 : b._dist; if (da !== db) return da - db; }}
    return a._idx - b._idx;
  }});
  var list = document.getElementById('list');
  sorted.forEach(function(r) {{ list.appendChild(r); }});
}}
function paintNear() {{
  nearBtn.setAttribute('aria-pressed', nearOn ? 'true' : 'false');
  nearBtn.classList.toggle('on', nearOn);
  nearBar.hidden = !nearOn;
  document.querySelectorAll('[data-near-radius]').forEach(function(b) {{ b.classList.toggle('on', b.getAttribute('data-near-radius') === nearRadius); }});
  rows.forEach(function(row) {{
    var sp = row.querySelector('.dist');
    if (sp) sp.textContent = (nearOn && nearPos && row._dist != null) ? ' · 📍 ' + fmtD(row._dist) + ' mi' : '';
  }});
}}
function showNearMsg(t) {{ nearMsg.textContent = t; nearMsg.hidden = !t; }}
function computeNear() {{
  rows.forEach(function(row) {{
    var la = parseFloat(row.getAttribute('data-lat')), ln = parseFloat(row.getAttribute('data-lng'));
    row._dist = (isFinite(la) && isFinite(ln)) ? distMi(nearPos.lat, nearPos.lng, la, ln) : null;
  }});
  var withD = rows.filter(function(r) {{ return r._dist != null; }}).sort(function(a, b) {{ return a._dist - b._dist; }});
  nearSet = {{}};
  withD.slice(0, 50).forEach(function(r) {{ nearSet[r.querySelector('.fav').getAttribute('data-fav')] = true; }});
}}
function setNearOff() {{ nearOn = false; nearPos = null; saveNear(); paintNear(); sortRows(); apply(); }}
function requestNear(scroll) {{
  if (!navigator.geolocation) {{ showNearMsg('This device cannot share its location, so Near me is unavailable here.'); if (nearOn) setNearOff(); return; }}
  navigator.geolocation.getCurrentPosition(function(p) {{
    nearPos = {{lat: p.coords.latitude, lng: p.coords.longitude}};
    try {{ localStorage.setItem('gcloc.geoGranted.v1','1'); }} catch(e) {{}}
    nearOn = true; saveNear(); showNearMsg(''); computeNear(); paintNear(); sortRows(); apply();
    if (scroll) scrollToSearch();
  }}, function(err) {{
    if (nearOn && nearPos) {{ showNearMsg('Could not refresh your location - showing distances from the last fix.'); return; }}
    if (nearOn) setNearOff();
    showNearMsg(err && err.code === 1 ? 'Location is off for this page. Allow location access and tap Near me again - your list is unchanged.' : 'No location signal just now. Your list is unchanged - tap Near me to try again.');
  }}, {{enableHighAccuracy: false, timeout: 10000, maximumAge: 300000}});
}}
nearBtn.addEventListener('click', function() {{ if (nearOn) setNearOff(); else requestNear(true); }});
document.querySelectorAll('[data-near-radius]').forEach(function(b) {{
  b.addEventListener('click', function() {{ nearRadius = b.getAttribute('data-near-radius'); saveNear(); paintNear(); apply(); scrollToSearch(); }});
}});
paintNear();
if (nearOn) requestNear(false);
paintFavs();
updateCounts();
updateMinibar();
</script>
</body>
</html>"""


def all_page(counties):
    """One listing page for the whole catalogue (Dave, Nov 20, 2026), carrying
    the standard filter treatment at the top: a text box matching name /
    plaque text / place, a mutually-exclusive pill row (All + the five
    families), text and pill combining, and a live visible count."""
    recs = []
    for county in COUNTY_ORDER:
        for r in counties[county]:
            recs.append((county, r))
    recs.sort(key=lambda cr: cr[1]["name"].lower())
    total = len(recs)
    fam_counts = Counter(r["markerType"] for _, r in recs)
    chips = []
    for mtype in FAMILIES:
        if fam_counts.get(mtype):
            label, color, _ = FAMILIES[mtype]
            chips.append(f'<span><span class="dot" style="background:{color}"></span>{esc(label)} — <strong>{fam_counts[mtype]}</strong></span>')
    btns = ['<button class="fbtn on" data-fam="all" data-label="All Families">All families<span class="fcount"></span></button>']
    for mtype, (label, color, key) in sorted(FAMILIES.items(), key=lambda kv: kv[1][0].lower()):
        if fam_counts.get(mtype):
            btns.append(f'<button class="fbtn" data-fam="{key}" data-label="{esc(label)}">{esc(label)}<span class="fcount"></span></button>')
    rows = []
    for county, r in recs:
        label, color, key = FAMILIES[r["markerType"]]
        chl = f' · <span class="chltag">CHL No. {esc(r["chlNumber"])}</span>' if r.get("chlNumber") not in (None, "") else ""
        text = snorm(f'{r["name"]} {r["city"]} {county} {r.get("address") or ""} {r.get("short_description") or ""}')
        photo = photo_for(r)
        thumb = (f'<img class="thumb" src="{esc(photo["photoUrl"])}" alt="" loading="lazy">'
                 if photo and photo.get("photoUrl") else "")
        rows.append(
            f'<a class="mrow" href="{county_slug(county)}/{esc(r["slug"])}.html" data-fam="{key}" data-text="{esc(text)}" data-lat="{r["latitude"]}" data-lng="{r["longitude"]}">'
            f'{thumb}<span class="txt"><span class="nm">{esc(r["name"])}</span>'
            f'<span class="meta" style="display:block"><span class="dot" style="background:{color}"></span>{esc(label)}{chl} · {esc(r["city"])}, {esc(county)} County<span class="dist"></span></span><span class="fav" data-fav="{esc(r["slug"])}" role="button" tabindex="0" aria-pressed="false" aria-label="Save this marker">☆</span></a>')
    return f"""{head('All markers — Reading the Roadside',
                     f'All {total} catalogued historical markers across the eight Gold Country counties on one searchable page.')}
<p class="crumbs"><a href="index.html">&larr; The catalogue</a></p>
<header>
  <p class="kicker">Gold Country · California</p>
  <h1>All markers</h1>
  <p class="sub">{total} markers catalogued across the eight counties — one list. Search the words on the plaques themselves, or narrow by family.</p>
</header>
<div class="fambreak">{''.join(chips)}</div>
<div class="filters">
  <div class="searchwrap" id="searchwrap"><input type="search" id="q" placeholder="Search by name, plaque text or place…" aria-label="Search markers"><button class="clear-q" id="clearq" type="button" aria-label="Clear search" title="Clear search">&#10005;</button></div>
  <div class="fbtns">{''.join(btns)}<button class="fbtn favbtn" id="favbtn" type="button" aria-pressed="false">★ Saved</button><button class="fbtn nearbtn" id="nearbtn" type="button" aria-pressed="false">📍 Near me</button></div>
  <div class="nearbar" id="nearbar" hidden><button class="fbtn" data-near-radius="5" type="button">5 mi</button><button class="fbtn" data-near-radius="10" type="button">10 mi</button><button class="fbtn" data-near-radius="25" type="button">25 mi</button><button class="fbtn" data-near-radius="50" type="button">50 mi</button><button class="fbtn" data-near-radius="nearest" type="button">Nearest 50</button></div>
  <p class="nearmsg" id="nearmsg" hidden></p>
  <p class="showing" id="showing">Showing {total} of {total} markers · listed A–Z by name</p>
</div>
<div class="minibar" id="minibar" aria-label="Back to the filters">
  <span class="minibar-text" id="minibar-text">All Families</span>
  <span class="minibar-cta" id="minibar-cta">Filters <span class="minibar-n" id="minibar-n" hidden>0</span> <span aria-hidden="true">&#9652;</span></span>
  <div id="mb-menu" hidden></div>
</div>
<div id="list">
{''.join(rows)}
</div>
<div class="emptystate" id="emptystate" hidden><h2>Nothing matches those filters</h2><p id="emptytext"></p><div class="escapes" id="emptyescapes"></div></div>
<footer>Reading the Roadside · The Gold Country Markers Catalogue · Compiled Nov 16, 2026 · From the <a href="https://fiddletowngazette.com/">Fiddletown Gazette</a><br>
<a href="index.html">Back to the catalogue</a></footer>
</div>
<script>
var q = document.getElementById('q'), fam = 'all',
    rows = Array.prototype.slice.call(document.querySelectorAll('.mrow')),
    showing = document.getElementById('showing'), total = rows.length;
rows.forEach(function(row, i) {{ row._idx = i; }});
function sNorm(s) {{ return (s || '').toLowerCase().replace(/[\u2018\u2019]/g, "'").replace(/'/g, '').replace(/&/g, ' and ').replace(/[-.\/]/g, ' ').replace(/\s+/g, ' ').trim(); }}
function apply() {{
  var needle = sNorm(q.value), n = 0;
  rows.forEach(function(row) {{
    var ok = (fam === 'all' || row.getAttribute('data-fam') === fam) &&
             (!needle || row.getAttribute('data-text').indexOf(needle) !== -1) &&
             (!savedOnly || savedSet[row.querySelector('.fav').getAttribute('data-fav')]) &&
             nearOk(row);
    row.classList.toggle('hidden', !ok);
    if (ok) n++;
  }});
  showing.textContent = 'Showing ' + n + ' of ' + total + ' markers · ' + (nearOn ? 'nearest first' : 'listed A–Z by name');
  updateMinibar(); updateCounts(); updateEmpty(n);
}}
function updateCounts() {{
  /* Faceted counts (Dec 12, 2026, matching the Places pages): each family
     pill's number reflects the search text and the Saved toggle — every
     other filter — while ignoring the family selection itself. */
  var needle = sNorm(q.value), tally = {{all: 0}};
  rows.forEach(function(row) {{
    if (needle && row.getAttribute('data-text').indexOf(needle) === -1) return;
    if (savedOnly && !savedSet[row.querySelector('.fav').getAttribute('data-fav')]) return;
    tally.all++;
    var f = row.getAttribute('data-fam'); tally[f] = (tally[f] || 0) + 1;
  }});
  document.querySelectorAll('.fbtn[data-fam]').forEach(function(b) {{
    var k = b.getAttribute('data-fam'), sp = b.querySelector('.fcount');
    if (sp) sp.textContent = ' (' + (k === 'all' ? tally.all : (tally[k] || 0)) + ')';
    b.classList.toggle('zero', (k === 'all' ? tally.all : (tally[k] || 0)) === 0);
  }});
}}
q.addEventListener('input', function() {{ document.getElementById('searchwrap').classList.toggle('has-q', !!q.value); apply(); }});
/* Enter in the text filter lands on the results — fleet standing rule (Dave, 2026-12-17). */
q.addEventListener('keydown', function(e) {{ if(e.key === 'Enter'){{ e.preventDefault(); scrollToResultsTop(); }} }});
document.getElementById('clearq').addEventListener('click', function() {{ q.value = ''; document.getElementById('searchwrap').classList.remove('has-q'); apply(); q.focus(); }});
/* Cmd-F (macOS) / Ctrl-F (Windows) focuses the text filter instead of
   the browser's native find — fleet standing rule (Dave, 2026-12-16). */
document.addEventListener('keydown', function(e){{
  if((e.metaKey || e.ctrlKey) && (e.key === 'f' || e.key === 'F')){{
    e.preventDefault();
    var inp = document.getElementById('q');
    if(inp){{ inp.focus(); inp.select(); }}
  }}
}});
document.querySelectorAll('.fbtn[data-fam]').forEach(function(b) {{
  b.addEventListener('click', function() {{
    document.querySelectorAll('.fbtn[data-fam]').forEach(function(x) {{ x.classList.remove('on'); }});
    b.classList.add('on'); fam = b.getAttribute('data-fam'); apply(); scrollToResultsTop();
  }});
}});
var mbBar = document.getElementById('minibar'),
    mbText = document.getElementById('minibar-text'),
    mbBadge = document.getElementById('minibar-n'), mbTicking = false;
function mbEsc(s) {{ return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;'); }}
function paintFamX() {{
  document.querySelectorAll('.fbtn[data-fam] .pillx').forEach(function(x) {{ x.remove(); }});
  if (fam === 'all') return;
  var on = document.querySelector('.fbtn[data-fam].on');
  if (!on) return;
  var x = document.createElement('span');
  x.className = 'pillx'; x.setAttribute('role', 'button'); x.setAttribute('aria-label', 'Clear family filter'); x.innerHTML = '&#10005;';
  x.addEventListener('click', function(e) {{
    e.stopPropagation(); e.preventDefault();
    document.querySelectorAll('.fbtn[data-fam]').forEach(function(b2) {{ b2.classList.toggle('on', b2.getAttribute('data-fam') === 'all'); }});
    fam = 'all'; apply(); scrollToResultsTop();
  }});
  on.appendChild(x);
}}
function scrollToResultsTop() {{
  /* Pill-clear landing (Dave, Dec 28, 2026): after a circled-x clear,
     land at the top of the results \u2014 the list top under the sticky
     minibar. The search clear never scrolls. */
  var lst = document.getElementById('list'); if (!lst) return;
  requestAnimationFrame(function() {{ requestAnimationFrame(function() {{
    var bh = (mbBar && mbBar.classList.contains('show')) ? mbBar.offsetHeight : 0;
    var y = lst.getBoundingClientRect().top + (window.scrollY || 0) - bh - 8;
    window.scrollTo({{top: Math.max(0, y), behavior: 'smooth'}});
  }}); }});
}}
function clearMbFilter(kind) {{
  if (kind === 'fam') {{
    document.querySelectorAll('.fbtn[data-fam]').forEach(function(b2) {{ b2.classList.toggle('on', b2.getAttribute('data-fam') === 'all'); }});
    fam = 'all'; closeMbMenu(); apply(); scrollToResultsTop();
  }} else if (kind === 'q') {{
    q.value = ''; document.getElementById('searchwrap').classList.remove('has-q'); closeMbMenu(); apply();
  }} else if (kind === 'saved') {{
    savedOnly = false; var fb = document.getElementById('favbtn'); if (fb) fb.setAttribute('aria-pressed', 'false'); closeMbMenu(); apply(); scrollToResultsTop();
  }}
}}
function updateMinibar() {{
  /* Every section named with its selected value, defaults included
     (Dave, Dec 6, 2026): All Families at default, plus the search
     term when present. The family segment is a pill that doubles as
     a menu (fleet rollout, Dave, Dec 26, 2026); the rest rides as a
     trailing text chip. */
  var famLabel = 'All Families';
  document.querySelectorAll('.fbtn[data-fam]').forEach(function(x) {{ if (x.classList.contains('on')) famLabel = x.getAttribute('data-label') || x.textContent.trim(); }});
  var needle = q.value.trim(), n = 0;
  if (fam !== 'all') n++;
  var extras = [];
  if (nearOn) {{ extras.push('Near me \u00B7 ' + (nearRadius === 'nearest' ? 'Nearest 50' : nearRadius + ' mi')); n++; }}
  if (needle) n++;
  if (savedOnly) n++;
  var chips = '';
  if (needle) chips += '<span class="mb-extras"><span class="pill-label">\u201C' + mbEsc(needle) + '\u201D</span><span class="pillx" data-clearx="q" role="button" aria-label="Clear search filter">&#10005;</span></span>';
  if (savedOnly) chips += '<span class="mb-extras"><span class="pill-label">\u2605 Saved</span><span class="pillx" data-clearx="saved" role="button" aria-label="Clear saved-only filter">&#10005;</span></span>';
  mbText.innerHTML = '<button type="button" class="mb-pill' + (fam !== 'all' ? ' on' : '') + (mbMenuOpen ? ' open' : '') + '" data-seg="fam" aria-expanded="' + (mbMenuOpen ? 'true' : 'false') + '">' + '<span class="pill-label">' + mbEsc(fam === 'all' ? 'All Families' : famLabel) + '</span><span class="car">&#9662;</span>' + (fam !== 'all' ? '<span class="pillx" data-clearx="fam" role="button" aria-label="Clear family filter">&#10005;</span>' : '') + '</button>' + chips + (extras.length ? '<span class="mb-extras"><span class="pill-label">' + mbEsc(extras.join(' \u00B7 ')) + '</span></span>' : '');
  var pill = mbText.querySelector('.mb-pill');
  if (pill) pill.addEventListener('click', function(e) {{ e.stopPropagation(); toggleMbMenu(); }});
  mbText.querySelectorAll('.pillx').forEach(function(x) {{ x.addEventListener('click', function(e) {{ e.stopPropagation(); e.preventDefault(); clearMbFilter(x.getAttribute('data-clearx')); }}); }});
  paintFamX();
  mbBadge.hidden = n === 0; mbBadge.textContent = n;
  mbBar.classList.remove('fs-fit1'); mbBar.classList.remove('fs-fit2');
  updateMbFades();
}}
/* Scrolling mini-bar trial (Dave, Dec 28, 2026): fade whichever edge of
   the pill row hides more content; both fades clear at the ends. */
var mbFadesWired = false;
function updateMbFades() {{
  var t = document.getElementById('minibar-text'); if (!t) return;
  if (!mbFadesWired) {{ mbFadesWired = true;
    t.addEventListener('scroll', function() {{ updateMbFades(); }}, {{ passive: true }});
    window.addEventListener('resize', function() {{ updateMbFades(); }});
  }}
  var max = t.scrollWidth - t.clientWidth;
  var L = max > 1 && t.scrollLeft > 1, R = max > 1 && t.scrollLeft < max - 1;
  t.classList.toggle('fade-l', L && !R);
  t.classList.toggle('fade-r', R && !L);
  t.classList.toggle('fade-lr', L && R);
}}
/* ---------- Minimized-bar family menu ---------- */
var mbMenuOpen = false;
function buildMbMenu() {{
  var menu = document.getElementById('mb-menu'); if (!menu) return;
  var needle = sNorm(q.value), tally = {{all: 0}};
  rows.forEach(function(row) {{
    if (needle && row.getAttribute('data-text').indexOf(needle) === -1) return;
    if (savedOnly && !savedSet[row.querySelector('.fav').getAttribute('data-fav')]) return;
    tally.all++;
    var f = row.getAttribute('data-fam'); tally[f] = (tally[f] || 0) + 1;
  }});
  var html = '';
  document.querySelectorAll('.fbtn[data-fam]').forEach(function(b) {{
    var k = b.getAttribute('data-fam'), label = b.getAttribute('data-label') || b.textContent.trim();
    var count = k === 'all' ? tally.all : (tally[k] || 0);
    var sel = fam === k;
    html += '<button type="button" class="mb-item' + (sel ? ' sel' : '') + ((count === 0 && !sel) ? ' zero' : '') + '" data-v="' + k + '"><span class="fi-label">' + mbEsc(label) + ' (' + count + ')</span>' + (sel ? '<span class="fi-check">&#10003;</span>' : '') + '</button>';
  }});
  menu.innerHTML = html;
  menu.querySelectorAll('button.mb-item').forEach(function(b) {{
    b.addEventListener('click', function(e) {{
      e.stopPropagation();
      var v = b.getAttribute('data-v');
      document.querySelectorAll('.fbtn[data-fam]').forEach(function(x) {{ x.classList.toggle('on', x.getAttribute('data-fam') === v); }});
      fam = v; closeMbMenu(); apply(); scrollToResultsTop();
    }});
  }});
}}
function placeMbMenu() {{ if (!mbMenuOpen) return; var bar = document.getElementById('minibar'), menu = document.getElementById('mb-menu'); var pill = mbText ? mbText.querySelector('.mb-pill') : null; if (!bar || !menu || !pill || menu.hidden) return; var br = bar.getBoundingClientRect(), pr = pill.getBoundingClientRect(); var left = Math.round(pr.left - br.left); left = Math.max(0, Math.min(left, Math.max(0, bar.clientWidth - menu.offsetWidth))); menu.style.left = left + 'px'; menu.scrollLeft = 0; }}
mbText.addEventListener('scroll', function() {{ if (mbMenuOpen) placeMbMenu(); }});
window.addEventListener('resize', function() {{ if (mbMenuOpen) placeMbMenu(); }});
function toggleMbMenu() {{ if (mbMenuOpen) closeMbMenu(); else {{ var p = mbText.querySelector('.mb-pill'); if (p && p.scrollIntoView) p.scrollIntoView({{ block: 'nearest', inline: 'nearest' }}); buildMbMenu(); document.getElementById('mb-menu').hidden = false; mbMenuOpen = true; paintMbOpen(); placeMbMenu(); }} }}
function paintMbOpen() {{ var pill = mbText.querySelector('.mb-pill'); if (pill) {{ pill.classList.toggle('open', mbMenuOpen); pill.setAttribute('aria-expanded', mbMenuOpen ? 'true' : 'false'); }} }}
function closeMbMenu() {{ mbMenuOpen = false; var m = document.getElementById('mb-menu'); if (m) m.hidden = true; paintMbOpen(); }}
document.addEventListener('click', function(e) {{ if (mbBar && !mbBar.contains(e.target)) closeMbMenu(); }});
document.addEventListener('keydown', function(e) {{ if (e.key === 'Escape') closeMbMenu(); }});
function onMinibarScroll() {{
  if (mbTicking) return;
  mbTicking = true;
  requestAnimationFrame(function() {{
    mbTicking = false;
    var f = document.querySelector('.filters'); if (!f) return;
    var bottom = f.getBoundingClientRect().bottom;
    if (bottom <= 72) mbBar.classList.add('show');
    else if (bottom > 140) {{ mbBar.classList.remove('show'); closeMbMenu(); }}
  }});
}}
window.addEventListener('scroll', onMinibarScroll, {{passive: true}});
window.addEventListener('pageshow', onMinibarScroll);
onMinibarScroll();
window.addEventListener('touchmove', onMinibarScroll, {{passive: true}});
mbBar.addEventListener('click', function(e) {{
  if (e.target.closest && (e.target.closest('.mb-pill') || e.target.closest('#mb-menu') || e.target.closest('.pillx'))) return;
  closeMbMenu();
  /* Panel tap lands in the search box (Dave, Dec 13, 2026): focus first,
     inside the tap gesture so iOS raises the keyboard, then glide so the
     search box sits at the viewport top. preventScroll keeps the focus
     itself from jumping the page. */
  var q = document.getElementById('q'); if (!q) return;
  q.focus({{preventScroll: true}});
  var y = q.getBoundingClientRect().top + (window.scrollY || 0);
  window.scrollTo({{top: Math.max(0, y - 12), behavior: 'smooth'}});
}});
var SAVEDK = 'gcmarkers.saved.v1', savedSet = {{}}, savedOnly = false;
try {{ savedSet = JSON.parse(localStorage.getItem(SAVEDK) || '{{}}') || {{}}; }} catch (e) {{ savedSet = {{}}; }}
var favBtn = document.getElementById('favbtn');
function paintFavs() {{
  document.querySelectorAll('.fav').forEach(function(s) {{
    var on = !!savedSet[s.getAttribute('data-fav')];
    s.textContent = on ? '\u2605' : '\u2606';
    s.setAttribute('aria-pressed', on ? 'true' : 'false');
    s.classList.toggle('on', on);
  }});
  var n = Object.keys(savedSet).length;
  favBtn.textContent = '\u2605 Saved' + (n ? ' (' + n + ')' : '');
  favBtn.setAttribute('aria-pressed', savedOnly ? 'true' : 'false');
}}
function toggleFav(slug) {{
  if (savedSet[slug]) delete savedSet[slug]; else savedSet[slug] = true;
  try {{ localStorage.setItem(SAVEDK, JSON.stringify(savedSet)); }} catch (e) {{}}
  paintFavs(); apply();
}}
document.querySelectorAll('.fav').forEach(function(s) {{
  s.addEventListener('click', function(ev) {{ ev.preventDefault(); ev.stopPropagation(); toggleFav(s.getAttribute('data-fav')); }});
  s.addEventListener('keydown', function(ev) {{ if (ev.key === 'Enter' || ev.key === ' ') {{ ev.preventDefault(); ev.stopPropagation(); toggleFav(s.getAttribute('data-fav')); }} }});
}});
favBtn.addEventListener('click', function() {{ savedOnly = !savedOnly; paintFavs(); apply(); scrollToSearch(); }});

/* ---------- Places UX parity (Dec 13, 2026): scroll reset, empty state, Near me ---------- */
function scrollToSearch() {{
  var w = document.getElementById('searchwrap'); if (!w) return;
  var y = w.getBoundingClientRect().top + (window.scrollY || 0);
  window.scrollTo({{top: Math.max(0, y), behavior: 'smooth'}});
}}
function updateEmpty(n) {{
  var es = document.getElementById('emptystate'); if (!es) return;
  var list = document.getElementById('list');
  if (n > 0) {{ es.hidden = true; list.style.minHeight = ''; return; }}
  var blockers = [], esc = '';
  var needle = q.value.trim();
  if (needle) {{ blockers.push('search \u201C' + needle + '\u201D'); esc += '<button type="button" data-empty="q">Clear search</button>'; }}
  if (fam !== 'all') {{ var on = document.querySelector('.fbtn[data-fam].on'); blockers.push('family: ' + (on ? (on.getAttribute('data-label') || fam) : fam)); esc += '<button type="button" data-empty="fam">All families</button>'; }}
  if (savedOnly) {{ blockers.push('saved only'); esc += '<button type="button" data-empty="saved">Show all markers</button>'; }}
  if (nearOn) {{ blockers.push('Near me (' + (nearRadius === 'nearest' ? 'nearest 50' : nearRadius + ' mi') + ')'); esc += '<button type="button" data-empty="near">Turn off Near me</button>'; }}
  document.getElementById('emptytext').textContent = 'Held back by: ' + (blockers.join(' \u00B7 ') || 'the current filters') + '. Lift one and the list comes back:';
  document.getElementById('emptyescapes').innerHTML = esc + '<button type="button" data-empty="all">Clear all filters</button>';
  es.hidden = false;
  var w = document.getElementById('searchwrap');
  if (w) {{ var qTop = w.getBoundingClientRect().top + (window.scrollY || 0); var gTop = list.getBoundingClientRect().top + (window.scrollY || 0); list.style.minHeight = Math.max(0, qTop + window.innerHeight - gTop) + 'px'; }}
  es.querySelectorAll('[data-empty]').forEach(function(b) {{
    b.addEventListener('click', function() {{
      var k = b.getAttribute('data-empty');
      if (k === 'q' || k === 'all') {{ q.value = ''; document.getElementById('searchwrap').classList.remove('has-q'); }}
      if (k === 'fam' || k === 'all') {{ fam = 'all'; document.querySelectorAll('.fbtn[data-fam]').forEach(function(x) {{ x.classList.toggle('on', x.getAttribute('data-fam') === 'all'); }}); }}
      if (k === 'saved' || k === 'all') {{ savedOnly = false; paintFavs(); }}
      if (k === 'near' || k === 'all') {{ if (nearOn) {{ setNearOff(); return; }} }}
      apply(); scrollToResultsTop();
    }});
  }});
}}
var NEARK = 'gcmarkers.near.v1', nearOn = false, nearPos = null, nearRadius = '25', nearSet = null;
try {{ var _np = JSON.parse(localStorage.getItem(NEARK) || 'null'); if (_np) {{ nearOn = !!_np.on; nearRadius = String(_np.radius || '25'); }} }} catch (e) {{}}
var nearBtn = document.getElementById('nearbtn'), nearBar = document.getElementById('nearbar'), nearMsg = document.getElementById('nearmsg');
function saveNear() {{ try {{ localStorage.setItem(NEARK, JSON.stringify({{on: nearOn, radius: nearRadius}})); }} catch (e) {{}} }}
function distMi(a, b, c, d) {{ var R = 3958.8, t = Math.PI / 180, dLa = (c - a) * t, dLo = (d - b) * t; var h = Math.pow(Math.sin(dLa / 2), 2) + Math.cos(a * t) * Math.cos(c * t) * Math.pow(Math.sin(dLo / 2), 2); return 2 * R * Math.asin(Math.sqrt(h)); }}
function fmtD(d) {{ return d < 10 ? d.toFixed(1) : String(Math.round(d)); }}
function nearOk(row) {{
  if (!nearOn || !nearPos) return true;
  if (row._dist == null) return false;
  if (nearRadius === 'nearest') return !!nearSet[row.querySelector('.fav').getAttribute('data-fav')];
  return row._dist <= +nearRadius;
}}
function sortRows() {{
  var sorted = rows.slice().sort(function(a, b) {{
    if (nearOn && nearPos) {{ var da = a._dist == null ? 1e9 : a._dist, db = b._dist == null ? 1e9 : b._dist; if (da !== db) return da - db; }}
    return a._idx - b._idx;
  }});
  var list = document.getElementById('list');
  sorted.forEach(function(r) {{ list.appendChild(r); }});
}}
function paintNear() {{
  nearBtn.setAttribute('aria-pressed', nearOn ? 'true' : 'false');
  nearBtn.classList.toggle('on', nearOn);
  nearBar.hidden = !nearOn;
  document.querySelectorAll('[data-near-radius]').forEach(function(b) {{ b.classList.toggle('on', b.getAttribute('data-near-radius') === nearRadius); }});
  rows.forEach(function(row) {{
    var sp = row.querySelector('.dist');
    if (sp) sp.textContent = (nearOn && nearPos && row._dist != null) ? ' · 📍 ' + fmtD(row._dist) + ' mi' : '';
  }});
}}
function showNearMsg(t) {{ nearMsg.textContent = t; nearMsg.hidden = !t; }}
function computeNear() {{
  rows.forEach(function(row) {{
    var la = parseFloat(row.getAttribute('data-lat')), ln = parseFloat(row.getAttribute('data-lng'));
    row._dist = (isFinite(la) && isFinite(ln)) ? distMi(nearPos.lat, nearPos.lng, la, ln) : null;
  }});
  var withD = rows.filter(function(r) {{ return r._dist != null; }}).sort(function(a, b) {{ return a._dist - b._dist; }});
  nearSet = {{}};
  withD.slice(0, 50).forEach(function(r) {{ nearSet[r.querySelector('.fav').getAttribute('data-fav')] = true; }});
}}
function setNearOff() {{ nearOn = false; nearPos = null; saveNear(); paintNear(); sortRows(); apply(); }}
function requestNear(scroll) {{
  if (!navigator.geolocation) {{ showNearMsg('This device cannot share its location, so Near me is unavailable here.'); if (nearOn) setNearOff(); return; }}
  navigator.geolocation.getCurrentPosition(function(p) {{
    nearPos = {{lat: p.coords.latitude, lng: p.coords.longitude}};
    try {{ localStorage.setItem('gcloc.geoGranted.v1','1'); }} catch(e) {{}}
    nearOn = true; saveNear(); showNearMsg(''); computeNear(); paintNear(); sortRows(); apply();
    if (scroll) scrollToSearch();
  }}, function(err) {{
    if (nearOn && nearPos) {{ showNearMsg('Could not refresh your location - showing distances from the last fix.'); return; }}
    if (nearOn) setNearOff();
    showNearMsg(err && err.code === 1 ? 'Location is off for this page. Allow location access and tap Near me again - your list is unchanged.' : 'No location signal just now. Your list is unchanged - tap Near me to try again.');
  }}, {{enableHighAccuracy: false, timeout: 10000, maximumAge: 300000}});
}}
nearBtn.addEventListener('click', function() {{ if (nearOn) setNearOff(); else requestNear(true); }});
document.querySelectorAll('[data-near-radius]').forEach(function(b) {{
  b.addEventListener('click', function() {{ nearRadius = b.getAttribute('data-near-radius'); saveNear(); paintNear(); apply(); scrollToSearch(); }});
}});
paintNear();
if (nearOn) requestNear(false);
paintFavs();
updateCounts();
updateMinibar();
</script>
</body>
</html>"""


def patch_summary(counties):
    """Surgical additions to index.html. Returns a dict of what was done."""
    p = REPO / "index.html"
    src = p.read_text()
    done = {"ledger_links": 0, "browse_section": False, "map_links": 0}

    # 1. ledger table county names -> links
    for county in COUNTY_ORDER:
        old = f"<td>{county}</td>"
        if old in src:
            src = src.replace(old, f'<td><a href="{county_slug(county)}/">{county}</a></td>', 1)
            done["ledger_links"] += 1

    # 2. Browse the collections section (new §9, before the footer)
    if "Browse the collections" not in src:
        cards = []
        for county in COUNTY_ORDER:
            n = len(counties[county])
            cards.append(
                f'<div class="tile"><a href="{county_slug(county)}/" style="text-decoration:none;color:inherit">'
                f'<span class="n">{n}</span><span class="l">{esc(county)} County &rarr;</span></a></div>')
        section = ('<h2><span class="no">§9</span>Browse the collections</h2>\n'
                   '<p>The whole catalogue, county by county. Open a county to search its markers, '
                   'filter them by family, and read the words on each plaque.</p>\n'
                   f'<div class="tiles">{"".join(cards)}</div>\n\n')
        src = src.replace("<footer>", section + "<footer>", 1)
        done["browse_section"] = True

    # 3. map popup Details links — only if every point matches exactly one record
    # NOTE (Dec 12, 2026): once a build has SLUGS, this whole step is skipped
    # and the live map block in index.html is maintained by direct edits there;
    # the new_block below is only the from-scratch template (kept in sync by hand).
    m = re.search(r"var PTS = (\[.*?\]);", src, re.S)
    if m and "var SLUGS" not in src:
        pts = json.loads(m.group(1))
        # the summary map's family indices, in its FAMS order
        fam_idx = {"California Historical Landmark": 0, "E Clampus Vitus": 1,
                   "Native Sons/Daughters": 2, "County/Local": 3, "Other organization": 4}
        lookup = {}
        for county, recs in counties.items():
            for r in recs:
                key = (round(r["latitude"], 5), round(r["longitude"], 5), r["name"], fam_idx[r["markerType"]])
                lookup.setdefault(key, []).append(f'{county_slug(county)}/{r["slug"]}')
        slugs, ok = [], True
        for pt in pts:
            hits = lookup.get((round(pt[0], 5), round(pt[1], 5), pt[3], pt[2]), [])
            if len(hits) != 1:
                ok = False
                break
            slugs.append(hits[0])
        if ok:
            src = src.replace(m.group(0), m.group(0) + "\nvar SLUGS = " + json.dumps(slugs) + ";", 1)
            src = src.replace("PTS.forEach(function(p) {", "PTS.forEach(function(p, i) {", 1)
            old_popup = "+ ' County')"
            new_popup = "+ ' County<br><a href=\"' + SLUGS[i] + '.html\">Details &rarr;</a>')"
            assert old_popup in src
            src = src.replace(old_popup, new_popup, 1)
            done["map_links"] = len(slugs)

    # 4. Map filter pills for the §5 map (Dave, Nov 16, 2026): TWO pill groups
    # with AND logic between them — group 1 marker families, group 2 counties.
    # A marker shows only when it matches the selected family AND the selected
    # county; within a group a single pill is selected ("All"/"All families"
    # by default). Markers are held in per-county layer groups and re-dealt on
    # every selection; the map fits to whatever remains visible.
    done["map_pills"] = False
    if "county-pills" not in src:
        pill_css = (
            "\n  /* map filter pills (§5): family group + county group, AND logic */\n"
            "  .county-pills { display:flex; flex-wrap:wrap; gap:8px; align-items:center; margin:10px 0 4px; }\n"
            "  .county-pills .grouplabel { font-family:Helvetica,Arial,sans-serif; font-size:11.5px;\n"
            "    letter-spacing:.08em; text-transform:uppercase; color:#6d675c; margin-right:2px; }\n"
            "  .cpill, .fpill { font-family:Helvetica,Arial,sans-serif; font-size:13.5px; padding:6px 14px;\n"
            "    border-radius:999px; border:1.5px solid #2b2620; background:transparent; color:#2b2620;\n"
            "    cursor:pointer; }\n"
            "  .cpill:hover, .fpill:hover { background:#e9e2d0; }\n"
            "  .cpill.active, .fpill.active { background:#2b2620; color:#fffdf8; font-weight:bold; }\n")
        if "</style>" in src:
            src = src.replace("</style>", pill_css + "</style>", 1)
        fam_pills = ['<button class="fpill active" data-fam="all" onclick="setFam(\'all\')">All families</button>']
        for idx, label in [(0, "CHL"), (3, "County / Local"), (1, "E Clampus Vitus"),
                           (2, "Native Sons/Daughters"), (4, "Other")]:
            fam_pills.append(
                f'<button class="fpill" data-fam="{idx}" onclick="setFam(\'{idx}\')">{esc(label)}<span class="fcount"></span></button>')
        county_pills = ['<button class="cpill active" data-county="All" onclick="setCounty(\'All\')">All<span class="fcount"></span></button>']
        for county in sorted(counties):
            county_pills.append(
                f'<button class="cpill" data-county="{esc(county)}" '
                f'onclick="setCounty(\'{esc(county)}\')">{esc(county)}<span class="fcount"></span></button>')
        pills_html = (
            '<style>.fpill .fcount,.cpill .fcount{opacity:.72;font-weight:600}.fpill.zero,.cpill.zero{opacity:.55}.fpill.zero.active,.cpill.zero.active{opacity:1}</style>'
            '<div class="county-pills" role="group" aria-label="Filter the map by marker family">'
            '<span class="grouplabel">Family</span>' + "".join(fam_pills) + "</div>\n"
            '<div class="county-pills" role="group" aria-label="Filter the map by county">'
            '<span class="grouplabel">County</span>' + "".join(county_pills) + "</div>\n")
        src = src.replace('<div id="map"></div>', pills_html + '<div id="map"></div>', 1)

        old_block = re.search(
            r"var bounds = \[\];.*?map\.fitBounds\(bounds, \{ padding: \[12, 12\] \}\);\n", src, re.S)
        if old_block:
            # NOTE (Jan 1, 2027): the catalogue map's legend control
            # (addLegendControl, mirroring the Places pages' legend)
            # likewise lives in index.html only, beside the map
            # creation line; it is not part of this replaced block.
            # NOTE (Dec 13, 2026): the catalogue map's blue dot (reader
            # location, permission-gated) lives in index.html beside the
            # tileLayer line - it is not part of this replaced block.
            new_block = (
                "var ALLB = [];\n"
                "var GROUPS = {}, BOUNDS_BY = {}, MARKERS = [], VISREC = [];\n"
                "PTS.forEach(function(p, i) {\n"
                "  ALLB.push([p[0], p[1]]);\n"
                "  var c = p[4];\n"
                "  if (!GROUPS[c]) { GROUPS[c] = L.layerGroup(); BOUNDS_BY[c] = []; }\n"
                "  BOUNDS_BY[c].push([p[0], p[1]]);\n"
                "  var html = '<strong>' + p[3].replace(/</g,'&lt;') + '</strong><br>' + FAMS[p[2]] + ' \\u00b7 ' + p[4] + ' County<br><a href=\"' + SLUGS[i] + '.html\">Details &rarr;</a>';\n"
                "  var mk = L.circleMarker([p[0], p[1]], { radius: 4.5, weight: 0, fillColor: COLORS[p[2]], fillOpacity: 0.85, interactive: false });\n"
                "  var hit = L.circleMarker([p[0], p[1]], { radius: 21, weight: 0, color: 'rgba(0,0,0,0)', fillColor: '#000000', fillOpacity: 0 });\n"
                "  hit.on('click', function(e) {\n"
                "    var best = null, bd = 1e18, pt = map.latLngToContainerPoint(e.latlng);\n"
                "    VISREC.forEach(function(q) { var d = pt.distanceTo(map.latLngToContainerPoint(q.ll)); if (d < bd) { bd = d; best = q; } });\n"
                "    if (best) L.popup().setLatLng(best.ll).setContent(best.h).openOn(map);\n"
                "  });\n"
                "  MARKERS.push({ m: mk, hit: hit, c: c, f: p[2], ll: [p[0], p[1]], h: html });\n"
                "});\n"
                "var SELF = 'all', SELC = 'All';\n"
                "function applyFilter() {\n"
                "  var vis = [];\n"
                "  VISREC = [];\n"
                "  Object.keys(GROUPS).forEach(function(c) { GROUPS[c].clearLayers(); if (map.hasLayer(GROUPS[c])) map.removeLayer(GROUPS[c]); });\n"
                "  MARKERS.forEach(function(r) {\n"
                "    if ((SELC === 'All' || r.c === SELC) && (SELF === 'all' || r.f === SELF)) { r.m.addTo(GROUPS[r.c]); r.hit.addTo(GROUPS[r.c]); vis.push(r.ll); VISREC.push(r); }\n"
                "  });\n"
                "  Object.keys(GROUPS).forEach(function(c) { if (GROUPS[c].getLayers().length) GROUPS[c].addTo(map); });\n"
                "  updateMapCounts();\n"
                "  map.fitBounds(vis.length ? vis : (SELC !== 'All' && BOUNDS_BY[SELC] ? BOUNDS_BY[SELC] : ALLB), { padding: [24, 24] });\n"
                "}\n"
                "function updateMapCounts() {\n"
                "  var fc = {}, cc = {}, fa = 0, ca = 0;\n"
                "  MARKERS.forEach(function(r) {\n"
                "    if (SELC === 'All' || r.c === SELC) { fc[r.f] = (fc[r.f] || 0) + 1; fa++; }\n"
                "    if (SELF === 'all' || r.f === SELF) { cc[r.c] = (cc[r.c] || 0) + 1; ca++; }\n"
                "  });\n"
                "  document.querySelectorAll('.fpill').forEach(function(b) { var k = b.getAttribute('data-fam'), sp = b.querySelector('.fcount'); var n = (k === 'all' ? fa : (fc[parseInt(k, 10)] || 0)); if (sp) sp.textContent = ' (' + n + ')'; b.classList.toggle('zero', n === 0); });\n"
                "  document.querySelectorAll('.cpill').forEach(function(b) { var k = b.getAttribute('data-county'), sp = b.querySelector('.fcount'); var n = (k === 'All' ? ca : (cc[k] || 0)); if (sp) sp.textContent = ' (' + n + ')'; b.classList.toggle('zero', n === 0); });\n"
                "}\n"
                "function markActive(sel, attr, val) {\n"
                "  var bs = document.querySelectorAll(sel);\n"
                "  for (var j = 0; j < bs.length; j++) bs[j].classList.toggle('active', bs[j].getAttribute(attr) === val);\n"
                "}\n"
                "function setFam(f) { SELF = (f === 'all') ? 'all' : parseInt(f, 10); markActive('.fpill', 'data-fam', f); applyFilter(); }\n"
                "function setCounty(c) { SELC = c; markActive('.cpill', 'data-county', c); applyFilter(); }\n"
                "applyFilter();\n"
                "var _q = new URLSearchParams(location.search);\n"
                "if (_q.get('fam') !== null && ['0','1','2','3','4'].indexOf(_q.get('fam')) >= 0) setFam(_q.get('fam'));\n"
                "if (_q.get('county') && BOUNDS_BY[_q.get('county')]) setCounty(_q.get('county'));\n")
            src = src.replace(old_block.group(0), new_block, 1)
            done["map_pills"] = True


    # 5. Clickable charts, Money Buddy style (Dave, Nov 16, 2026): a county
    # bar (§1 bars, §3 coverage rows) links to that county's list page; a
    # family element (§2 donut segment or legend row) jumps to the §5 map
    # with that family preselected in the pill filter. Whole elements are
    # the targets, with a pointer cursor + hover fade.
    done["chart_links"] = 0
    if "chartlink" not in src:
        chart_css = (
            "\n  /* clickable chart elements */\n"
            "  svg a.chartlink { cursor:pointer; }\n"
            "  svg a.chartlink:hover { opacity:.72; }\n"
            "  ul.legend a.chartlink { color:inherit; text-decoration:none; display:block; cursor:pointer; }\n"
            "  ul.legend li:hover { background:#f3eddc; }\n")
        if "</style>" in src:
            src = src.replace("</style>", chart_css + "</style>", 1)

        # §1 + §3 county rows: label + bar(s) + value, wrapped in one anchor
        row_re = re.compile(
            r'(<text x="102" y="[\d.]+" text-anchor="end" class="clabel">([A-Za-z ]+)</text>'
            r'(?:<rect[^/]*/>)+'
            r'<text x="[\d.]+" y="[\d.]+" class="cvalue">[^<]*</text>)')
        def _wrap_row(m):
            county = m.group(2)
            if county not in counties:
                return m.group(0)
            done["chart_links"] += 1
            return (f'<a class="chartlink" href="{county_slug(county)}/">'
                    f'<title>{esc(county)} County markers</title>{m.group(1)}</a>')
        src = row_re.sub(_wrap_row, src)

        # §2 donut segments: family identified by its stroke colour
        fam_by_color = {"#b8860b": 0, "#9a3b26": 1, "#2e5e4e": 2,
                        "#31597f": 3, "#8a8378": 4}
        seg_re = re.compile(r'<circle cx="130\.0" cy="130\.0" r="104\.0"[^>]*stroke="(#[0-9a-f]{6})"[^>]*/>')
        def _wrap_seg(m):
            idx = fam_by_color.get(m.group(1))
            if idx is None:
                return m.group(0)
            done["chart_links"] += 1
            return (f'<a class="chartlink" href="#map" onclick="setFam(\'{idx}\')">'
                    f'<title>Show this family on the map</title>{m.group(0)}</a>')
        src = seg_re.sub(_wrap_seg, src)

        # §2 legend rows: family identified by the dot's background colour
        leg_re = re.compile(
            r'<li>(<span class="dot" style="background:(#[0-9a-f]{6})"></span>.*?)</li>')
        def _wrap_leg(m):
            idx = fam_by_color.get(m.group(2))
            if idx is None:
                return m.group(0)
            done["chart_links"] += 1
            return (f'<li><a class="chartlink" href="#map" onclick="setFam(\'{idx}\')">'
                    f'{m.group(1)}</a></li>')
        src = leg_re.sub(_wrap_leg, src)
    # 6. Analytics Buddy visitor beacon on the front page (fleet counter;
    # added to the generator Nov 16, 2026 so rebuilds keep it — Analytics
    # Buddy's hand-insert is superseded by this guard: never duplicate it).
    done["beacon"] = "visitor-counter" in src
    if not done["beacon"] and "</body>" in src:
        src = src.replace(
            "</body>",
            '<script async src="https://visitor-counter.dave-5d7.workers.dev/beacon.js" '
            'data-site="gold-country-markers"></script>\n</body>', 1)
        done["beacon"] = True

    # 7. Dark mode for the front page (Dave, Nov 16, 2026): the same palette
    # swap as the generated pages, plus this page's hard-coded pieces — stat
    # tiles, the pill rows (dark text on a transparent ground would vanish on
    # a dark page), the legend hover, and the §3 chart's light track bars.
    done["dark_mode"] = "prefers-color-scheme" in src
    if not done["dark_mode"] and "</style>" in src:
        dark_css = (
            "\n  :root { color-scheme:light dark; }\n"
            "  /* dark mode — visitor's system setting; light theme untouched */\n"
            "  @media (prefers-color-scheme: dark) {\n"
            "    :root { --paper:#16130f; --ink:#ede4d3; --muted:#a79b85; --rule:#453d2f; --accent:#e08a6d; --gold:#d9a92c; }\n"
            "    .tile, .note { background:#221e18; }\n"
            "    .county-pills .grouplabel { color:#a79b85; }\n"
            "    .cpill, .fpill { border-color:var(--ink); color:var(--ink); }\n"
            "    .cpill:hover, .fpill:hover { background:#2c271e; }\n"
            "    .cpill.active, .fpill.active { background:var(--ink); color:#16130f; }\n"
            "    ul.legend li:hover { background:#26221b; }\n"
            "    rect[fill=\"#e7ddc8\"] { fill:#3a342a; }\n"
            "    .leaflet-container { background:#221e18; }\n"
            "  }\n")
        src = src.replace("</style>", dark_css + "</style>", 1)
        done["dark_mode"] = True

    # 8. All-markers tile at the head of the §9 Browse tiles (Dave, Nov 20,
    # 2026): one list for the whole catalogue, standard filter treatment.
    done["all_tile"] = "all.html" in src
    if not done["all_tile"]:
        anchor = src.find("Browse the collections")
        tiles_at = src.find('<div class="tiles">', anchor) if anchor > -1 else -1
        if tiles_at > -1:
            total_all = sum(len(v) for v in counties.values())
            tile = (f'<div class="tile"><a href="all.html" style="text-decoration:none;color:inherit">'
                    f'<span class="n">{total_all}</span><span class="l">All markers — one list &rarr;</span></a></div>')
            src = src[:tiles_at + len('<div class="tiles">')] + tile + src[tiles_at + len('<div class="tiles">'):]
            done["all_tile"] = True

    # 9. §3 bars encode each county's coverage fraction, not the raw count on
    # a shared scale (Dave, Nov 22, 2026): gold fill = N/M of the track, so a
    # full bar means a complete county; the label gains the percentage.
    done["coverage_bars"] = 0
    i3 = src.find("State landmark coverage")
    if i3 > -1:
        end3 = src.find("</svg>", i3)
        seg = src[i3:end3]
        pat = re.compile(
            r'(<rect[^>]*fill="#e7ddc8"/>)'
            r'(<rect[^>]*fill="#b8860b"/>)'
            r'(<text[^>]*class="cvalue">)'
            r'(\d+) of (\d+)(?: · \d+%)?'
            r'(</text>)')

        def _cov(m):
            bg, fg, open_t, n, d, close_t = m.groups()
            n, d = int(n), int(d)
            track = float(re.search(r'width="([\d.]+)"', bg).group(1))
            fg = re.sub(r'width="[\d.]+"', f'width="{n / d * track:.1f}"', fg, count=1)
            return f"{bg}{fg}{open_t}{n} of {d} · {round(100 * n / d)}%{close_t}"

        seg, cnt = pat.subn(_cov, seg)
        if cnt:
            src = src[:i3] + seg + src[end3:]
            done["coverage_bars"] = cnt

    p.write_text(src)
    return done


def main():
    counties = load_records()
    total = 0
    for county in COUNTY_ORDER:
        recs = counties[county]
        cslug = county_slug(county)
        cdir = REPO / cslug
        cdir.mkdir(exist_ok=True)
        (cdir / "index.html").write_text(county_page(county, recs, cslug))
        for r in recs:
            (cdir / f'{r["slug"]}.html').write_text(detail_page(r, cslug))
            total += 1
        print(f"{county}: {len(recs)} detail pages + list page")
    print(f"detail pages total: {total}")
    (REPO / "all.html").write_text(all_page(counties))
    print(f"all-markers listing: all.html ({total} rows)")
    done = patch_summary(counties)
    print("summary patch:", done)
    (REPO / "version.json").write_text(json.dumps({"build": BUILD_STAMP}) + "\n")
    print("version.json:", BUILD_STAMP)


if __name__ == "__main__":
    sys.exit(main())
