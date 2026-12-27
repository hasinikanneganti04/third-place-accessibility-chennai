"""Ground check, part 2 (run after 02) - ground_check.html: live satellite view of every site with its outline and routing point."""
import os

import geopandas as gpd
import pandas as pd

import core

p = gpd.read_file(os.path.join(core.LAYERS, "candidate_sites.gpkg"))
t = pd.read_csv(os.path.join(core.TABLES, "d1_ground_check_osm.csv")).set_index("site_id")
f = os.path.join(core.TABLES, "d1_ground_check_decisions.csv")
dec = pd.read_csv(f).set_index("site_id") if os.path.exists(f) else None
ll = gpd.GeoSeries(gpd.points_from_xy(p.x, p.y), crs=32644).to_crs(4326)
cards = []
for i, r in p.iterrows():
    x0, y0, x1, y1 = r.geometry.bounds
    h = max(x1 - x0, y1 - y0, 250) * .7
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    a, b = cx - h, cy + h
    s = 400 / (2 * h)
    polys = r.geometry.geoms if hasattr(r.geometry, "geoms") else [r.geometry]
    d = "".join("M" + " ".join(f"{(x - a) * s:.0f},{(b - y) * s:.0f}" for x, y in ring.coords) + "Z" for g in polys for ring in [g.exterior, *g.interiors])
    url = f"https://services.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/export?bbox={cx - h:.0f},{cy - h:.0f},{cx + h:.0f},{cy + h:.0f}&bboxSR=32644&imageSR=32644&size=400,400&format=jpg&f=image"
    o = t.loc[r.site_id]
    tags = ", ".join(f"{k.replace('_', ' ')} {100 * o[k + '_share']:.0f}%" for k in ("water", "building", "restricted", "industrial", "institution", "residential_commercial", "green_or_open") if o[k + "_share"] >= .05) or "nothing mapped"
    note = f"<br><b>{dec.decision[r.site_id]}</b>" + (f". Seen: {dec.seen_on_satellite[r.site_id]}" if isinstance(dec.seen_on_satellite[r.site_id], str) else "") if dec is not None else ""
    cards.append(f'<div class=c id={r.site_id}><div class=m><img src="{url}" alt="Satellite view of {r.site_id}"><svg viewBox="0 0 400 400"><path d="{d}"/><circle cx="{(r.x - a) * s:.0f}" cy="{(b - r.y) * s:.0f}" r="6"/></svg></div>'
                 f'<b>{r.site_id}</b> {r.area_ha:.1f} ha, view {2 * h:.0f} m wide <a href="https://www.google.com/maps/search/?api=1&query={ll[i].y:.6f},{ll[i].x:.6f}">map</a><br>OSM: {tags}{note}</div>')
html = f"""<!doctype html><meta charset=utf-8><title>GeoVision ground check</title><style>body{{font:14px sans-serif;margin:12px}}.g{{display:grid;grid-template-columns:repeat(auto-fill,300px);gap:12px}}.m{{position:relative;width:300px;height:300px}}.m *{{position:absolute;inset:0;width:300px;height:300px}}path{{fill:none;stroke:#0ff;stroke-width:3}}circle{{fill:#f0f;stroke:#fff;stroke-width:2}}</style>
<h2>Candidate sites from above</h2><p>Cyan: site outline from OpenStreetMap. Pink dot: the point the siting model walks to. Imagery loads live from Esri World Imagery (Esri, Maxar, Earthstar Geographics); its date varies by place. Land-use shares: OpenStreetMap contributors.</p><div class=g>{''.join(cards)}</div>"""
with open(os.path.join(core.ROOT, "ground_check.html"), "w", encoding="utf-8") as fh:
    fh.write(html)
print("cards", len(cards))
