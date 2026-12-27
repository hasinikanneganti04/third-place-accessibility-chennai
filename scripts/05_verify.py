"""Independent verification. Recomputes the headline numbers by a different route from the analysis
scripts and writes outputs/verification.csv. Usage: python 05_verify.py [baseline] [siting] [robust] [temporal] [merge]
"""
import importlib
import itertools
import json
import os
import sys

import geopandas as gpd
import networkx as nx
import numpy as np
import pandas as pd
import pyproj
import shapely
from scipy import stats

import core

ROWS = []


def check(part, what, got, want, tol=0.0):
    ok = bool(abs(got - want) <= tol)
    ROWS.append({"part": part, "check": what, "result": got, "expected": want, "tolerance": tol, "pass": ok})
    print(("PASS " if ok else "FAIL ") + f"[{part}] {what}: {got} vs {want} (tol {tol})", flush=True)


def js(name):
    with open(os.path.join(core.OUT, name), encoding="utf-8") as f:
        return json.load(f)


def tab(name):
    return pd.read_csv(os.path.join(core.TABLES, name))


def baseline():
    P = "baseline"  # everything here is about the submitted layers, except the last block
    d, s = core.load_demand(corrected=False), core.load_supply(corrected=False)
    x = d[core.CRITERIA].to_numpy()
    check(P, "demand cells", len(d), 48269)
    check(P, "total residents", d.pop_cal.sum(), 7.1e6, 1)
    check(P, "zero-access cells", int((d.sfca_15 == 0).sum()), 27055)
    check(P, "zero-access residents (published 3.29 M)", d.pop_cal[d.sfca_15 == 0].sum() / 1e6, 3.29, .005)
    check(P, "median nearest distance m (published 1,325)", d.nearest_m.median(), 1325, .5)
    check(P, "recovered AHP matrix reproduces every cell score, max error", np.abs(x @ core.W0 - d.priority_score).max(), 0, 2e-6)
    check(P, "consistency ratio (log: 0.01264)", core.CR0, .01264, 5e-6)
    check(P, "criterion 1 formula, max error", np.abs(1 - d.sfca_15 / d.sfca_15.max() - d.c1_access_def).max(), 0, 1e-12)
    check(P, "criterion 2 formula, max error", np.abs((d.nearest_min / 30).clip(0, 1).fillna(1) - d.c2_dist_burden).max(), 0, 1e-12)
    check(P, "criterion 3 formula, max error", np.abs(np.log1p(d.pop_cal) / np.log1p(d.pop_cal.max()) - d.c3_pop_pressure).max(), 0, 1e-12)
    check(P, "criterion 4 formula, max error", np.abs(1 - d.diversity_15 / d.diversity_15.max() - d.c4_div_def).max(), 0, 1e-12)
    o = core.read("Chennai_Public_Spaces_SUPPLY_ID_32644.gpkg").set_index("supply_uid").loc[s.supply_uid]
    c = d[d.connected]
    pop = c.pop_cal.to_numpy()
    dist = core.Network().matrix(core.xy(s), c[["sx", "sy"]].to_numpy(), 2500) + c.entry_m.to_numpy() + np.hypot(*(core.xy(o) - core.xy(s)).T)[:, None]
    near, ref = dist.min(0), c.nearest_m.to_numpy()
    m = np.isfinite(near) & (ref < 2400)
    check(P, "routing vs submitted nearest_m, median abs error m", np.median(np.abs(near - ref)[m]), 0, .5)
    check(P, "routing vs submitted nearest_m, 99th pct error m", np.quantile(np.abs(near - ref)[m], .99), 0, 1.5)
    a, r, _ = core.two_sfca(dist, pop)
    check(P, "cells with identical reachable-space count, %", 100 * (r == c.reachable_15).mean(), 100, .2)
    check(P, "2SFCA correlation with submitted surface", np.corrcoef(a, c.sfca_15)[0, 1], 1, 1e-4)
    check(P, "cells where zero-access status differs", int(((a == 0) != (c.sfca_15 == 0)).sum()), 0, 10)
    check(P, "2SFCA conservation: sum(A x pop) = spaces", (a * pop).sum(), 385, 1e-6)
    j = gpd.sjoin(d[["demand_uid", "pop_cal", "priority_score", "geometry"]], core.read("Chennai_Wards_GCC_32644.gpkg")[["ward_no", "geometry"]], predicate="within").drop_duplicates("demand_uid")
    w = (j.pop_cal * j.priority_score).groupby(j.ward_no).sum() / j.pop_cal.groupby(j.ward_no).sum()
    ref = core.read("Chennai_Ward_Underservice_Summary_32644.gpkg").set_index("ward_no").ward_priority_weighted
    check(P, "ward roll-up vs submitted, max error", (w - ref).abs().max(), 0, 1e-9)
    raw = c.assign(k=0)
    typo = s.category.replace({"sports_pla": "Sports Playground"})
    reach = dist <= 1200
    div7 = sum(reach[(s.category == k).to_numpy()].any(0).astype(int) for k in s.category.unique())
    div6 = sum(reach[(typo == k).to_numpy()].any(0).astype(int) for k in typo.unique())
    check(P, "diversity_15 matches the 7-label version (typo kept), %", 100 * (div7 == raw.diversity_15).mean(), 100, .1)
    fixed = c[core.CRITERIA].to_numpy().copy()
    fixed[:, 3] = 1 - div6 / div6.max()
    # typo fix: recount the six categories from scratch and rebuild the corrected layer independently
    f, sf = core.load_demand(), core.load_supply()
    fc = f[f.connected]
    check(P, "typo fix: categories in the corrected supply layer", sf.category.nunique(), 6)
    check(P, "typo fix: playgrounds after merging (76 + 24)", int((sf.category == core.TYPO_FIX).sum()), 100)
    check(P, "typo fix: corrected diversity vs six-category recount, %", 100 * (div6 == fc.diversity_15.to_numpy()).mean(), 100, .1)
    check(P, "typo fix: cells changed vs recount", int((f.diversity_15 != d.diversity_15).sum()), int((div6 != div7).sum()))
    same = [c for c in d.columns if c not in ("diversity_15", "c4_div_def", "priority_score", "priority_class")]
    check(P, "typo fix: other demand columns altered", sum(not d[c].equals(f[c]) for c in same), 0)
    delta = f.priority_score - d.priority_score
    hit = (f.diversity_15 != d.diversity_15)
    check(P, "typo fix: score change in corrected cells = w4 / 5, max error", np.abs(delta[hit] - core.W0[3] / 5).max(), 0, 2e-6)
    check(P, "typo fix: score change in all other cells, max", np.abs(delta[~hit]).max(), 0, 2e-6)
    n = f.priority_class.value_counts()
    check(P, "typo fix: quintile sizes still even, max minus min", int(n.max() - n.min()), 1)
    w2 = (j.pop_cal * f.set_index("demand_uid").priority_score.loc[j.demand_uid].to_numpy()).groupby(j.ward_no).sum() / j.pop_cal.groupby(j.ward_no).sum()
    check(P, "typo fix: corrected ward layer vs recomputation, max error", (w2 - core.read(core.WARD_SUMMARY, corrected=True).set_index("ward_no").ward_priority_weighted).abs().max(), 0, 1e-9)

