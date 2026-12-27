"""Shared data loading, exact edge-tied routing and 2SFCA for the GeoVision flagship analyses.

Distance model (same as the submitted map):
    d(cell, space) = cell entry leg + network path + space entry leg
Points are tied to the nearest position on the nearest road SEGMENT, not to the nearest vertex.
"""
import json
import os

import geopandas as gpd
import numpy as np
import shapely
from scipy import sparse
from scipy.sparse.csgraph import dijkstra

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
OUT = os.path.join(ROOT, "outputs")
TABLES, FIGS, LAYERS = (os.path.join(OUT, d) for d in ("tables", "figures", "layers"))
for _d in (TABLES, FIGS, LAYERS, os.path.join(OUT, "_cache")):
    os.makedirs(_d, exist_ok=True)

CORRECTED = os.path.join(DATA, "corrected")  # written by 00_fix_category_typo.py
DEMAND, SUPPLY = "Chennai_Demand_AHP_FINAL_32644.gpkg", "Chennai_Public_Spaces_SUPPLY_MODEL_385_32644.gpkg"
WARD_SUMMARY = "Chennai_Ward_Underservice_Summary_32644.gpkg"
TYPO, TYPO_FIX = "sports_pla", "Sports Playground"

CUTOFF_M = 1200.0  # 15 min x 80 m/min
VH = "Very High Priority / Underserved"
CRITERIA = ["c1_access_def", "c2_dist_burden", "c3_pop_pressure", "c4_div_def"]
CRIT_LABEL = {"c1_access_def": "Access deficit", "c2_dist_burden": "Walking burden",
              "c3_pop_pressure": "Population pressure", "c4_div_def": "Diversity deficit"}
# Saaty matrix recovered from the submitted scores (see verify.py): reproduces the weights and CR = 0.01264.
AHP_MATRIX = np.array([[1, 3, 3, 5], [1 / 3, 1, 1, 3], [1 / 3, 1, 1, 2], [1 / 5, 1 / 3, 1 / 2, 1]])
RI4 = 0.90


def read(name, corrected=False, **kw):
    return gpd.read_file(os.path.join(CORRECTED if corrected else DATA, name), **kw)


def xy(gdf):
    return np.column_stack([gdf.geometry.x, gdf.geometry.y])


def ahp(mats):
    """Principal-eigenvector weights and consistency ratios for a stack of 4x4 matrices."""
    val, vec = np.linalg.eig(mats)
    k = val.real.argmax(-1)
    lam = np.take_along_axis(val.real, k[..., None], -1)[..., 0]
    w = np.abs(np.take_along_axis(vec.real, k[..., None, None], -1)[..., 0])
    return w / w.sum(-1, keepdims=True), (lam - 4) / 3 / RI4


W0, CR0 = ahp(AHP_MATRIX)


def save_json(name, obj):
    with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, default=lambda o: o.tolist())


def load_demand(corrected=True):
    """All 48,269 cells in demand_uid order, with snapped coordinates for the 48,102 connected ones.
    corrected=False gives the layer exactly as submitted (category typo included)."""
    d = read(DEMAND, corrected).sort_values("demand_uid").reset_index(drop=True)
    snap = read("Chennai_Population_Demand_CONNECTED_SNAPPED_32644.gpkg", columns=["demand_uid"]).set_index("demand_uid")
    d["connected"] = d.demand_uid.isin(snap.index)
    d["sx"] = d.demand_uid.map(snap.geometry.x)
    d["sy"] = d.demand_uid.map(snap.geometry.y)
    return d


def load_supply(corrected=True):
    return read(SUPPLY, corrected)


class Network:
    def __init__(self):
        roads = read("Chennai_Walkable_Roads_NETWORK_32644.gpkg", columns=[])
        parts = shapely.get_parts(roads.geometry.values)
        c, line = shapely.get_coordinates(parts, return_index=True)
        self.verts, inv = np.unique(c, axis=0, return_inverse=True)
        inv = inv.ravel()
        same = line[1:] == line[:-1]
        u, v = inv[:-1][same], inv[1:][same]
        length = np.hypot(*(self.verts[u] - self.verts[v]).T)
        keep = length > 0
        self.u, self.v, self.len = u[keep], v[keep], length[keep]
        self.n = len(self.verts)
        self.tree = shapely.STRtree(shapely.linestrings(np.stack([self.verts[self.u], self.verts[self.v]], 1)))

    def tie(self, pts):
        """Nearest segment, offset along it, and perpendicular distance."""
        p = shapely.points(pts)
        order = np.full(len(pts), -1)
        qi, si = self.tree.query_nearest(p, all_matches=False)
        order[qi] = si
        seg = order
        a, b = self.verts[self.u[seg]], self.verts[self.v[seg]]
        t = np.clip(((pts - a) * (b - a)).sum(1) / self.len[seg] ** 2, 0, 1)
        gap = np.hypot(*(pts - (a + t[:, None] * (b - a))).T)
        return seg, t * self.len[seg], gap

    def matrix(self, src_pts, dst_pts, limit=CUTOFF_M):
        """Network distance src x dst (inf beyond limit) between points tied to segments."""
        ss, so, _ = self.tie(src_pts)
        ds, do, _ = self.tie(dst_pts)
        m = len(src_pts)
        virt = self.n + np.arange(m)
        i = np.concatenate([self.u, self.v, virt, virt])
        j = np.concatenate([self.v, self.u, self.u[ss], self.v[ss]])
        w = np.concatenate([self.len, self.len, so, self.len[ss] - so]) + 1e-9  # keep explicit zeros
        o = np.lexsort((w, j, i))
        i, j, w = i[o], j[o], w[o]
        first = np.r_[True, (i[1:] != i[:-1]) | (j[1:] != j[:-1])]  # shortest of parallel edges
        g = sparse.csr_matrix((w[first], (i[first], j[first])), shape=(self.n + m,) * 2)
        out = np.empty((m, len(dst_pts)))
        for k in range(0, m, 64):
            d = dijkstra(g, indices=virt[k:k + 64], limit=limit)
            out[k:k + 64] = np.minimum(d[:, self.u[ds]] + do, d[:, self.v[ds]] + self.len[ds] - do)
        same = ss[:, None] == ds[None]
        r, c = np.nonzero(same)
        out[r, c] = np.minimum(out[r, c], np.abs(so[r] - do[c]))
        return out


def two_sfca(dist, pop, cutoff=CUTOFF_M, supply=None):
    """Binary 2SFCA. dist: spaces x cells. Returns A_i, reachable count, R_j."""
    reach = dist <= cutoff
    s = np.ones(len(dist)) if supply is None else np.asarray(supply, float)
    demand = reach @ pop
    r = np.divide(s, demand, out=np.zeros_like(s), where=demand > 0)
    return r @ reach, (reach * (s > 0)[:, None]).sum(0), r
