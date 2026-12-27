"""Direction 2 - weight-space robustness and driver attribution for the 2SFCA-AHP index.

(a) Monte Carlo: perturb the six Saaty judgements log-normally, keep matrices with CR <= 0.1, rescore.
    "Very High" is a quintile, so it is re-derived inside every draw (top 20 % of cells / 39 of 196 wards).
(b) Attribution: the index is linear, so its Shapley values are exact: phi = w (x - mean x).
    XGBoost + SHAP is used (i) to confirm that identity and (ii) with network-only features, which are
    not inputs to the index and therefore give a non-circular explanation of where deprivation occurs.
"""
import itertools
import math
import os
from concurrent.futures import ThreadPoolExecutor

import geopandas as gpd
import numpy as np
import pandas as pd
import xgboost as xgb
from scipy import sparse, stats
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
from sklearn.model_selection import GroupKFold

import core
from core import CRIT_LABEL, CRITERIA, W0

N_DRAWS, SEED, SIGMA = 10000, 42, 0.5
TOP_WARDS = 39  # top 20 % of 196
IU = np.triu_indices(4, 1)


def draw_weights(sigma, n, rng):
    """n weight vectors from log-normally perturbed judgement matrices with CR <= 0.1."""
    kept, tried, ok_total = [], 0, 0
    while ok_total < n:
        a = np.tile(core.AHP_MATRIX, (4000, 1, 1))
        a[:, IU[0], IU[1]] *= np.exp(rng.normal(0, sigma, (4000, 6)))
        a[:, IU[1], IU[0]] = 1 / a[:, IU[0], IU[1]]
        w, cr = core.ahp(a)
        kept.append(w[cr <= .1])
        tried, ok_total = tried + 4000, ok_total + len(kept[-1])
    return np.concatenate(kept)[:n], ok_total / tried


def ranks_desc(v):
    return stats.rankdata(-v, axis=0)


def spearman_cols(r, r0):
    a, b = r - r.mean(0), (r0 - r0.mean())[:, None]
    return (a * b).sum(0) / np.sqrt((a ** 2).sum(0) * (b ** 2).sum())


def network_features(d, net):
    """Street-network structure around each cell. None of these enters the index."""
    pt = core.xy(d)
    mid = (net.verts[net.u] + net.verts[net.v]) / 2
    deg = np.bincount(np.r_[net.u, net.v], minlength=net.n)
    comp = connected_components(sparse.coo_matrix((np.ones(len(net.u)), (net.u, net.v)), shape=(net.n,) * 2), directed=False)[1]
    size = np.bincount(comp)[comp]
    f = {}
    near = cKDTree(mid).query_ball_point(pt, 500, workers=-1)
    f["street_km_500m"] = np.array([net.len[i].sum() for i in near]) / 1e3
    f["junctions_500m"] = cKDTree(net.verts[deg >= 3]).query_ball_point(pt, 500, return_length=True, workers=-1)
    f["dead_ends_500m"] = cKDTree(net.verts[deg == 1]).query_ball_point(pt, 500, return_length=True, workers=-1)
    f["dist_to_road_m"], i = cKDTree(net.verts).query(pt)
    f["log_component_size"] = np.log10(size[i])
    return pd.DataFrame(f, dtype=float)


# one thread per model: with more, results change with the number of threads. Models are fitted side by side instead
XGB = dict(n_estimators=300, max_depth=6, learning_rate=.08, subsample=.8, colsample_bytree=.8, random_state=SEED, n_jobs=1, tree_method="hist")


def spatial_cv(x, y, blocks):
    def r2(fold):
        tr, te = fold
        m = xgb.XGBRegressor(**XGB).fit(x[tr], y[tr])
        return 1 - ((y[te] - m.predict(x[te])) ** 2).sum() / ((y[te] - y[te].mean()) ** 2).sum()

    with ThreadPoolExecutor(4) as ex:
        return list(ex.map(r2, GroupKFold(5).split(x, y, blocks)))