def branch_and_bound(cov, w, k):
    """Exact MCLP without a MILP solver. Coverage is submodular, so the current coverage plus the
    (k - |S|) largest remaining marginal gains is a valid upper bound for every completion of S."""
    pat, inv = np.unique(cov[cov.any(1)], axis=0, return_inverse=True)
    gw = np.bincount(inv.ravel(), weights=w[cov.any(1)])
    best = [0.0]

    def go(left, val, need, cand):
        if need == 0:
            best[0] = max(best[0], val)
            return
        gain = gw[left] @ pat[left][:, cand]
        order = np.argsort(-gain)
        cand, gain = cand[order], gain[order]
        for i in range(len(cand) - need + 1):  # branch: cand[i] is the first site taken, earlier ones are excluded
            if val + gain[i:i + need].sum() <= best[0] + 1e-6:
                return
            go(left & ~pat[:, cand[i]], val + gain[i], need - 1, cand[i + 1:])

    go(np.ones(len(pat), bool), 0.0, k, np.arange(cov.shape[1]))
    return best[0]

def siting():
    P = "siting"
    z = np.load(os.path.join(core.OUT, "_cache", "siting_matrix.npz"))
    dist, pop, vh = z["dist"], z["pop"], z["vh"]
    cov = dist <= core.CUTOFF_M
    t = tab("d1_coverage_by_k.csv").set_index("k")
    full = gpd.read_file(os.path.join(core.LAYERS, "candidate_sites.gpkg"))
    p = full.set_index("site_id").loc[z["site_id"]].reset_index()
    gc = js("d1_summary.json")["ground_check"]
    idx = {s: i for i, s in enumerate(p.site_id)}
    # candidates: recounted from the raw OSM layer with set logic, and measured on the ellipsoid instead of the UTM plane
    raw = core.read("OSM_open_land_32644.gpkg")
    city = core.read("chennai_bound_32644.gpkg").to_crs(4326).union_all()
    geod = pyproj.Geod(ellps="WGS84")
    want = {}
    raw = raw.to_crs(4326).astype({c: object for c in raw.columns if c != "geometry"})
    raw = raw.where(raw.notna(), None).set_geometry("geometry")
    for r in raw.itertuples():
        if {r.landuse, r.natural} & {"grass", "meadow", "greenfield", "brownfield", "scrub", "grassland", "heath"} and r.landuse in (None, "grass", "meadow", "greenfield", "brownfield") \
                and all(v is None for v in (r.building, r.leisure, r.amenity, r.military, r.aeroway, r.tourism, r.historic, r.sport, r.shop, r.office)):
            want[r.osm_ref] = abs(geod.geometry_area_perimeter(r.geometry.intersection(city))[0]) / 1e4
    big = {k: v for k, v in want.items() if v >= .5}
    check(P, "candidate sites recounted from the raw OSM layer", len(full), len(big))
    check(P, "candidate sites: any in one list only", len(set(full.osm_ref) ^ set(big)), 0)
    check(P, "candidate area ha vs ellipsoid area", full.area_ha.sum(), sum(big.values()), .5)
    air = gpd.read_file(os.path.join(core.DATA, "OSM_polygons_on_candidates_32644.gpkg"))
    air = air[air.aeroway == "aerodrome"].union_all()
    check(P, "kept sites: hectares inside the airport", p.intersection(air).area.sum() / 1e4, 0, .01)

    # ground check: area shares recounted on a 5 m point grid, and dropping the sites leaves every plan as good
    bad = gpd.read_file(os.path.join(core.DATA, "Unusable_land_32644.gpkg")).geometry.iloc[0]
    shapely.prepare(bad)
    share = []
    for g_ in full.geometry:
        x0, y0, x1, y1 = g_.bounds
        gx, gy = np.meshgrid(np.arange(x0 + 2.5, x1, 5), np.arange(y0 + 2.5, y1, 5))
        m_ = shapely.contains_xy(g_, gx, gy)
        share.append(shapely.contains_xy(bad, gx[m_], gy[m_]).mean())
    dec = tab("d1_ground_check_decisions.csv")
    check(P, "ground check: unusable share vs 5 m grid count, max error", np.abs(np.array(share) - dec.unusable_share).max(), 0, .02)
    check(P, "ground check: failing sites recounted on the grid", int((np.array(share) > .5).sum()), len(gc["failing"]))
    check(P, "ground check: dropped sites that any optimal plan uses", len(set(gc["dropped"]) & set(";".join([*t.sites_opt_population, *t.sites_opt_equity]).split(";"))), 0)
    all_, wq = z["dist_all"] <= core.CUTOFF_M, pop * np.where(vh, 2, 1)
    ia = {s_: i for i, s_ in enumerate(z["site_id_all"])}
    check(P, "ground check: dropped sites that are still candidates", len(set(gc["dropped"]) & set(z["site_id"])), 0)
    vn = pd.read_csv(os.path.join(core.DATA, "ground_check_visual_notes.csv")).set_index("osm_ref").visual
    seen = full.osm_ref.map(vn)
    check(P, "satellite check: failed sites that are still candidates", len(set(full[seen == "fail"].site_id) & set(z["site_id"])), 0)
    check(P, "satellite check: kept sites without a note", int(p.osm_ref.map(vn).isna().sum()), 0)
    check(P, "candidates left = all sites minus every dropped site", len(z["site_id"]), len(full) - len(set(gc["failing"]) | set(full[seen == "fail"].site_id)))
    osm = all_[:, [i for s_, i in ia.items() if s_ not in gc["failing"]]]
    check(P, "ground check: optimum before any site is dropped, own branch-and-bound, max difference k=1-9", max(abs(gc["optimum_all_candidates"][str(k)] - branch_and_bound(all_, pop, k)) for k in range(1, 10)), 0, .01)
    check(P, "satellite check: optimum before it, own branch-and-bound, k=10", gc["optimum_before_satellite_check"]["10"], branch_and_bound(osm, pop, 10), .5)
    check(P, "ground check: no optimum rises when sites are dropped, population, max rise k=1-20", max(max(t.opt_population[k] - gc["optimum_all_candidates"][str(k)], 0) for k in range(1, 21)), 0, .01)
    check(P, "ground check: no optimum rises when sites are dropped, equity, max rise k=1-20", max(max(wq[all_[:, [ia[i] for i in t.sites_opt_equity[k].split(";")]].any(1)].sum() - gc["optimum_equity_all_candidates"][str(k)], 0) for k in range(1, 21)), 0, .01)
    # all k-subsets, no solver
    for k in (1, 2, 3):
        best = 0
        for a in itertools.combinations(range(len(p)), k - 1):
            left = ~cov[:, list(a)].any(1)
            best = max(best, pop[~left].sum() + (pop[left] @ cov[left]).max())
        check(P, f"optimum by exhaustive search, k={k}", t.opt_population[k], best, .01)
    # no MILP solver at all
    weq = pop * np.where(vh, 2, 1)
    for k in (5, 10, 15, 20):
        check(P, f"optimum by own branch-and-bound, population, k={k}", t.opt_population[k], branch_and_bound(cov, pop, k), .5)
        s = [idx[i] for i in t.sites_opt_equity[k].split(";")]
        check(P, f"optimum by own branch-and-bound, equity x2, k={k}", weq[cov[:, s].any(1)].sum(), branch_and_bound(cov, weq, k), .5)

    # different routing code: networkx on a graph rebuilt with the sites and cells physically inserted
    d = core.load_demand()
    c = d[d.connected & (d.sfca_15 == 0)].reset_index(drop=True)
    net = core.Network()
    xy, dst = p[["x", "y"]].to_numpy(), c[["sx", "sy"]].to_numpy()
    worst, mism = 0, 0
    ds, do, _ = net.tie(dst)
    ss, so, leg = net.tie(xy)
    for i in [idx[s] for s in t.sites_opt_population[10].split(";")][:6]:
        box = np.abs(dst - xy[i]).max(1) < 1700
        cut = {}
        for q, (e, o) in enumerate(zip(ds[box], do[box])):
            cut.setdefault(e, []).append((o, ("c", q)))
        cut.setdefault(ss[i], []).append((so[i], "site"))
        g = nx.Graph()
        near = np.flatnonzero(np.abs(net.verts[net.u] - xy[i]).max(1) < 2500)
        for e in near:
            chain = [(0.0, int(net.u[e])), *sorted(cut.get(e, []), key=lambda v: v[0]), (net.len[e], int(net.v[e]))]
            for (o1, a), (o2, b) in zip(chain, chain[1:]):
                w = o2 - o1
                if not g.has_edge(a, b) or g[a][b]["weight"] > w:
                    g.add_edge(a, b, weight=w)
        dd = nx.single_source_dijkstra_path_length(g, "site", cutoff=1300)
        alt = np.array([dd.get(("c", q), np.inf) for q in range(box.sum())]) + c.entry_m.to_numpy()[box] + leg[i]
        ref = dist[box, i]
        m = alt <= 1250
        worst = max(worst, np.abs(alt - ref)[m].max())
        mism += int(((alt <= 1200) != (ref <= 1200)).sum())
    check(P, "networkx routing vs matrix, 6 sites, max error m", worst, 0, .01)
    check(P, "networkx routing vs matrix, coverage decisions differing", mism, 0)

    # end to end: add the optimal 10 as real supply, rerun 2SFCA, count residents leaving zero access
    sup = core.load_supply()
    o = core.read("Chennai_Public_Spaces_SUPPLY_ID_32644.gpkg").set_index("supply_uid").loc[sup.supply_uid]
    con = d[d.connected]
    s = [idx[i] for i in t.sites_opt_population[10].split(";")]
    src = np.vstack([core.xy(sup), xy[s]])
    l2 = np.r_[np.hypot(*(core.xy(o) - core.xy(sup)).T), leg[s]]
    D = net.matrix(src, con[["sx", "sy"]].to_numpy()) + con.entry_m.to_numpy() + l2[:, None]
    a, _, _ = core.two_sfca(D, con.pop_cal.to_numpy())
    gained = (a > 0) & (con.sfca_15 == 0).to_numpy() & ~(D[:385] <= 1200).any(0)
    check(P, "2SFCA rerun with optimal 10 sites: residents leaving zero access", con.pop_cal[gained].sum(), t.opt_population[10], 600)
    f = tab("d1_ranked_portfolio_population.csv")
    check(P, "ranked list: marginal gains sum to cumulative", f.residents_added.sum(), f.residents_cumulative.iloc[-1], .01)
    check(P, "all sites kept: residents served, cell by cell", js("d1_summary.json")["all_sites_residents"], sum(a for a, r in zip(pop, dist) if min(r) <= 1200), .5)


