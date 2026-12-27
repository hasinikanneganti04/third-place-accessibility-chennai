"""Direction 3 (pilot) - opening-hours-aware 2SFCA, reported as bounds.

Only 66 of 385 spaces have OSM opening_hours (57 of them libraries), so three supply cases are run:
  lower    a space with unknown hours is treated as closed
  central  unknown hours take the category pattern in ASSUMED (assumption, not data)
  upper    a space with unknown hours is treated as always open
S_j(window) = share of the window the space is open; a cell has access if some reachable S_j > 0.5.
"""
import os
import re

import geopandas as gpd
import numpy as np
import pandas as pd

import core

DAYS = ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]
WINDOWS = {"Dawn 06-08": (6, 8), "Morning 08-11": (8, 11), "Midday 12-15": (12, 15), "Evening 16-19": (16, 19), "Night 19-21": (19, 21), "Late 21-23": (21, 23)}
LATE = "Late 21-23"
DAY_TYPES = {"Weekday (Tue)": 1, "Friday": 4, "Sunday": 6}
# Category patterns for unknown hours. Basis: see REPORT.md, "Assumed hours".
ASSUMED = {"Temple Courtyard": "Mo-Su 06:00-12:00,16:00-21:00", "Sports Playground": "Mo-Su 05:00-21:00",
           "Local Market": "Mo-Su 06:00-21:00", "Community Centre": "Mo-Su 09:00-20:00", "Sports Centre": "Mo-Su 06:00-21:00",
           "Community Library": "Mo-Su 08:00-11:30,16:00-19:00; Fr off; Sa[2] off; PH off"}


def day_set(txt):
    out = set()
    for part in txt.replace(" ", "").split(","):
        a, _, b = part.partition("-")
        i, j = DAYS.index(a), DAYS.index(b or a)
        out |= {k % 7 for k in range(i, (j if j >= i else j + 7) + 1)}
    return out


def parse(oh):
    """OSM opening_hours subset used in this layer -> 7 lists of (open, close) hours.
    'Sa[2] off' (second Saturday) and 'PH off' do not affect the day types modelled."""
    week = [[] for _ in DAYS]
    for rule in (r.strip() for r in oh.split(";")):
        if not rule or rule.startswith("PH") or re.fullmatch(r"\w\w\[\d\] off", rule):
            continue
        m = re.fullmatch(r"((?:Mo|Tu|We|Th|Fr|Sa|Su)[A-Za-z,\- ]*?)?\s*(off|\d\d:\d\d.*)", rule)
        if not m:
            raise ValueError(f"unsupported opening_hours: {oh!r}")
        days = day_set(m[1]) if m[1] else set(range(7))
        spans = [] if m[2] == "off" else [tuple(int(h) + int(n) / 60 for h, n in re.findall(r"(\d\d):(\d\d)", s)) for s in m[2].split(",")]
        for k in days:
            week[k] = spans
    return week


def open_share(week, day, win):
    a, b = win
    return sum(max(0, min(b, c) - max(a, o)) for o, c in week[day]) / (b - a)