def interventional_shap(model, x, bg):
    """Exact interventional Shapley values by enumerating all feature coalitions."""
    n, m = x.shape[1], len(x)
    val = {}
    for s in itertools.chain.from_iterable(itertools.combinations(range(n), r) for r in range(n + 1)):
        z = np.tile(bg, (m, 1))
        for j in s:
            z[:, j] = np.repeat(x[:, j], len(bg))
        val[s] = model.predict(z).reshape(m, len(bg)).mean(1)
    phi = np.zeros(x.shape)
    for j in range(n):
        for s in val:
            if j not in s:
                phi[:, j] += math.factorial(len(s)) * math.factorial(n - len(s) - 1) / math.factorial(n) * (val[tuple(sorted(s + (j,)))] - val[s])
    return phi


def monte_carlo(x, agg, base_w, sigma_draws, cells=False):
    n = len(sigma_draws)
    xt, k80 = x.T.astype("float32"), len(x) - 9654  # quintile size used by the submitted map
    ward_x = agg @ x  # the index is linear, so ward scores are ward-mean criteria times weights
    vh = np.zeros(len(x))
    for i in range(0, n if cells else 0, 200):
        s = sigma_draws[i:i + 200].astype("float32") @ xt
        vh += (s >= np.partition(s, k80, axis=1)[:, k80:k80 + 1]).sum(0)
    r = ranks_desc(ward_x @ sigma_draws.T)
    return vh / n, r, spearman_cols(r, ranks_desc(base_w))


