"""Direction 1 - equity-weighted maximal covering location problem (MCLP) over the candidate sites.

Ground check: a site fails when over half of it is sea, water/wetland, port, restricted or protected land.
Every failing site is dropped, and so is every site that satellite images show is not open ground
("fail" in data/ground_check_visual_notes.csv). Doubtful sites ("flag") stay in and are marked.

    max  sum_i w_i a_i y_i     s.t.  y_i <= sum_{j in N_i} x_j ,  sum_j x_j = k ,  x_j in {0,1}, 0<=y_i<=1

i   connected cells with NO existing space within 1,200 m (submitted sfca_15 = 0)
a_i calibrated residents;  w_i = lambda for Very-High cells, 1 otherwise
N_i sites with cell leg + network path + site leg <= 1,200 m
Cells covered by the same set of sites are pooled, which leaves the optimum unchanged.
"""
import os

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely
from scipy import sparse
from scipy.optimize import Bounds, LinearConstraint, milp

import core

FAIL_SHARE = .5
K_MAX, EQUITY, SEED, N_RANDOM = 20, 2.0, 42, 10000
LAMBDAS = [1, 1.25, 1.5, 2, 3, 5, 10, 100]


def pool(cov, w):
    keep = cov.any(1)
    pat, inv = np.unique(cov[keep], axis=0, return_inverse=True)
    return pat, np.bincount(inv.ravel(), weights=w[keep], minlength=len(pat))


def solve(cov, w, k, groups=None, time_limit=60):
    """Exact MCLP. groups: optional site id per column, at most one column per site."""
    pat, gw = pool(cov, w)
    g, n = pat.shape
    cons = [LinearConstraint(sparse.hstack([-sparse.csr_matrix(pat.astype(float)), sparse.eye(g)]), -np.inf, 0),
            LinearConstraint(np.r_[np.ones(n), np.zeros(g)][None], k, k)]
    if groups is not None:
        cols = np.unique(groups, return_inverse=True)[1]
        cons.append(LinearConstraint(sparse.csr_matrix((np.ones(n), (cols, np.arange(n))), shape=(cols.max() + 1, n + g)), 0, 1))
    r = milp(np.r_[np.zeros(n), -gw], constraints=cons, integrality=np.r_[np.ones(n), np.zeros(g)], bounds=Bounds(0, 1),
             options={"mip_rel_gap": 0.0 if groups is None else 1e-4, "time_limit": time_limit})
    if r.x is None:
        raise RuntimeError(r.message)
    x = np.flatnonzero(r.x[:n] > .5)
    return x, r.status == 0, float(r.mip_gap)


def greedy(cov, w, k):
    left, order = np.ones(len(cov), bool), []
    for _ in range(k):
        gain = w[left] @ cov[left]
        gain[order] = -1
        order.append(int(gain.argmax()))
        left &= ~cov[:, order[-1]]
    return order


def served(cov, w, sites):
    return float(w[cov[:, sites].any(1)].sum())