def robust():
    P = "robustness"
    R = importlib.import_module("03_robustness_shap")
    d, sj, t = core.load_demand(), js("d2_summary.json"), tab("d2_ward_robustness_drivers.csv").set_index("ward_no").sort_index()
    x = d[core.CRITERIA].to_numpy()
    # consistency ratio by power iteration instead of an eigen-solver
    rng = np.random.default_rng(7)
    w, _ = R.draw_weights(.5, 3000, rng)
    a = np.tile(core.AHP_MATRIX, (500, 1, 1))
    a[:, R.IU[0], R.IU[1]] *= np.exp(rng.normal(0, .5, (500, 6)))
    a[:, R.IU[1], R.IU[0]] = 1 / a[:, R.IU[0], R.IU[1]]
    v = np.full((500, 4), .25)
    for _ in range(200):
        v = np.einsum("nij,nj->ni", a, v)
        lam = v.sum(1)
        v /= lam[:, None]
    w2, cr2 = core.ahp(a)
    check(P, "eigenvector weights vs power iteration, max error", np.abs(w2 - v).max(), 0, 1e-9)
    check(P, "consistency ratio vs power iteration, max error", np.abs(cr2 - (lam - 4) / 3 / .9).max(), 0, 1e-9)
    # different seed, plain pandas ranking, same conclusions
    ref = core.read(core.WARD_SUMMARY, corrected=True).set_index("ward_no").sort_index()
    j = gpd.sjoin(d[["demand_uid", "geometry"]], core.read("Chennai_Wards_GCC_32644.gpkg")[["ward_no", "geometry"]], predicate="within").drop_duplicates("demand_uid")
    g = d.loc[j.index, core.CRITERIA].mul(d.pop_cal[j.index], axis=0).groupby(j.ward_no).sum().div(d.pop_cal[j.index].groupby(j.ward_no).sum(), axis=0)
    r = pd.DataFrame(g.to_numpy() @ w.T, index=g.index).rank(ascending=False)
    check(P, "P(top 39) with a different seed, max change across wards", ((r <= 39).mean(axis=1) - t.p_very_high).abs().max(), 0, .04)
    check(P, "ward baseline rank vs corrected ward layer, mismatches", int((ref.ward_priority_weighted.rank(ascending=False) != t["rank"]).sum()), 0)
    rho = [stats.spearmanr(r[i], t["rank"]).statistic for i in range(300)]
    check(P, "median Spearman rho with a different seed", np.median(rho), sj["spearman"]["median"], .003)
    cells = gpd.read_file(os.path.join(core.LAYERS, "d2_cell_robustness_drivers.gpkg"))
    q = np.mean([(s := x @ k) >= np.sort(s)[-9654] for k in w[:400]], axis=0)
    check(P, "cell P(Very High), different seed, 400 draws, mean abs change", np.abs(q - cells.p_very_high).mean(), 0, .01)
    phi = cells[[f"phi_{c}" for c in core.CRITERIA]].to_numpy()
    check(P, "Shapley values sum to score minus mean, max error", np.abs(phi.sum(1) - (x @ core.W0 - (x @ core.W0).mean())).max(), 0, 1e-9)
    # brute-force Shapley for the linear index
    bg, y0 = x.mean(0), x[:200]
    out = np.zeros_like(y0)
    for o in itertools.permutations(range(4)):
        z = np.tile(bg, (200, 1))
        for k in o:
            b = z @ core.W0
            z[:, k] = y0[:, k]
            out[:, k] += (z @ core.W0 - b) / 24
    check(P, "Shapley closed form vs all 24 orderings, max error", np.abs(out - phi[:200]).max(), 0, 1e-9)
    # the coalition-enumeration SHAP code, given the index itself instead of XGBoost, must return the closed form
    class Index:
        def predict(self, q):
            return q @ core.W0
    b2, x2 = x[rng.choice(len(x), 50, replace=False)], x[rng.choice(len(x), 100, replace=False)]
    check(P, "SHAP code on the index itself vs closed form, max error", np.abs(R.interventional_shap(Index(), x2, b2) - core.W0 * (x2 - b2.mean(0))).max(), 0, 1e-9)
    ex = np.abs(core.W0 * (x - x.mean(0))).mean(0)
    A = sj["ahp_vs_shap"]
    check(P, "influence shares recomputed from the corrected layer, max error", np.abs(ex / ex.sum() - [A[core.CRIT_LABEL[c]]["exact_shapley_share"] for c in core.CRITERIA]).max(), 0, 1e-9)
    # same question, different measure: each criterion's share of the variance of the score
    y_ = x @ core.W0
    vs = np.array([core.W0[i] * np.cov(x[:, i], y_)[0, 1] for i in range(4)]) / y_.var(ddof=1)
    check(P, "variance shares sum to 1", vs.sum(), 1, 1e-9)
    check(P, "variance shares agree: walking burden has the most influence (criterion index)", int(vs.argmax()), 1)
    # which criterion comes last depends on the measure, so all four shares are reported as findings
    for i, c in enumerate(core.CRITERIA):
        ROWS.append({"part": P, "check": f"INFO share of score variance: {core.CRIT_LABEL[c]}", "result": vs[i], "expected": np.nan, "tolerance": np.nan, "pass": True})
    # a finding, not a test: the surrogate over-credits access deficit, which is why exact values are reported
    ROWS.append({"part": P, "check": "INFO correlation of XGBoost SHAP with exact Shapley values", "result": sj["xgb_vs_exact_shapley_corr"], "expected": np.nan, "tolerance": np.nan, "pass": True})


