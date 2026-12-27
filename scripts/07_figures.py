"""Draws every figure from the saved outputs. Needs scripts 02, 03 and 04 to have been run once.

Usage: python 07_figures.py            all figures
       python 07_figures.py d1_fig3    only the figures whose name starts with d1_fig3
"""
import json
import logging
import os
import sys

import geopandas as gpd
import matplotlib
import numpy as np
import pandas as pd
from matplotlib.collections import PolyCollection

import core

matplotlib.use("Agg")
logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)  # fallback fonts have no semibold
from matplotlib import font_manager  # noqa: E402
from matplotlib import pyplot as plt  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

FONTS = {f.name for f in font_manager.fontManager.ttflist}
plt.rcParams.update({"font.family": [f for f in ("Segoe UI", "Helvetica Neue", "Arial", "DejaVu Sans") if f in FONTS], "font.size": 11, "axes.edgecolor": "#c2c2c2", "axes.linewidth": 1,
                     "axes.labelcolor": "#666666", "xtick.color": "#666666", "ytick.color": "#666666", "xtick.major.size": 0, "ytick.major.size": 0,
                     "xtick.major.pad": 6, "ytick.major.pad": 6, "lines.solid_capstyle": "round", "figure.facecolor": "white"})
INK, INK2, GRID = "#191919", "#666666", "#e7e7e7"
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"  # categorical order, checked for colour-blind separation
LAND, WARD = "#f1f1ef", "#ffffff"
RAMP = LinearSegmentedColormap.from_list("blues", ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"])
SOURCE = "Data: OpenStreetMap contributors, WorldPop. Analysis: Team GeoVision."
HALO = dict(boxstyle="square,pad=.12", fc="white", ec="none")  # keeps gridlines out of numbers


def js(n):
    with open(os.path.join(core.OUT, n), encoding="utf-8") as f:
        return json.load(f)


def tab(n):
    return pd.read_csv(os.path.join(core.TABLES, n))


def layer(n):
    return gpd.read_file(os.path.join(core.LAYERS, n))


def frame(w, h, title, sub, note="", pilot=False):
    """Figure with headline, subtitle and source line at fixed distances from the page edge (inches)."""
    fig = plt.figure(figsize=(w, h))
    x = .45 / w
    fig.text(x, 1 - .42 / h, title, fontsize=19, fontweight="semibold", color=INK, va="top")
    fig.text(x, 1 - .90 / h, sub, fontsize=12, color=INK2, va="top", linespacing=1.45)
    fig.text(x, .22 / h, (note + "\n" if note else "") + SOURCE, fontsize=8.5, color=INK2, va="bottom", linespacing=1.6)
    if pilot:
        fig.text(1 - x, 1 - .47 / h, "PILOT", fontsize=11, fontweight="bold", color=INK, ha="right", va="top", bbox=dict(boxstyle="round,pad=.45", fc="#fdeccb", ec="none"))
    return fig


def axes_at(fig, left, bottom, right, top):
    """Axes placed by margins in inches."""
    w, h = fig.get_size_inches()
    return fig.add_axes([left / w, bottom / h, 1 - (left + right) / w, 1 - (bottom + top) / h])


def plain(ax, grid="y"):
    ax.spines[["top", "right", "left" if grid == "y" else "bottom"]].set_visible(False)
    ax.grid(axis=grid, color=GRID, lw=1)
    ax.set_axisbelow(True)


def save(fig, name):
    fig.savefig(os.path.join(core.FIGS, name + ".png"), dpi=200, facecolor="white")
    plt.close(fig)
    print("saved", name)


def keys(ax, items, **kw):
    """Legend from (colour, label, kind) with kind 's' swatch, 'o' dot, '-' line, '--' dashed line."""
    h = [plt.Line2D([], [], color=c, lw=2.5 if k in "--" else 0, ls=k if k in ("-", "--") else "", marker=k if k in ("s", "o") else None, ms=9, mec="none", label=t) for c, t, k in items]
    kw = {**dict(frameon=False, fontsize=10.5, labelcolor=INK, handletextpad=.6, labelspacing=.55, borderaxespad=0, borderpad=0), **kw}
    return ax.legend(handles=h, **kw)


# ---------- maps ----------
def base(ax, wards, bound, scale=True, sea=True):
    bound.plot(ax=ax, color=LAND, lw=0, zorder=0)
    x0, y0, x1, y1 = bound.total_bounds
    ax.set_xlim(x0 - 300, x1 + 300)
    ax.set_ylim(y0 - 300, y1 + 300)
    ax.set_aspect("equal")
    ax.set_axis_off()
    if sea:
        ax.text(x0 + .87 * (x1 - x0), y0 + .32 * (y1 - y0), "Bay of Bengal", rotation=80, fontsize=10, style="italic", color="#8aa9c4", ha="center", va="center")
    if scale:
        sx, sy = x0 + 200, y0 + 900
        ax.plot([sx, sx + 5000], [sy, sy], color=INK2, lw=2, solid_capstyle="butt")
        ax.text(sx + 2500, sy + 350, "5 km", ha="center", va="bottom", fontsize=9, color=INK2)
        ax.annotate("", (sx + 2500, sy + 4300), (sx + 2500, sy + 2500), arrowprops=dict(arrowstyle="-|>", color=INK2, lw=1.4))
        ax.text(sx + 2500, sy + 4450, "N", ha="center", va="bottom", fontsize=10, color=INK2, fontweight="semibold")


def cells(ax, g, color, z=1):
    """Draw 100 m cells as solid squares."""
    if len(g):
        c, h = core.xy(g), 52
        sq = c[:, None, :] + np.array([[-h, -h], [h, -h], [h, h], [-h, h]])
        ax.add_collection(PolyCollection(sq, facecolors=color, edgecolors="none", antialiased=False, rasterized=True, zorder=z), autolim=False)


def ward_lines(ax, wards, color=WARD, lw=.6):
    wards.boundary.plot(ax=ax, color=color, lw=lw, zorder=2)


def places():
    return core.read("Chennai_Wards_GCC_32644.gpkg").sort_values("ward_no"), core.read("chennai_bound_32644.gpkg")


# ---------- 1. siting ----------
def d1_fig1_coverage_by_budget():
    c, s = tab("d1_coverage_by_k.csv"), js("d1_summary.json")
    k, ten = c.k, c.set_index("k").loc[10]
    fig = frame(11, 6.9, f"Ten well-chosen sites reach {ten.opt_population / ten.random_mean:.1f}× as many people as ten picked at random",
                "Residents gaining a third place within a 15-minute walk, by number of sites built",
                f"{s['candidates']} candidate sites: open land mapped in OpenStreetMap. Shaded band: middle 90% of 10,000 random picks.")
    ax = axes_at(fig, .95, 1.35, 2.75, 1.4)
    ax.fill_between(k, c.random_p05 / 1e3, c.random_p95 / 1e3, color="#8a8a8a", alpha=.13, lw=0)
    for col, colr, lab, ls in (("random_mean", "#8a8a8a", "Random pick (average)", (0, (5, 3))), ("rule_solo", AQUA, "Most people per site first", "-"), ("rule_vh_cells", ORANGE, "Most high-need cells first", "-"), ("opt_population", BLUE, "Best possible plan", "-")):
        ax.plot(k, c[col] / 1e3, color=colr, lw=3 if col == "opt_population" else 2, ls=ls, zorder=4 if col == "opt_population" else 3)
        y = c[col].iloc[-1] / 1e3
        dy = {"opt_population": 13, "rule_solo": -13}.get(col, 0)  # their end points sit close together
        ax.plot(20, y, "o", ms=8, color=colr, mec="white", mew=1.5, zorder=5, clip_on=False)
        ax.annotate(f"{lab}\n", (20, y), xytext=(13, dy), textcoords="offset points", fontsize=11, color=INK, va="center", fontweight="semibold" if col == "opt_population" else "normal", linespacing=1.3)
        ax.annotate(f"\n{c[col].iloc[-1]:,.0f}", (20, y), xytext=(13, dy), textcoords="offset points", fontsize=11, color=INK2, va="center", linespacing=1.3)
    for col, dx, dy, ha, c_ in (("opt_population", -8, 8, "right", BLUE), ("random_mean", 8, -18, "left", "#8a8a8a")):
        ax.plot(10, ten[col] / 1e3, "o", ms=9, color=c_, mec="white", mew=1.8, zorder=6)
        ax.annotate(f"{ten[col]:,.0f}", (10, ten[col] / 1e3), xytext=(dx, dy), textcoords="offset points", ha=ha, fontsize=12, fontweight="semibold", color=INK)
    ax.set(xlim=(1, 20), ylim=(0, 228), xticks=[1, 5, 10, 15, 20], yticks=range(0, 201, 50), xlabel="Sites built")
    ax.set_yticklabels(["0"] + [f"{v}K" for v in range(50, 201, 50)])
    plain(ax)
    save(fig, "d1_fig1_coverage_by_budget")


def d1_fig2_equity_frontier():
    f, s = tab("d1_equity_frontier.csv"), js("d1_summary.json")
    ten = s["by_k"]["10"]
    c = tab("d1_coverage_by_k.csv").set_index("k")
    a, b = (set(c.loc[10, f"sites_opt_{o}"].split(";")) for o in ("population", "equity"))
    fig = frame(12, 6.6, f"At ten sites, putting the most deprived first costs {100 * (1 - ten['opt_equity'] / ten['opt_population']):.0f}% of overall coverage",
                "What changes when each Very-High-priority resident counts more than once in the siting model",
                f"Counting them twice swaps {' and '.join(sorted(a - b))} for {' and '.join(sorted(b - a))} in the ten-site plan.")
    ax = axes_at(fig, 1.15, 1.5, 6.6, 2.35)
    fig.text(.45 / 12, 1 - 1.62 / 6.6, "Counting them twice, by plan size", fontsize=12.5, fontweight="semibold", color=INK)
    for i, k in enumerate((5, 10, 20)):
        v = s["by_k"][str(k)]
        gain, loss = v["opt_equity_vh"] - v["opt_population_vh"], v["opt_equity"] - v["opt_population"]
        for y, val, col in ((i - .17, gain, BLUE), (i + .17, loss, ORANGE)):
            ax.barh(y, val, .28, color=col, lw=0)
            ax.annotate("0" if abs(val) < .5 else f"{val:+,.0f}".replace("-", "−"), (val, y), xytext=(6 if val > -.5 else -6, 0), textcoords="offset points", ha="left" if val > -.5 else "right", va="center", fontsize=11, color=INK, bbox=HALO)
    ax.axvline(0, color="#c2c2c2", lw=1)
    ax.set(xlim=(-8600, 13600), ylim=(2.5, -.5), yticks=range(3), xticks=[-5000, 0, 5000, 10000])
    ax.set_yticklabels([f"{k} sites" for k in (5, 10, 20)], fontsize=11, color=INK)
    ax.set_xticklabels(["−5K", "0", "+5K", "+10K"])
    ax.set_xlabel("Change in residents reached")
    ax.spines[:].set_visible(False)
    ax.grid(axis="x", color=GRID, lw=1)
    ax.set_axisbelow(True)
    keys(ax, [(BLUE, "Very-High residents reached", "s"), (ORANGE, "All residents reached", "s")], loc="lower left", bbox_to_anchor=(-.12, 1.03), ncol=2, columnspacing=1.4)

    ax = axes_at(fig, 7.0, 1.5, .55, 2.35)
    fig.text(6.35 / 12, 1 - 1.62 / 6.6, "All weights tried, 10-site plan", fontsize=12.5, fontweight="semibold", color=INK)
    fig.text(6.35 / 12, 1 - 2.02 / 6.6, "Very-High residents reached (up) against all residents reached (right)", fontsize=10.5, color=INK2, va="center")
    g = f[f.k == 10].groupby(["residents", "vh_residents"])["lambda"].agg(["min", "max"]).reset_index().sort_values("residents")
    ax.plot(g.residents / 1e3, g.vh_residents / 1e3, color=BLUE, lw=2.2, marker="o", ms=9, mec="white", mew=1.6, zorder=3)
    for r in g.itertuples():
        txt = f"{r.min:g}×" + (f" to {r.max:g}×" if r.max > r.min else "")
        ax.annotate("Equal weight" + (f", up to {r.max:g}×" if r.max > 1 else "") if r.min == 1 else txt, (r.residents / 1e3, r.vh_residents / 1e3), xytext=(-12, -4 if r.min <= 2 else -15) if r.min < 10 else (0, -20), textcoords="offset points",
                    ha="right" if r.min < 10 else "center", fontsize=10.5, color=INK, fontweight="semibold" if r.min in (1, 2) else "normal", bbox=HALO, zorder=1)
    (x0, x1), (y0, y1) = ((v.min() / 1e3, v.max() / 1e3) for v in (g.residents, g.vh_residents))
    ax.set(xlim=(x0 - .16 * (x1 - x0), x1 + .08 * (x1 - x0)), ylim=(y0 - .12 * (y1 - y0), y1 + .12 * (y1 - y0)))
    for axis in (ax.xaxis, ax.yaxis):
        axis.set_major_locator(plt.MaxNLocator(4, integer=True))
        axis.set_major_formatter(lambda v, _: f"{v:.0f}K")
    ax.set_xlabel("Axes do not start at zero", fontsize=9.5)
    plain(ax)
    save(fig, "d1_fig2_equity_frontier")


def siting_map(ax, p, d, wards, bound, size=250, fs=10.5, patches=True, **kw):
    base(ax, wards, bound, **kw)
    cells(ax, d[d.connected & (d.sfca_15 == 0)], "#fbdcc9")
    ward_lines(ax, wards)
    if patches:
        q = p[~(p.rank_population <= 10)]  # most sites are too small to see at this scale, so each gets a dot
        for v, col in (("ok", "#5f5f5f"), ("flag", "#b9b9b9")):
            ax.scatter(q.x[q.visual == v], q.y[q.visual == v], s=62, color=col, edgecolor="white", lw=1, zorder=4)
    for r in p[p.rank_population <= 10].sort_values("rank_population", ascending=False).itertuples():
        ax.scatter(r.x, r.y, s=size, color=BLUE, edgecolor="white", lw=1.8, zorder=5)
        ax.annotate(int(r.rank_population), (r.x, r.y), xytext=(0, -.5), textcoords="offset points", color="white", ha="center", va="center", fontsize=fs, fontweight="bold", zorder=6)


def d1_fig3_build_order_map():
    p, d, (wards, bound) = layer("d1_candidate_sites_ranked.gpkg"), core.load_demand(), places()
    t = tab("d1_ranked_portfolio_population.csv").head(10)
    fig = frame(12, 13, "Where to build first: ten sites, in order",
                f"Each site is the one that adds the most residents after those before it. Together they reach {t.residents_cumulative.iloc[-1]:,.0f} people.",
                "Sites are open land mapped in OpenStreetMap. They were checked on maps and satellite images only; nobody has visited them.")
    siting_map(axes_at(fig, .35, 1.0, 4.95, 1.45), p, d, wards, bound)
    ax = axes_at(fig, 8.3, 5.35, 1.0, 2.35)
    ax.barh(range(10), t.residents_added, .42, color=BLUE, lw=0)
    for i, r in enumerate(t.itertuples()):
        ax.annotate(f"{r.residents_added:,.0f}", (r.residents_added, i), xytext=(6, 0), textcoords="offset points", va="center", fontsize=10.5, color=INK)
        ax.annotate(str(r.rank), (0, i), xytext=(-98, 0), textcoords="offset points", ha="center", va="center", fontsize=10, fontweight="bold", color="white", bbox=dict(boxstyle="circle,pad=.28", fc=BLUE, ec="none"))
        ax.annotate(f"{r.site_id}{'*' if 'doubtful' in r.decision else ''}, ward {r.ward_no}", (0, i), xytext=(-82, 0), textcoords="offset points", va="center", fontsize=11, color=INK)
    ax.set(ylim=(9.6, -.6), xlim=(0, t.residents_added.max()))
    ax.set_axis_off()
    fig.text(6.8 / 12, 1 - 2.1 / 13, "Residents added by each site", fontsize=12.5, fontweight="semibold", color=INK)
    fig.text(6.8 / 12, 1 - 7.95 / 13, "* Looks doubtful on satellite\n" + "\n".join(f"{r.site_id}: {r.seen_on_satellite[0].lower() + r.seen_on_satellite[1:]}" for r in t.itertuples() if "doubtful" in r.decision), fontsize=10, color=INK2, va="top", linespacing=1.5)
    ax = axes_at(fig, 6.85, 2.0, .5, 9.6)
    ax.set_axis_off()
    keys(ax, [(BLUE, "Build order, first ten sites", "o"), ("#5f5f5f", "Other candidate site", "o"), ("#b9b9b9", "Other candidate, looks doubtful on satellite", "o"), ("#fbdcc9", "Areas with no third place within 15 minutes", "s")], loc="upper left")
    save(fig, "d1_fig3_build_order_map")


# ---------- 2. robustness ----------
STATUS = {"Robust priority": ("#0e3d7e", "Stays a priority (95% of runs or more)"), "Likely priority": ("#6aabf1", "Usually a priority (50 to 95%)"),
          "Borderline": ("#f2a600", "Borderline (5 to 50%)"), "Rarely a priority": ("#b5b5b5", "Rarely (under 5%)"), "Never a priority": ("#e3e3e1", "Never")}


def d2_fig1_rank_stability():
    w, s = tab("d2_ward_robustness_drivers.csv"), js("d2_summary.json")
    t = w[w["rank"] <= 50].sort_values("rank")
    fig = frame(11, 14, f"{s['baseline_top39_status']['Robust priority']} of the 39 priority wards stay a priority in at least 95% of weightings",
                f"Range of each ward's rank across {s['draws']:,} alternative expert weightings, 50 most deprived wards",
                "Bars run from the 5th to the 95th percentile of rank. Every weighting used passes the usual AHP consistency test (CR ≤ 0.1).")
    ax = axes_at(fig, 1.35, 1.4, .6, 2.3)
    ax.axvspan(.3, 39.5, color="#eef5fd", lw=0, zorder=0)
    ax.axvline(39.5, color=INK2, lw=1.5, ls=(0, (6, 4)), zorder=1)
    ax.text(39.9, 1, "Priority cut-off:\n39 of 196 wards", fontsize=10.5, color=INK2, va="center", bbox=HALO, zorder=2)
    for r in t.itertuples():
        ax.plot([r.rank_p05, r.rank_p95], [r.rank] * 2, color=STATUS[r.status][0], lw=8, solid_capstyle="round", zorder=2)
    ax.scatter(t["rank"], t["rank"], s=30, color="white", edgecolor=INK, lw=1.4, zorder=3)
    for r in t[t.status == "Likely priority"].itertuples():
        ax.annotate(f"{100 * r.p_very_high:.0f}% of runs", (r.rank_p95, r.rank), xytext=(10, 0), textcoords="offset points", fontsize=10.5, color=INK, va="center", fontweight="semibold")
    ax.set(ylim=(50.8, .2), xlim=(.3, 53), xticks=[1, 10, 20, 30, 40, 50], xlabel="Rank (1 = most deprived)")
    ax.set_yticks(t["rank"], [f"Ward {n}" for n in t.ward_no], fontsize=9.5, color=INK)
    plain(ax, "x")
    ax.spines["left"].set_visible(False)
    items = [(c, l, "-") for k, (c, l) in STATUS.items() if k in set(t.status)]
    lg = keys(ax, items + [("white", "Rank with the submitted weights", "o")], loc="lower left", bbox_to_anchor=(-.095, 1.008), ncol=3, columnspacing=2, handlelength=1.8)
    for ln in lg.get_lines()[:-1]:
        ln.set_linewidth(8)
    lg.get_lines()[-1].set(markeredgecolor=INK, markeredgewidth=1.4, markersize=6.5)
    save(fig, "d2_fig1_rank_stability")


def d2_fig2_ward_maps():
    w, (wards, bound) = layer("d2_ward_robustness_drivers.gpkg"), places()
    fig = frame(16, 12.6, "Most priority wards lie on the north and west edges, and long walks are the main reason",
                "196 wards of Greater Chennai. Palest areas are outside the mapped wards.", "Panel 3 compares each criterion's share of influence in a ward with its AHP weight: 0% means they match, 100% means no overlap.")
    drv = {"Walking burden": BLUE, "Population pressure": ORANGE, "Diversity deficit": AQUA, "Below city average": "#e3e3e1"}
    n1, n2 = w.status.value_counts(), w.main_driver.value_counts()
    panels = (("Is the ward a priority under\nother reasonable weights?", w.status.map({k: v[0] for k, v in STATUS.items()}), [(c, f"{k}: {n1.get(k, 0)}", "s") for k, (c, _) in STATUS.items()]),
              ("What lifts it above the\ncity average?", w.main_driver.map(drv), [(c, f"{k}: {n2.get(k, 0)}", "s") for k, c in drv.items()]), ("Where does influence depart\nmost from the AHP weights?", None, None))
    for i, (title, col, items) in enumerate(panels):
        x = .45 + 5.15 * i
        ax = fig.add_axes([x / 16, 1.0 / 12.6, 4.85 / 16, 8.7 / 12.6])
        base(ax, wards, bound, scale=i == 0, sea=False)
        m = 100 * w.ahp_shap_mismatch
        w.plot(ax=ax, color=col if col is not None else RAMP((m - m.min()) / (m.max() - m.min())), edgecolor="white", lw=.6, zorder=1)
        fig.text(x / 16, 1 - 1.55 / 12.6, str(i + 1), fontsize=13, fontweight="semibold", color=INK2, va="top")
        fig.text(x / 16 + .012, 1 - 1.55 / 12.6, title, fontsize=13, fontweight="semibold", color=INK, va="top", linespacing=1.35)
        la = fig.add_axes([x / 16 + .012, 1 - 3.95 / 12.6, 3 / 16, 1.6 / 12.6])
        la.set_axis_off()
        if items:
            keys(la, items, loc="upper left")
        else:
            cb = fig.colorbar(plt.cm.ScalarMappable(plt.Normalize(m.min(), m.max()), RAMP), cax=fig.add_axes([x / 16 + .012, 1 - 2.55 / 12.6, 2.6 / 16, .16 / 12.6]), orientation="horizontal", ticks=[40, 45, 50, 55])
            cb.outline.set_visible(False)
            cb.ax.set_xticklabels(["40%", "45%", "50%", "55%"], fontsize=10)
            la.text(0, .5, "Difference from the AHP weights", fontsize=10.5, color=INK2, transform=la.transAxes)
    save(fig, "d2_fig2_ward_maps")


def d2_fig3_ahp_vs_shap():
    c = tab("d2_ahp_vs_shap.csv")
    a, e = c.iloc[0], c.iloc[1]
    fig = frame(11, 6.4, "The criterion with the biggest weight has little say in the result",
                f"{a.criterion} holds {100 * a.ahp_weight:.0f}% of the AHP weight but only {100 * a.exact_shapley_share:.0f}% of the influence on scores, because over half\nof the city's cells share the same value. Walking burden does most of the sorting.",
                "Influence is the exact Shapley share of each criterion. A machine-learning estimate (XGBoost + SHAP) is shown for comparison.")
    ax = axes_at(fig, 2.25, 1.2, .7, 2.1)
    for i, r in enumerate(c.itertuples()):
        x0, x1 = 100 * r.ahp_weight, 100 * r.exact_shapley_share
        ax.plot([x0, x1], [i, i], color="#d9d9d9", lw=5, zorder=1)
        ax.plot(100 * r.xgb_interventional_share, i, marker="|", ms=17, mew=2.2, color=INK2, zorder=2)
        ax.scatter([x0], [i], s=170, color="#8a8a8a", edgecolor="white", lw=2, zorder=3)
        ax.scatter([x1], [i], s=170, color=BLUE, edgecolor="white", lw=2, zorder=4)
        for v, o, b in ((x0, x1, False), (x1, x0, True)):
            ax.annotate(f"{v:.0f}%", (v, i), xytext=(12 if v > o else -12, 0), textcoords="offset points", ha="left" if v > o else "right", va="center", fontsize=11.5, color=INK if b else INK2, fontweight="semibold" if b else "normal", bbox=HALO, zorder=1)
    ax.set(ylim=(3.6, -.6), xlim=(0, 64), xticks=range(0, 61, 20))
    ax.set_xticklabels(["0", "20%", "40%", "60%"])
    ax.set_yticks(range(4), c.criterion, fontsize=12, color=INK)
    plain(ax, "x")
    ax.spines["left"].set_visible(False)
    lg = keys(ax, [("#8a8a8a", "AHP weight", "o"), (BLUE, "Actual influence", "o"), (INK2, "Machine-learning estimate", "o")], loc="lower left", bbox_to_anchor=(-.21, 1.04), ncol=3, columnspacing=1.8)
    last = lg.get_lines()[2]
    last.set(marker="|", markersize=13, markeredgecolor=INK2, markeredgewidth=2.2)
    save(fig, "d2_fig3_ahp_vs_shap")


# ---------- 3. time of day (pilot) ----------
def d3_fig1_access_by_time():
    s = js("d3_summary.json")
    fig = frame(11, 6.9, "Midday looks weakest, but that rests on assumed opening hours",
                f"Residents within 15 minutes of an open third place on a weekday. Hours are recorded for only {s['hours_known']} of {s['spaces']} places,\nso the true value could lie anywhere inside each bar.",
                "Assumed hours follow a typical pattern for each type of place. No assumed value is given after 21:00, where every assumed pattern has ended.", pilot=True)
    ax = axes_at(fig, .95, 1.25, .6, 2.1)
    for name, v in s["weekday_residents"].items():
        a, b = (int(t) for t in name.split()[1].split("-"))
        ax.add_patch(Rectangle((a + .06, v["lower"] / 1e6), b - a - .12, (v["upper"] - v["lower"]) / 1e6, color="#b6d5f8", lw=0, zorder=2))
        ax.text((a + b) / 2, 4.12, name.split()[0], ha="center", fontsize=11, color=INK, fontweight="semibold")
        if v["central"] == v["central"]:
            ax.plot([a + .06, b - .06], [v["central"] / 1e6] * 2, color="#1757ac", lw=4, solid_capstyle="butt", zorder=3)
            ax.text((a + b) / 2, v["central"] / 1e6 - .1, f"{v['central'] / 1e6:.1f}M", ha="center", va="top", fontsize=11.5, color=INK, fontweight="semibold", zorder=4)
    top = s["residents_any_time"] / 1e6
    ax.axhline(top, color=INK2, lw=1.5, ls=(0, (6, 4)), zorder=1)
    ax.set(xlim=(5.7, 23.2), ylim=(0, 4.4), yticks=range(5), xticks=[6, 8, 11, 12, 15, 16, 19, 21, 23])
    ax.set_xticklabels([f"{h:02d}:00" for h in (6, 8, 11, 12, 15, 16, 19, 21, 23)], fontsize=10)
    ax.set_yticklabels(["0", "1M", "2M", "3M", "4M"])
    plain(ax)
    lg = keys(ax, [("#b6d5f8", "Range the recorded hours allow", "s"), ("#1757ac", "With assumed hours", "-"), (INK2, f"Submitted map, all places always open ({top:.1f}M)", "--")], loc="lower left", bbox_to_anchor=(0, 1.02), ncol=3, columnspacing=1.8)
    lg.get_lines()[1].set_linewidth(4)
    save(fig, "d3_fig1_access_by_time")


def d3_fig2_off_hours_deserts():
    g, s, (wards, bound) = layer("d3_temporal_access.gpkg"), js("d3_summary.json"), places()
    fig = frame(12.6, 13, "Who loses access when places close",
                f"At least {s['midday_loss_certain']:,.0f} residents lose access at midday and {s['night_loss_certain']:,.0f} at night, even if every place\nwith unknown hours is open. This takes the hours recorded in OpenStreetMap as correct.",
                f"Opening hours are recorded for {s['hours_known']} of {s['spaces']} places. Amber areas depend on assumed hours and are not a finding.", pilot=True)
    look = (("#dededb", "No third place at any hour"), ("#9dc8f7", "Keeps access"), ("#f2a600", "Loses access if assumed hours are right"), ("#b3261e", "Loses access for certain"))
    for i, (tag, title) in enumerate((("midday", "Weekday midday, 12:00 to 15:00"), ("night", "Weekday night, 19:00 to 21:00"))):
        x = .45 + 6.0 * i
        ax = fig.add_axes([x / 12.6, .95 / 13, 5.75 / 12.6, 9.6 / 13])
        base(ax, wards, bound, scale=i == 0, sea=False)
        cells(ax, g[~g.any_hours], look[0][0])
        cells(ax, g[g[f"{tag}_central"]], look[1][0])
        cells(ax, g[g[f"{tag}_desert_central"]], look[2][0])
        cells(ax, g[g[f"{tag}_desert_certain"]], look[3][0], 1.5)
        ward_lines(ax, wards, lw=.5)
        fig.text(x / 12.6, 1 - 2.5 / 13, title, fontsize=13, fontweight="semibold", color=INK, va="top")
    la = axes_at(fig, .5, 10.85, .5, 1.72)
    la.set_axis_off()
    keys(la, [(c, t, "s") for c, t in look], loc="center left", ncol=4, columnspacing=1.6)
    save(fig, "d3_fig2_off_hours_deserts")


# ---------- overview for the README and the GitHub social preview (1280 x 640) ----------
def overview():
    p, d, (wards, bound), s, r = layer("d1_candidate_sites_ranked.gpkg"), core.load_demand(), places(), js("d1_summary.json"), js("d2_summary.json")
    fig = plt.figure(figsize=(12.8, 6.4))
    t = lambda x, y, txt, **k: fig.text(x / 12.8, y / 6.4, txt, **{**dict(color=INK, va="baseline"), **k})  # noqa: E731
    t(.55, 5.45, "GeoVision", fontsize=34, fontweight="bold")
    t(.55, 4.98, "Chennai's missing third places, and where to add them", fontsize=15.5, color=INK2)
    for y, big, small in ((3.85, f"{d.pop_cal[d.sfca_15 == 0].sum() / 1e6:.1f} million", "residents have no library, playground, market or similar\nplace within a 15-minute walk"),
                          (2.55, f"{s['by_k']['10']['opt_population']:,.0f}", f"of them gain one from just ten well-chosen sites,\n{s['by_k']['10']['opt_population'] / s['by_k']['10']['random_mean']:.1f}× as many as ten sites picked at random"),
                          (1.25, f"{r['baseline_top39_status']['Robust priority']} of 39", f"priority wards stay a priority in at least 95% of\n{r['draws']:,} alternative weightings")):
        t(.55, y, big, fontsize=27, fontweight="semibold", color="#1757ac")
        t(.57, y - .17, small, fontsize=12, va="top", linespacing=1.4)
    x = {core.VH: "#0e3d7e", "High Priority": "#2370cd", "Moderate Priority": "#6aabf1", "Low Priority": "#b6d5f8", "Very Low Priority / Well Served": "#e6eef7"}
    a1, a2 = fig.add_axes([6.35 / 12.8, .3 / 6.4, 3.0 / 12.8, 5.35 / 6.4]), fig.add_axes([9.55 / 12.8, .3 / 6.4, 3.0 / 12.8, 5.35 / 6.4])
    base(a1, wards, bound, scale=False, sea=False)
    for k, c in x.items():
        cells(a1, d[d.priority_class == k], c)
    siting_map(a2, p, d, wards, bound, size=105, fs=7.5, patches=False, scale=False, sea=False)
    t(6.4, 5.85, "Need: darker is worse", fontsize=12, fontweight="semibold")
    t(9.6, 5.85, "First ten sites to build", fontsize=12, fontweight="semibold")
    t(.57, .2, "Sites are open land mapped in OpenStreetMap and have not been visited. Data: OpenStreetMap contributors, WorldPop.", fontsize=8, color=INK2)
    fig.savefig(os.path.join(core.FIGS, "overview.png"), dpi=200, facecolor="white")
    plt.close(fig)
    print("saved overview")


ALL = [overview, d1_fig1_coverage_by_budget, d1_fig2_equity_frontier, d1_fig3_build_order_map, d2_fig1_rank_stability, d2_fig2_ward_maps, d2_fig3_ahp_vs_shap, d3_fig1_access_by_time, d3_fig2_off_hours_deserts]

if __name__ == "__main__":
    for fn in ALL:
        if len(sys.argv) < 2 or any(fn.__name__.startswith(a) for a in sys.argv[1:]):
            fn()