def main():
    d, s = core.load_demand(), core.load_supply()
    orig = core.read("Chennai_Public_Spaces_SUPPLY_ID_32644.gpkg").set_index("supply_uid").loc[s.supply_uid]
    leg = np.hypot(*(core.xy(orig) - core.xy(s)).T)
    con = d.connected.to_numpy()
    c = d[con]
    dist = core.Network().matrix(core.xy(s), c[["sx", "sy"]].to_numpy()) + c.entry_m.to_numpy() + leg[:, None]
    reach = dist <= core.CUTOFF_M
    pop, total = c.pop_cal.to_numpy(), d.pop_cal.sum()
    known = s.opening_hours.notna().to_numpy()
    wk = [parse(o) if k else None for o, k in zip(s.opening_hours, known)]
    asm = {k: parse(v) for k, v in ASSUMED.items()}

    inv = pd.DataFrame({"known": known, "category": s.category}).groupby("category").known.agg(["size", "sum"])
    inv.columns = ["spaces", "hours_known"]
    inv["hours_unknown"] = inv.spaces - inv.hours_known
    inv.to_csv(os.path.join(core.TABLES, "d3_hours_inventory.csv"))

    base_any = reach.any(0)
    rows, keep = [], {}
    for dn, day in DAY_TYPES.items():
        for wn, win in WINDOWS.items():
            kn = np.array([open_share(w, day, win) if w else np.nan for w in wk])
            fill = np.array([open_share(asm[k], day, win) for k in s.category])
            for case, sj in (("lower", np.where(known, kn, 0)), ("central", np.where(known, kn, fill)), ("upper", np.where(known, kn, 1))):
                acc = reach[sj > .5].any(0)
                a = core.two_sfca(dist, pop, supply=sj)[0]
                keep[dn, wn, case] = acc, a
                rows.append({"day": dn, "window": wn, "case": case, "spaces_open": int((sj > .5).sum()), "residents_with_access": pop[acc].sum(),
                             "pct_of_residents": 100 * pop[acc].sum() / total, "effective_spaces": sj.sum(), "mean_access_per_100k": 1e5 * (a * pop).sum() / total})
    t = pd.DataFrame(rows)
    # every ASSUMED pattern ends by 21:00, so a central value after 21:00 would only restate the assumption
    t.loc[(t.window == LATE) & (t.case == "central"), t.columns[3:]] = np.nan
    t.to_csv(os.path.join(core.TABLES, "d3_access_by_window.csv"), index=False)

    # libraries only: the one category where hours are mostly observed (57 of 69)
    lib = (s.category == "Community Library").to_numpy()
    lr = []
    for dn, day in DAY_TYPES.items():
        for wn, win in WINDOWS.items():
            o = np.array([bool(w) and open_share(w, day, win) > .5 for w in wk])
            lr.append({"day": dn, "window": wn, "libraries_known_open": int((o & lib).sum()), "residents_low": pop[reach[o & lib].any(0)].sum(), "residents_high": pop[reach[(o | ~known) & lib].any(0)].sum()})
    lr = pd.DataFrame(lr)
    lr.to_csv(os.path.join(core.TABLES, "d3_libraries_only.csv"), index=False)

    # off-hours desert: access in the evening, none in the later window
    wards = core.read("Chennai_Wards_GCC_32644.gpkg").sort_values("ward_no")
    pts = gpd.GeoDataFrame({"pop": pop}, geometry=c.geometry.values, crs=c.crs)
    j = gpd.sjoin(pts, wards[["ward_no", "geometry"]], predicate="within")
    ward = j[~j.index.duplicated()].ward_no.reindex(pts.index)
    prof = pd.DataFrame({"ward_no": ward, "pop": pop})
    for wn in WINDOWS:
        for case in ("lower", "upper") if wn == LATE else ("lower", "central", "upper"):
            prof[f"{wn}|{case}"] = keep["Weekday (Tue)", wn, case][0] * pop
    g = prof.dropna().groupby("ward_no").sum()
    g = g.div(g.pop("pop"), axis=0).mul(100)
    g.to_csv(os.path.join(core.TABLES, "d3_ward_time_profile.csv"))
    out = gpd.GeoDataFrame({"demand_uid": c.demand_uid.values, "any_hours": base_any}, geometry=c.geometry.values, crs=c.crs)
    for wn in WINDOWS:
        tag = wn.split()[0].lower()
        for case in ("lower", "upper") if wn == LATE else ("lower", "central", "upper"):
            out[f"{tag}_{case}"] = keep["Weekday (Tue)", wn, case][0]
    # certain loss: no access even if every space with unknown hours were open
    out["midday_desert_central"] = base_any & ~out.midday_central
    out["midday_desert_certain"] = base_any & ~out.midday_upper
    out["night_desert_central"] = base_any & ~out.night_central
    out["night_desert_certain"] = base_any & ~out.night_upper
    out["late_desert_certain"] = base_any & ~out.late_upper
    out.to_file(os.path.join(core.LAYERS, "d3_temporal_access.gpkg"), driver="GPKG")

    wkday = t[t.day == "Weekday (Tue)"].pivot(index="window", columns="case", values="residents_with_access").loc[list(WINDOWS)]
    summ = {"spaces": len(s), "hours_known": int(known.sum()), "hours_known_libraries": int((known & lib).sum()), "libraries": int(lib.sum()),
            "residents_any_time": pop[base_any].sum(), "weekday_residents": wkday.to_dict("index"),
            "midday_loss_central": pop[out.midday_desert_central].sum(), "midday_loss_certain": pop[out.midday_desert_certain].sum(),
            "night_loss_central": pop[out.night_desert_central].sum(), "night_loss_certain": pop[out.night_desert_certain].sum(), "late_loss_certain": pop[out.late_desert_certain].sum(),
            "libraries_only": lr.to_dict("records")}
    core.save_json("d3_summary.json", summ)
    print(inv, "\n", t.round(1).to_string(), "\n", lr.round(0).to_string(), "\n", {k: v for k, v in summ.items() if k != "libraries_only"})


if __name__ == "__main__":
    main()