def temporal():
    P = "temporal"
    T = importlib.import_module("04_temporal_2sfca")
    for oh, day, win, want in (("Mo-Su 08:00-11:30,16:00-19:00; Sa[2] off; Fr off; PH off", 1, (8, 11), 1), ("Mo-Su 08:00-11:30,16:00-19:00; Sa[2] off; Fr off; PH off", 4, (8, 11), 0),
                               ("Mo-Sa 08:00-11:30,14:00-19:00; Sa[2] off; Su off; PH off", 6, (16, 19), 0), ("Mo-Th, Su 08:00-20:00", 4, (12, 15), 0), ("Mo-Th, Su 08:00-20:00", 6, (12, 15), 1),
                               ("05:00-20:30", 3, (19, 21), .75), ("Mo-Fr 09:00-12:00,16:00-18:30", 0, (16, 19), 2.5 / 3), ("Mo-Su 10:00-17:20; PH off", 1, (16, 19), (1 + 20 / 60) / 3)):
        check(P, f"hours parser: '{oh}' {T.DAYS[day]} {win}", T.open_share(T.parse(oh), day, win), want, 1e-9)
    s = core.load_supply()
    check(P, "every recorded opening_hours string parses", sum(len(T.parse(o)) == 7 for o in s.opening_hours.dropna()), 66)
    t = tab("d3_access_by_window.csv").pivot(index=["day", "window"], columns="case", values="residents_with_access")
    c = t.central.fillna(t.lower)
    check(P, "lower <= central <= upper in every window, violations", int(((t.lower > c + 1e-6) | (c > t.upper + 1e-6)).sum()), 0)
    d = core.load_demand()
    check(P, "always-open case vs submitted residents with access", js("d3_summary.json")["residents_any_time"], d.pop_cal[d.sfca_15 > 0].sum(), 1500)


if __name__ == "__main__":
    parts = [a for a in sys.argv[1:] or ["baseline", "siting", "robust", "temporal"] if a != "merge"]
    for name in parts:
        globals()[name]()
        ROWS_ = pd.DataFrame(ROWS)
        ROWS_[ROWS_.part == ROWS_.part.iloc[-1]].to_csv(os.path.join(core.OUT, "_cache", f"verify_{name}.csv"), index=False)
    got = [os.path.join(core.OUT, "_cache", f"verify_{n}.csv") for n in ("baseline", "siting", "robust", "temporal")]
    al = pd.concat([pd.read_csv(f) for f in got if os.path.exists(f)])
    al.to_csv(os.path.join(core.OUT, "verification.csv"), index=False)
    print(f"{int(al['pass'].sum())}/{len(al)} passed")
