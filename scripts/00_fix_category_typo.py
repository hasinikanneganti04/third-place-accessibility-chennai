"""Step 0 - merge the mislabelled 'sports_pla' category into 'Sports Playground' and recompute what depends on it.

A cell that reaches both labels had one category counted twice, so its diversity_15 drops by 1. Then
c4, priority_score, the quintile classes and the ward scores are recomputed with the submitted formulas.
The submitted layers in data/ are left untouched; corrected copies go to data/corrected/.
"""
import os

import geopandas as gpd
import numpy as np
import pandas as pd

import core

LABELS = ["Very Low Priority / Well Served", "Low Priority", "Moderate Priority", "High Priority", core.VH]


def main():
    d, s = core.load_demand(corrected=False), core.load_supply(corrected=False)
    orig = core.read("Chennai_Public_Spaces_SUPPLY_ID_32644.gpkg").set_index("supply_uid").loc[s.supply_uid]
    con = d.connected.to_numpy()
    c = d[con]
    dist = core.Network().matrix(core.xy(s), c[["sx", "sy"]].to_numpy()) + c.entry_m.to_numpy() + np.hypot(*(core.xy(orig) - core.xy(s)).T)[:, None]
    reach = dist <= core.CUTOFF_M
    twice = np.zeros(len(d), bool)
    twice[con] = reach[(s.category == core.TYPO).to_numpy()].any(0) & reach[(s.category == core.TYPO_FIX).to_numpy()].any(0)

    old = d[["demand_uid", "diversity_15", "priority_score", "priority_class"]].copy()
    d["diversity_15"] -= twice
    d["c4_div_def"] = 1 - d.diversity_15 / d.diversity_15.max()
    d["priority_score"] = d[core.CRITERIA].to_numpy() @ core.W0
    brk = np.quantile(d.priority_score, [.2, .4, .6, .8])
    d["priority_class"] = np.array(LABELS)[np.searchsorted(brk, d.priority_score)]

    os.makedirs(core.CORRECTED, exist_ok=True)
    s.assign(category=s.category.replace({core.TYPO: core.TYPO_FIX})).to_file(os.path.join(core.CORRECTED, core.SUPPLY), driver="GPKG")
    d.drop(columns=["connected", "sx", "sy"]).to_file(os.path.join(core.CORRECTED, core.DEMAND), driver="GPKG")

    w = core.read(core.WARD_SUMMARY).set_index("ward_no")
    j = gpd.sjoin(d[["pop_cal", "priority_score", "geometry"]], core.read("Chennai_Wards_GCC_32644.gpkg")[["ward_no", "geometry"]], predicate="within")
    j = j[~j.index.duplicated()]
    g = j.assign(p=j.pop_cal * j.priority_score).groupby("ward_no").agg(p=("p", "sum"), a=("pop_cal", "sum"), m=("priority_score", "mean"))
    old_w = w.ward_priority_weighted.copy()
    w["mean_priority"], w["sum_priority_x_pop"], w["ward_priority_weighted"] = g.m, g.p, g.p / g.a
    w.reset_index().to_file(os.path.join(core.CORRECTED, core.WARD_SUMMARY), driver="GPKG")

    r0, r1 = old_w.rank(ascending=False), w.ward_priority_weighted.rank(ascending=False)
    ch = pd.DataFrame({"rank_submitted": r0.astype(int), "rank_corrected": r1.astype(int), "score_submitted": old_w, "score_corrected": w.ward_priority_weighted}).sort_values("rank_corrected")
    ch.reset_index().to_csv(os.path.join(core.TABLES, "d0_ward_rank_before_after.csv"), index=False)
    k = pd.Series(LABELS)
    num = {v: i for i, v in k.items()}
    step = d.priority_class.map(num) - old.priority_class.map(num)
    out = {"spaces_relabelled": int((s.category == core.TYPO).sum()), "cells_corrected": int(twice.sum()), "residents_in_corrected_cells": d.pop_cal[twice].sum(),
           "score_increase_per_cell": core.W0[3] / d.diversity_15.max(), "max_diversity": int(d.diversity_15.max()),
           "cells_changing_class": int((step != 0).sum()), "cells_up": int((step > 0).sum()), "cells_down": int((step < 0).sum()), "very_high_cells_changed": int(((d.priority_class == core.VH) != (old.priority_class == core.VH)).sum()),
           "class_counts": d.priority_class.value_counts().to_dict(), "breaks": brk,
           "wards_changing_rank": int((r0 != r1).sum()), "max_rank_shift": int((r0 - r1).abs().max()), "top39_same": bool(set(r0[r0 <= 39].index) == set(r1[r1 <= 39].index)),
           "top39_rank_changes": int(((r0 != r1) & (r0 <= 39)).sum())}
    core.save_json("d0_typo_fix_summary.json", out)
    print(out)


if __name__ == "__main__":
    main()
