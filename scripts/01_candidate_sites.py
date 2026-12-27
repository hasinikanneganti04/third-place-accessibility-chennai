"""Step 1 - candidate sites: open land mapped in OpenStreetMap.

A site is an OpenStreetMap area inside the city that is tagged as grass, meadow, greenfield or brownfield land,
or as scrub, grassland or heath, covers at least 0.5 ha, and is not a building, park, sports ground or other
named use. Parks and sports grounds are left out because many already work as public places.

Usage: python 01_candidate_sites.py [path to the OSM multipolygon geopackage, first run only]
Outputs: data/OSM_open_land_32644.gpkg (first run), layers/candidate_sites.gpkg, candidates_summary.json
"""
import os
import sys

import geopandas as gpd
import numpy as np
import shapely

import core

LAND = os.path.join(core.DATA, "OSM_open_land_32644.gpkg")
LANDUSE, NATURAL = ["grass", "meadow", "greenfield", "brownfield"], ["scrub", "grassland", "heath"]
OTHER_USE = ["building", "leisure", "amenity", "military", "aeroway", "tourism", "historic", "sport", "shop", "office"]
MIN_HA = 0.5


def extract(src):
    q = lambda v: ",".join(f"'{x}'" for x in v)  # noqa: E731
    o = gpd.read_file(src, layer="multipolygons", where=f'landuse IN ({q(LANDUSE)}) OR "natural" IN ({q(NATURAL)})').to_crs(32644)
    o["geometry"] = shapely.make_valid(o.geometry.values)
    o = o[o.intersects(core.read("chennai_bound_32644.gpkg").union_all())]
    o["osm_ref"] = np.where(o.osm_way_id.notna(), "way/" + o.osm_way_id.astype(str), "relation/" + o.osm_id.astype(str))
    o[["osm_ref", "name", "landuse", "natural", *OTHER_USE, "geometry"]].to_file(LAND, driver="GPKG")


def main():
    if not os.path.exists(LAND):
        extract(sys.argv[1])
    o = gpd.read_file(LAND)
    n = {"open_land_areas_in_city": len(o)}
    o["land_type"] = o.landuse.where(o.landuse.isin(LANDUSE)).fillna(o.natural)
    o = o[o[OTHER_USE].isna().all(axis=1) & (o.landuse.isna() | o.landuse.isin(LANDUSE))]
    n["without_another_use"] = len(o)
    o["geometry"] = o.intersection(core.read("chennai_bound_32644.gpkg").union_all()).buffer(0)
    o["area_ha"] = o.area / 1e4
    p = o[o.area_ha >= MIN_HA].sort_values(["area_ha", "osm_ref"], ascending=[False, True]).reset_index(drop=True)
    p.insert(0, "site_id", [f"S{i + 1:03d}" for i in range(len(p))])
    pt = p.geometry.representative_point()  # always inside the site
    p["x"], p["y"] = pt.x, pt.y
    d = core.load_demand()
    vh = core.xy(d[d.priority_class == core.VH])
    p["vh_cells_inside"] = [int(shapely.contains_xy(g, vh[:, 0], vh[:, 1]).sum()) for g in p.geometry]
    p[["site_id", "osm_ref", "name", "land_type", "area_ha", "x", "y", "vh_cells_inside", "geometry"]].to_file(os.path.join(core.LAYERS, "candidate_sites.gpkg"), driver="GPKG")
    out = {**n, "min_ha": MIN_HA, "sites": len(p), "area_ha": p.area_ha.sum(), "median_ha": p.area_ha.median(), "by_type": p.land_type.value_counts().to_dict()}
    core.save_json("candidates_summary.json", out)
    print(out)


if __name__ == "__main__":
    main()