def apply_ground_check(p, dist, cov, pop, w_eq, vh):
    g = pd.read_csv(os.path.join(core.TABLES, "d1_ground_check_osm.csv")).set_index("site_id").loc[p.site_id]
    v = pd.read_csv(os.path.join(core.DATA, "ground_check_visual_notes.csv")).set_index("osm_ref").reindex(p.osm_ref)
    plans = [solve(cov, w, k)[0] for w in (pop, w_eq) for k in range(1, K_MAX + 1)]
    used = np.zeros(len(p), bool)
    used[np.concatenate(plans + [greedy(cov, w, K_MAX) for w in (pop, w_eq)])] = True
    p["unusable_share"], p["visual"], p["seen_on_satellite"] = g.unusable_share.to_numpy(), v.visual.to_numpy(), v.seen_on_satellite.to_numpy()
    fails = p.unusable_share.to_numpy() > FAIL_SHARE
    if p.visual[~fails].isna().any():
        raise SystemExit("no satellite note for " + ", ".join(p.site_id[~fails & p.visual.isna()]))
    seen = (p.visual == "fail").to_numpy() & ~fails
    p["decision"] = np.select([fails, seen, (p.visual == "flag").to_numpy()], ["Dropped", "Dropped, satellite check", "Kept, doubtful"], "Kept")
    p.assign(in_a_plan_before_dropping=used)[["site_id", "osm_ref", "land_type", "decision", "in_a_plan_before_dropping", "area_ha", "unusable_share", "visual", "seen_on_satellite"]].to_csv(os.path.join(core.TABLES, "d1_ground_check_decisions.csv"), index=False)
    keep = ~(fails | seen)
    osm = np.flatnonzero(~fails)
    rng = np.random.default_rng(SEED)
    r10 = np.mean([served(cov, pop, rng.permutation(len(p))[:10]) for _ in range(2000)])
    np.savez_compressed(os.path.join(core.OUT, "_cache", "siting_matrix.npz"), dist=dist[:, keep].astype("float32"), dist_all=dist.astype("float32"), pop=pop, vh=vh, site_id=p.site_id[keep].to_numpy(str), site_id_all=p.site_id.to_numpy(str))
    info = {"all_candidates": len(p), "failing": p.site_id[fails].tolist(), "dropped": p.site_id[~keep].tolist(), "dropped_from_plan": p.site_id[fails & used].tolist(),
            "satellite_dropped": p.site_id[seen].tolist(), "optimum_before_satellite_check": {str(k): served(cov, pop, osm[solve(cov[:, osm], pop, k)[0]]) for k in (5, 10, 20)},
            "doubtful_in_plan_k10": [], "all_candidates_residents": served(cov, pop, np.arange(len(p))), "random_mean_k10_all_candidates": r10,
            "area_rule_k10_all_candidates": served(cov, pop, np.argsort(-p.area_ha.to_numpy(), kind="stable")[:10]),
            "optimum_all_candidates": {str(k): served(cov, pop, plans[k - 1]) for k in range(1, K_MAX + 1)}, "optimum_equity_all_candidates": {str(k): served(cov, w_eq, plans[K_MAX + k - 1]) for k in range(1, K_MAX + 1)}}
    return p[keep].reset_index(drop=True), dist[:, keep], cov[:, keep], info