def main():
    rng = np.random.default_rng(SEED)
    d = core.load_demand()
    wards = core.read("Chennai_Wards_GCC_32644.gpkg").sort_values("ward_no").reset_index(drop=True)
    x, pop = d[CRITERIA].to_numpy(), d.pop_cal.to_numpy()
    j = gpd.sjoin(d[["demand_uid", "geometry"]], wards[["ward_no", "geometry"]], predicate="within")
    j = j[~j.index.duplicated()]
    d["ward_no"] = j.ward_no
    has = d.ward_no.notna().to_numpy()
    wi = np.searchsorted(wards.ward_no, d.ward_no[has].astype(int))
    agg = sparse.csr_matrix((pop[has], (wi, np.flatnonzero(has))), shape=(len(wards), len(d)))
    agg = sparse.diags(1 / np.asarray(agg.sum(1)).ravel()) @ agg
    base_w = agg @ (x @ W0)
    base_rank = ranks_desc(base_w)

    # ---------- (a) robustness ----------
    spread = []
    for sg in (.25, SIGMA, .75, 1.0):
        w, acc = draw_weights(sg, N_DRAWS, rng)
        p_vh, r, rho = monte_carlo(x, agg, base_w, w, cells=sg == SIGMA)
        if sg == SIGMA:
            main_mc = (w, acc, p_vh, r, rho)
        top = (r <= TOP_WARDS).mean(1)
        spread.append(dict(scheme=f"AHP judgements, sigma={sg}", accepted_pct=100 * acc, rho_min=rho.min(), rho_p05=np.quantile(rho, .05), rho_median=np.median(rho),
                           top39_always_ge95=int(((base_rank <= TOP_WARDS) & (top >= .95)).sum()), top39_below_80=int(((base_rank <= TOP_WARDS) & (top < .8)).sum())))
    w = rng.dirichlet(np.ones(4), N_DRAWS)  # any non-negative weights at all: ignores the AHP judgements
    _, r, rho = monte_carlo(x, agg, base_w, w)
    top_any = (r <= TOP_WARDS).mean(1)
    spread.append(dict(scheme="Any weights (uniform on simplex)", accepted_pct=100., rho_min=rho.min(), rho_p05=np.quantile(rho, .05), rho_median=np.median(rho),
                       top39_always_ge95=int(((base_rank <= TOP_WARDS) & (top_any >= .95)).sum()), top39_below_80=int(((base_rank <= TOP_WARDS) & (top_any < .8)).sum())))
    pd.DataFrame(spread).to_csv(os.path.join(core.TABLES, "d2_weight_spread_sensitivity.csv"), index=False)

    w, acc, p_vh, r, rho = main_mc
    top = (r <= TOP_WARDS).mean(1)
    ws = pd.DataFrame({"ward_no": wards.ward_no, "ward_name": wards.get("ward_name"), "residents": np.bincount(wi, pop[has], len(wards)),
                       "priority": base_w, "rank": base_rank.astype(int), "rank_mean": r.mean(1), "rank_p05": np.quantile(r, .05, 1), "rank_p95": np.quantile(r, .95, 1),
                       "p_very_high": top, "p_very_high_any_weights": top_any})
    ws["status"] = np.select([top >= .95, top >= .5, top > .05], ["Robust priority", "Likely priority", "Borderline"], "Never a priority")
    ws.loc[top > 0, "status"] = ws.loc[top > 0, "status"].replace("Never a priority", "Rarely a priority")

    # ---------- (b) attribution ----------
    phi = W0 * (x - np.average(x, axis=0))
    y = x @ W0
    eff = np.abs(phi).mean(0) / np.abs(phi).mean(0).sum()
    xy = core.xy(d)
    blocks = (xy[:, 0] // 2000).astype(int) * 10000 + (xy[:, 1] // 2000).astype(int)
    net_f = network_features(d, core.Network())
    sets = {"criteria": x, "criteria+network": np.c_[x, net_f], "network": net_f.to_numpy()}
    cv = {k: spatial_cv(v, y, blocks) for k, v in sets.items()}
    with ThreadPoolExecutor(3) as ex:
        mdl = dict(zip(sets, ex.map(lambda v: xgb.XGBRegressor(**XGB).fit(v, y), sets.values())))
    for m in mdl.values():
        m.set_params(n_jobs=6)  # predicting is row by row, so threads cannot change it
    smp, bg = rng.choice(len(x), 2000, replace=False), x[rng.choice(len(x), 200, replace=False)]
    sh = interventional_shap(mdl["criteria"], x[smp], bg)
    exact = W0 * (x[smp] - bg.mean(0))
    tree = {k: mdl[k].get_booster().predict(xgb.DMatrix(v), pred_contribs=True)[:, :-1] for k, v in sets.items()}

    def share(a):
        a = np.abs(a).mean(0)
        return a / a.sum()

    tree_cn = np.abs(tree["criteria+network"]).mean(0)
    cmp = pd.DataFrame({"criterion": [CRIT_LABEL[c] for c in CRITERIA], "ahp_weight": W0, "criterion_sd": x.std(0),
                        "exact_shapley_share": eff, "xgb_interventional_share": share(sh), "xgb_treeshap_path_share": share(tree["criteria"]),
                        "xgb_treeshap_with_network_share": tree_cn[:4] / tree_cn[:4].sum()})
    cmp["influence_ratio"] = cmp.exact_shapley_share / cmp.ahp_weight
    cmp.to_csv(os.path.join(core.TABLES, "d2_ahp_vs_shap.csv"), index=False)
    pd.DataFrame({"feature": net_f.columns, "mean_abs_shap": np.abs(tree["network"]).mean(0), "share": share(tree["network"]),
                  "spearman_with_score": [stats.spearmanr(net_f[c], y).statistic for c in net_f]}).sort_values("share", ascending=False).to_csv(os.path.join(core.TABLES, "d2_network_drivers.csv"), index=False)

    # what lifts a ward above the city average, and how far its attribution mix departs from the AHP weights
    ward_phi = agg @ phi
    ward_abs = agg @ np.abs(phi)
    ward_mix = ward_abs / ward_abs.sum(1, keepdims=True)
    for i, c in enumerate(CRITERIA):
        ws[f"phi_{c}"] = ward_phi[:, i]
    ws["main_driver"] = [CRIT_LABEL[CRITERIA[i]] for i in ward_phi.argmax(1)]
    ws.loc[ward_phi.sum(1) <= 0, "main_driver"] = "Below city average"
    ws["ahp_shap_mismatch"] = np.abs(ward_mix - W0).sum(1) / 2  # total variation distance, 0 = same, 1 = disjoint
    # queue if each criterion's weight equalled its measured influence
    dd_rank = ranks_desc(agg @ (x @ eff))
    ws["rank_data_driven_weights"] = dd_rank.astype(int)
    ws.sort_values("rank").to_csv(os.path.join(core.TABLES, "d2_ward_robustness_drivers.csv"), index=False)
    wg = wards[["ward_no", "geometry"]].merge(ws, on="ward_no")
    wg.to_file(os.path.join(core.LAYERS, "d2_ward_robustness_drivers.gpkg"), driver="GPKG")
    drv = np.array([CRIT_LABEL[c] for c in CRITERIA])[phi.argmax(1)]
    cells = gpd.GeoDataFrame({"demand_uid": d.demand_uid, "p_very_high": p_vh, "score": y, "main_driver": np.where(phi.sum(1) > 0, drv, "Below city average"),
                              **{f"phi_{c}": phi[:, i] for i, c in enumerate(CRITERIA)}}, geometry=d.geometry, crs=d.crs)
    cells.to_file(os.path.join(core.LAYERS, "d2_cell_robustness_drivers.gpkg"), driver="GPKG")

    base_vh = (d.priority_class == core.VH).to_numpy()
    summ = {"ahp_matrix": core.AHP_MATRIX, "weights": W0, "cr": core.CR0, "sigma": SIGMA, "draws": N_DRAWS, "acceptance_pct": 100 * acc,
            "weight_p05_p50_p95": {c: np.quantile(w[:, i], [.05, .5, .95]) for i, c in enumerate(CRITERIA)},
            "spearman": {"min": rho.min(), "p05": np.quantile(rho, .05), "median": np.median(rho)},
            "ward_status_counts": ws.status.value_counts().to_dict(),
            "baseline_top39_status": ws[ws["rank"] <= TOP_WARDS].status.value_counts().to_dict(),
            "baseline_top39_not_robust": ws[(ws["rank"] <= TOP_WARDS) & (ws.p_very_high < .95)][["ward_no", "rank", "p_very_high"]].to_dict("records"),
            "cells_vh": int(base_vh.sum()), "cells_vh_p95": int((base_vh & (p_vh >= .95)).sum()), "cells_vh_below_50": int((base_vh & (p_vh < .5)).sum()),
            "residents_vh_p95": pop[base_vh & (p_vh >= .95)].sum(),
            "cv_r2": {k: [np.mean(v), np.min(v), np.max(v)] for k, v in cv.items()},
            "xgb_vs_exact_shapley_corr": float(np.corrcoef(sh.ravel(), exact.ravel())[0, 1]), "xgb_vs_exact_shapley_mae": float(np.abs(sh - exact).mean()),
            "ahp_vs_shap": cmp.set_index("criterion").to_dict("index"), "ahp_vs_exact_spearman": stats.spearmanr(W0, eff).statistic,
            "ward_main_driver_counts": ws.main_driver.value_counts().to_dict(),
            "data_driven_queue": {"spearman": stats.spearmanr(base_rank, dd_rank).statistic, "top39_overlap": int(((base_rank <= 39) & (dd_rank <= 39)).sum()), "max_shift": float(np.abs(base_rank - dd_rank).max())}}
    core.save_json("d2_summary.json", summ)
    print(pd.DataFrame(spread).round(3).to_string(), "\n", cmp.round(3).to_string())
    print({k: v for k, v in summ.items() if k not in ("ahp_matrix", "ahp_vs_shap")})
    print(pd.read_csv(os.path.join(core.TABLES, "d2_network_drivers.csv")).round(3))


if __name__ == "__main__":
    main()
