"""Step 1b, part 1 - desk ground check of every candidate site against the rest of OpenStreetMap.

Extracts, once, the OSM polygons that touch a site, then measures what share of each site is mapped as
water, buildings, restricted land (military, airport, rail, landfill, quarry, cemetery) and so on, both for
the whole site and for the 150 m around the point the siting model routes to.
Usage: python 01b_ground_check.py [path to the OSM multipolygon geopackage, first run only]
"""
import os
import sys

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely

import core

EXTRACT = os.path.join(core.DATA, "OSM_polygons_on_candidates_32644.gpkg")
COLS = ["building", "landuse", "natural", "leisure", "amenity", "military", "aeroway", "man_made", "tourism", "historic", "boundary", "name", "other_tags"]
SEA = os.path.join(core.DATA, "OSM_sea_32644.gpkg")
RADIUS = 150
UNUSABLE = ["sea", "water", "restricted", "port", "protected"]  # nobody can put a neighbourhood space here


def classes(o):
    tag = o.other_tags.fillna("")
    lu, na, am = o.landuse.fillna(""), o.natural.fillna(""), o.amenity.fillna("")
    nob = o.building.isna()
    return {
        "water": na.isin(["water", "bay", "wetland", "beach"]) | lu.isin(["reservoir", "basin", "salt_pond", "aquaculture"]) | tag.str.contains('"(?:water|wetland|waterway)"=>', regex=True),
        "building": ~nob,
        "restricted": nob & (lu.isin(["military", "railway", "landfill", "quarry", "cemetery", "port", "harbour"]) | o.military.notna() | o.aeroway.notna() | am.isin(["prison", "grave_yard"]) | o.man_made.isin(["wastewater_plant", "water_works", "storage_tank"])),
        "port": nob & o.name.fillna("").str.contains(r"\bPort\b", regex=True) & lu.eq("industrial"),
        "industrial": nob & lu.isin(["industrial", "depot"]),
        "institution": nob & (am.isin(["school", "college", "university", "hospital", "place_of_worship"]) | lu.isin(["education", "institutional", "religious"])),
        "residential_commercial": nob & lu.isin(["residential", "commercial", "retail"]),
        "green_or_open": nob & (lu.isin(["grass", "meadow", "farmland", "forest", "recreation_ground", "village_green", "orchard", "greenfield", "brownfield"]) | na.isin(["scrub", "grassland", "wood", "heath", "sand", "bare_rock"]) | o.leisure.notna()),
        "protected": nob & (o["boundary"].isin(["protected_area", "national_park"]) | o.leisure.eq("nature_reserve")),
    }


def sea_polygon(src, bounds):
    """Seaward side of the OSM coastline inside a box around the sites."""
    box = shapely.box(*bounds).buffer(3000, join_style="mitre")
    ll = gpd.GeoSeries([box], crs=32644).to_crs(4326).total_bounds
    c = gpd.read_file(src, layer="lines", bbox=tuple(ll), columns=["other_tags"])
    c = c[c.other_tags.fillna("").str.contains('"natural"=>"coastline"')].to_crs(32644)
    parts = shapely.get_parts(shapely.polygonize([shapely.node(shapely.union_all([*c.geometry.values, box.boundary]))]))
    parts = parts[shapely.contains(box, shapely.point_on_surface(parts))]
    return gpd.GeoSeries([max(parts, key=lambda g: g.bounds[2] * 1e9 + g.area)], crs=32644)


def main():
    p = gpd.read_file(os.path.join(core.LAYERS, "candidate_sites.gpkg"))
    pt = gpd.points_from_xy(p.x, p.y)
    zone = gpd.GeoSeries(shapely.union(p.geometry.values, shapely.buffer(pt, RADIUS)), crs=32644)
    if not os.path.exists(EXTRACT):
        o = gpd.read_file(sys.argv[1], layer="multipolygons", bbox=tuple(zone.to_crs(4326).total_bounds), columns=COLS)
        o = o[o[[c for c in COLS if c not in ("name", "other_tags")]].notna().any(axis=1) | o.other_tags.fillna("").str.contains("water")].to_crs(32644)
        o["geometry"] = shapely.make_valid(o.geometry.values)
        o = o.iloc[np.unique(o.sindex.query(zone.values, predicate="intersects")[1])]
        use = o[[c for c in COLS if c not in ("name", "other_tags", "boundary")]].notna().any(axis=1)
        o = o[use | ~o["boundary"].isin(["administrative", "political", "postal_code", "place"])]
        o.to_file(EXTRACT, driver="GPKG")
    if not os.path.exists(SEA):
        sea_polygon(sys.argv[1], zone.total_bounds).to_frame("geometry").to_file(SEA, driver="GPKG")
    o, sea = gpd.read_file(EXTRACT), gpd.read_file(SEA).geometry.iloc[0]
    out = p[["site_id", "area_ha", "x", "y"]].copy()
    disc = shapely.buffer(pt, RADIUS)
    shapes = {"sea": sea, **{k: shapely.union_all(o.geometry.values[m.to_numpy()]) for k, m in classes(o).items()}}
    shapes["unusable"] = shapely.union_all([shapes[k] for k in UNUSABLE])
    gpd.GeoSeries([shapes["unusable"]], crs=32644).to_frame("geometry").to_file(os.path.join(core.DATA, "Unusable_land_32644.gpkg"), driver="GPKG")
    for name, u in shapes.items():
        shapely.prepare(u)
        out[f"{name}_share"] = shapely.area(shapely.intersection(p.geometry.values, u)) / p.area
        out[f"{name}_near_point"] = shapely.area(shapely.intersection(disc, u)) / shapely.area(disc)
        out[f"point_in_{name}"] = shapely.contains(u, pt)
    named = o[o.name.notna() & o.building.isna()]
    q = gpd.sjoin(gpd.GeoDataFrame(p[["site_id"]], geometry=pt, crs=32644), named[["name", "geometry"]], predicate="within")
    out["osm_name_at_point"] = out.site_id.map(q.groupby("site_id").name.agg(lambda v: "; ".join(sorted(set(v)))))
    out["point_in_site"] = shapely.contains(p.geometry.values, pt)
    out.to_csv(os.path.join(core.TABLES, "d1_ground_check_osm.csv"), index=False)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 40)
    print(len(o), "OSM polygons")
    print(out[["site_id", "area_ha"] + [c for c in out if c.endswith("_share")]].round(2).to_string())
    print(out[["site_id", "point_in_site"] + [c for c in out if c.endswith("_near_point")] + ["osm_name_at_point"]].round(2).to_string())


if __name__ == "__main__":
    main()