def main():
    d = core.load_demand()
    p = gpd.read_file(os.path.join(core.LAYERS, "candidate_sites.gpkg"))
    net = core.Network()
    sel = (d.connected & (d.sfca_15 == 0)).to_numpy()
    c = d[sel]
    dst, entry, pop = c[["sx", "sy"]].to_numpy(), c.entry_m.to_numpy(), c.pop_cal.to_numpy()
    vh = (c.priority_class == core.VH).to_numpy()
    site_xy = p[["x", "y"]].to_numpy()
    p["road_leg_m"] = net.tie(site_xy)[2]
    dist = (net.matrix(site_xy, dst, limit=1600) + entry + p.road_leg_m.to_numpy()[:, None]).T
    cov = dist <= core.CUTOFF_M
    w_eq = pop * np.where(vh, EQUITY, 1.0)
    p, dist, cov, gc = apply_ground_check(p, dist, cov, pop, w_eq, vh)
    site_xy = p[["x", "y"]].to_numpy()
    ids = p.site_id.to_numpy()
    ks = np.arange(1, K_MAX + 1)

    # exact optimum and greedy build order, for both objectives
    res = {}
    for name, w in (("population", pop), ("equity", w_eq)):
        opt = [solve(cov, w, k) for k in ks]
        g = greedy(cov, w, K_MAX)
        res[name] = {"opt": [o[0] for o in opt], "proved": all(o[1] for o in opt), "gap": max(o[2] for o in opt), "greedy": g}
    n_useful = int(cov.any(0).sum())

    # the current rule yields an UNORDERED shortlist, so score every reasonable way of drawing k from it
    rng = np.random.default_rng(SEED)
    pat, gw = pool(cov, pop)
    perm = np.array([rng.permutation(len(p))[:K_MAX] for _ in range(N_RANDOM)])
    hit = np.zeros((N_RANDOM, len(pat)), bool)
    rand = np.empty((K_MAX, N_RANDOM))
    for i in range(K_MAX):
        hit |= pat[:, perm[:, i]].T
        rand[i] = hit @ gw
    # best unserved Very-High cells first = the shortlist's own logic turned into a ranking
    rules = {"area": np.argsort(-p.area_ha.to_numpy(), kind="stable"),
             "vh_cells": np.lexsort((-p.area_ha, -p.vh_cells_inside)),
             "solo": np.argsort(-(pop @ cov), kind="stable")}
    curve = pd.DataFrame({"k": ks})
    for name in res:
        curve[f"opt_{name}"] = [served(cov, pop, s) for s in res[name]["opt"]]
        curve[f"opt_{name}_vh"] = [served(cov, pop * vh, s) for s in res[name]["opt"]]
        curve[f"greedy_{name}"] = [served(cov, pop, res[name]["greedy"][:k]) for k in ks]
        w = pop if name == "population" else w_eq
        curve[f"greedy_{name}_shortfall_pct"] = [100 * (1 - served(cov, w, res[name]["greedy"][:k]) / served(cov, w, s)) for k, s in zip(ks, res[name]["opt"])]
    curve["random_mean"], curve["random_p05"], curve["random_p95"] = rand.mean(1), np.quantile(rand, .05, 1), np.quantile(rand, .95, 1)
    for r, o in rules.items():
        curve[f"rule_{r}"] = [served(cov, pop, o[:k]) for k in ks]
    curve["sites_opt_population"] = [";".join(ids[s]) for s in res["population"]["opt"]]
    curve["sites_opt_equity"] = [";".join(ids[s]) for s in res["equity"]["opt"]]
    curve.to_csv(os.path.join(core.TABLES, "d1_coverage_by_k.csv"), index=False)

    # ranked build order
    wards = core.read("Chennai_Wards_GCC_32644.gpkg")[["ward_no", "geometry"]]
    near = gpd.sjoin_nearest(gpd.GeoDataFrame(p[["site_id"]], geometry=gpd.points_from_xy(p.x, p.y), crs=32644), wards).drop_duplicates("site_id").set_index("site_id").ward_no
    for name in res:
        o = res[name]["greedy"]
        t = p.loc[o, ["site_id", "osm_ref", "name", "land_type", "area_ha", "x", "y", "road_leg_m", "vh_cells_inside", "unusable_share", "decision", "seen_on_satellite"]].reset_index(drop=True)
        t.insert(0, "rank", ks)
        t.insert(2, "ward_no", t.site_id.map(near).astype(int))
        cum = np.array([served(cov, pop, o[:k]) for k in ks])
        t["residents_alone"] = (pop @ cov)[o]
        t["residents_added"], t["residents_cumulative"] = np.diff(cum, prepend=0), cum
        t["vh_residents_added"] = np.diff([served(cov, pop * vh, o[:k]) for k in ks], prepend=0)
        t.to_csv(os.path.join(core.TABLES, f"d1_ranked_portfolio_{name}.csv"), index=False)
        p[f"rank_{name}"] = pd.Series({j: i + 1 for i, j in enumerate(o)})
    p["residents_alone"] = pop @ cov
    p["ward_no"] = p.site_id.map(near).astype(int)
    p.to_file(os.path.join(core.LAYERS, "d1_candidate_sites_ranked.gpkg"), driver="GPKG")

    # equity-efficiency frontier
    fr = []
    for k in (5, 10, 20):
        for lam in LAMBDAS:
            s, ok, _ = solve(cov, pop * np.where(vh, lam, 1.0), k)
            fr.append({"k": k, "lambda": lam, "residents": served(cov, pop, s), "vh_residents": served(cov, pop * vh, s), "proved_optimal": ok, "sites": ";".join(ids[s])})
    fr = pd.DataFrame(fr)
    fr.to_csv(os.path.join(core.TABLES, "d1_equity_frontier.csv"), index=False)

    # sensitivity: catchment, doubtful sites excluded, free choice of entrance point inside each site
    sens = []
    for cut in (800, 1000, 1200, 1400):
        cv = dist <= cut
        for k in (5, 10, 20):
            s = solve(cv, pop, k)[0]
            sens.append({"test": f"catchment {cut} m", "k": k, "residents": served(cv, pop, s), "shared_with_base": len(set(s) & set(res["population"]["opt"][k - 1]))})
    alt = {}
    for test, ok in (("also dropping every doubtful site", (p.visual == "ok").to_numpy()),):
        c_ = np.flatnonzero(ok)
        alt[test] = {"candidates": len(c_), "build_order": ids[c_[greedy(cov[:, c_], pop, min(K_MAX, len(c_)))]].tolist()}
        for k in (5, 10, 20):
            s = c_[solve(cov[:, c_], pop, min(k, len(c_)))[0]]  # all of them when fewer than k are left
            sens.append({"test": test, "k": k, "sites_used": len(s), "residents": served(cov, pop, s), "shared_with_base": len(set(s) & set(res["population"]["opt"][k - 1]))})
    gc["alternatives"] = alt
    gc["doubtful_in_plan_k10"] = [i for i in ids[res["population"]["opt"][9]] if p.set_index("site_id").visual[i] == "flag"]
    pts, own = [], []
    for j, g in enumerate(p.geometry):
        x0, y0, x1, y1 = g.bounds
        gx, gy = np.meshgrid(np.arange(x0 + 25, x1, 50), np.arange(y0 + 25, y1, 50))
        m = shapely.contains_xy(g, gx, gy)
        q = np.vstack([np.c_[gx[m], gy[m]], site_xy[j]])
        pts.append(q)
        own.append(np.full(len(q), j))
    pts, own = np.vstack(pts), np.concatenate(own)
    leg = net.tie(pts)[2]
    bad = gpd.read_file(os.path.join(core.DATA, "Unusable_land_32644.gpkg")).geometry.iloc[0]
    shapely.prepare(bad)
    ok = (leg <= 200) & ~shapely.contains_xy(bad, pts[:, 0], pts[:, 1])
    pts, own, leg = pts[ok], own[ok], leg[ok]
    flex = ((net.matrix(pts, dst) + entry + leg[:, None]) <= core.CUTOFF_M).T
    for k in (5, 10, 20):
        s, _, gap = solve(flex, pop, k, groups=own, time_limit=20)
        sens.append({"test": "best usable point within each site (50 m grid)", "k": k, "residents": served(flex, pop, s), "shared_with_base": len(set(own[s]) & set(res["population"]["opt"][k - 1])), "mip_gap": gap})
    sens = pd.DataFrame(sens)
    sens.to_csv(os.path.join(core.TABLES, "d1_sensitivity.csv"), index=False)

    at = curve.set_index("k")
    summ = {"unserved_connected_cells": int(sel.sum()), "unserved_connected_residents": pop.sum(), "vh_unserved_residents": pop[vh].sum(),
            "candidates": len(p), "ground_check": gc, "candidates_serving_anyone": n_useful, "all_sites_residents": served(cov, pop, np.arange(len(p))),
            "proved_optimal": {n: res[n]["proved"] for n in res}, "max_mip_gap": max(res[n]["gap"] for n in res),
            "max_greedy_shortfall_pct": {n: float(curve[f"greedy_{n}_shortfall_pct"].max()) for n in res},
            "by_k": {int(k): {**{m: at.loc[k, m] for m in at.columns if not m.startswith("sites")},
                              "gain_vs_random_pct": 100 * (at.loc[k, "opt_population"] / at.loc[k, "random_mean"] - 1),
                              "gain_vs_area_pct": 100 * (at.loc[k, "opt_population"] / at.loc[k, "rule_area"] - 1),
                              "gain_vs_vh_cells_pct": 100 * (at.loc[k, "opt_population"] / at.loc[k, "rule_vh_cells"] - 1),
                              "gain_vs_solo_pct": 100 * (at.loc[k, "opt_population"] / at.loc[k, "rule_solo"] - 1),
                              "share_of_all_sites_pct": 100 * at.loc[k, "opt_population"] / served(cov, pop, np.arange(len(p)))} for k in (5, 10, 20)}}
    core.save_json("d1_summary.json", summ)
    print(pd.Series(summ["by_k"][10]).round(1).to_string(), "\n", fr.drop(columns="sites").round(0).to_string(), "\n", sens.round(4).to_string())
    print({k: v for k, v in summ.items() if k != "by_k"})


if __name__ == "__main__":
    main()
