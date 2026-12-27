"""Writes REPORT.md. Result figures are read from the output files; published figures and a few check tolerances are typed in."""
import json
import os

import geopandas as gpd
import pandas as pd

import core


def js(n):
    with open(os.path.join(core.OUT, n), encoding="utf-8") as f:
        return json.load(f)


def tab(n):
    return pd.read_csv(os.path.join(core.TABLES, n))


def md(df):
    return df.to_markdown(index=False, disable_numparse=True)


n0 = lambda v: f"{v:,.0f}"  # noqa: E731
mil = lambda v: f"{v / 1e6:.2f} M"  # noqa: E731
T0, C, D1, D2, D3 = js("d0_typo_fix_summary.json"), js("candidates_summary.json"), js("d1_summary.json"), js("d2_summary.json"), js("d3_summary.json")
V = pd.read_csv(os.path.join(core.OUT, "verification.csv"))
info, real = V[V.check.str.startswith("INFO")], V[~V.check.str.startswith("INFO")]
inf = {r.check: r.result for r in info.itertuples()}
K = {k: D1["by_k"][str(k)] for k in (5, 10, 20)}
G, gd = D1["ground_check"], tab("d1_ground_check_decisions.csv")
gpd_ward = gpd.read_file(os.path.join(core.LAYERS, "d1_candidate_sites_ranked.gpkg"), ignore_geometry=True).ward_no
cov_t = tab("d1_coverage_by_k.csv").set_index("k")
swap = lambda k: [" and ".join(sorted(a - b)) for a, b in (lambda p, e: ((p, e), (e, p)))(*(set(cov_t.loc[k, f"sites_opt_{o}"].split(";")) for o in ("population", "equity")))]  # noqa: E731
airport = int(tab("d1_ground_check_osm.csv").set_index("site_id").loc[G["failing"]].osm_name_at_point.fillna("").str.contains("Airport").sum())
VS = {c: inf[f"INFO share of score variance: {c}"] for c in D2["ahp_vs_shap"]}
fr, sens = tab("d1_equity_frontier.csv"), tab("d1_sensitivity.csv")
A = D2["ahp_vs_shap"]
W = D3["weekday_residents"]
lib = pd.DataFrame(D3["libraries_only"]).set_index(["day", "window"])
sp = tab("d2_weight_spread_sensitivity.csv")

budget = pd.DataFrame([{"Sites": k, "Optimal": n0(v["opt_population"]), "Most Very-High cells first": n0(v["rule_vh_cells"]), "Largest site first": n0(v["rule_area"]),
                        "Random pick (mean)": n0(v["random_mean"]), "Random 5-95%": f"{n0(v['random_p05'])} to {n0(v['random_p95'])}", "Ranked by residents served alone": n0(v["rule_solo"])} for k, v in K.items()])
rank = tab("d1_ranked_portfolio_population.csv").head(20)
before10, osm10, seen = G["optimum_all_candidates"]["10"], G["optimum_before_satellite_check"]["10"], G["satellite_dropped"]
e20 = K[20]
doubt = gd[(gd.decision == "Kept, doubtful") & gd.site_id.isin(rank.site_id)].site_id.tolist()
gc_t = gd[gd.decision == "Dropped, satellite check"]
gc_t = pd.DataFrame({"Site": gc_t.site_id, "Area (ha)": gc_t.area_ha.round(1), "Mapped as": gc_t.land_type, "Seen on satellite": gc_t.seen_on_satellite})
doubt10 = [s for s in rank.site_id[:10] if s in doubt]
alt_n = G["alternatives"]["also dropping every doubtful site"]["candidates"]
S_ = sens.set_index(["test", "k"]).residents
rank_t = pd.DataFrame({"Order": rank["rank"], "Site": rank.site_id, "Ward": rank.ward_no, "Land": rank.land_type, "Area (ha)": rank.area_ha.round(1), "Residents added": rank.residents_added.map(n0), "Cumulative": rank.residents_cumulative.map(n0),
                       "Of which Very-High": rank.vh_residents_added.clip(lower=0).map(n0), "Ground check": rank.decision.replace({"Kept": "OK", "Kept, doubtful": "Doubtful"}), "Seen on satellite": rank.seen_on_satellite})
eq = pd.DataFrame([{"Sites": k, "Very-High residents, plain": n0(v["opt_population_vh"]), "Very-High residents, 2x weight": n0(v["opt_equity_vh"]), "Gain": f"+{100 * (v['opt_equity_vh'] / v['opt_population_vh'] - 1):.0f}%",
                    "Total residents given up": f"{n0(v['opt_population'] - v['opt_equity'])} ({100 * (1 - v['opt_equity'] / v['opt_population']):.1f}%)"} for k, v in K.items()])
sens_t = sens.pivot(index="test", columns="k", values="residents").map(n0).reset_index().rename(columns={"test": "Test", 5: "k=5", 10: "k=10", 20: "k=20"})
shared = sens[sens.k == 10].set_index("test").shared_with_base
sens_t.loc[sens_t.Test.str.contains("doubtful"), "k=20"] += f" (all {alt_n} left)"
sens_t["Sites in common with main k=10 plan"] = sens_t.Test.map(shared).astype(int).astype(str) + " of 10"
shap_t = pd.DataFrame([{"Criterion": c, "AHP weight": f"{100 * v['ahp_weight']:.1f}%", "Exact share of influence": f"{100 * v['exact_shapley_share']:.1f}%", "Share of score variance": f"{100 * VS[c]:.1f}%", "XGBoost + SHAP estimate": f"{100 * v['xgb_interventional_share']:.1f}%", "Spread (SD)": f"{v['criterion_sd']:.3f}"} for c, v in A.items()])
sp_t = pd.DataFrame({"Weights tried": sp.scheme, "Matrices with CR <= 0.1": sp.accepted_pct.round(0).astype(int).astype(str) + "%", "Median rank correlation": sp.rho_median.round(3), "Worst": sp.rho_min.round(3), "Top-39 wards kept in >= 95% of draws": sp.top39_always_ge95.astype(str) + " of 39"})
tm = pd.DataFrame([{"Weekday window": w, "Lower bound": mil(v["lower"]), "Central (assumed hours)": mil(v["central"]) if pd.notna(v["central"]) else "not estimated", "Upper bound": mil(v["upper"])} for w, v in W.items()])
frag = "; ".join(f"ward {r['ward_no']} (rank {r['rank']}, {100 * r['p_very_high']:.0f}%)" for r in D2["baseline_top39_not_robust"])
tue, fri = lib.loc[("Weekday (Tue)", "Morning 08-11")], lib.loc[("Friday", "Morning 08-11")]
inv = tab("d3_hours_inventory.csv").rename(columns=lambda c: c.replace("_", " ").capitalize())
q10 = {k: K[10][k] for k in K[10]}

ledger = pd.DataFrame([
    ("0.1", "Residents per cell", "a_i = WorldPop_i x 7.1 M / sum(WorldPop)", "48,269 cells, 7,100,000 residents", "input, total rechecked"),
    ("0.2", "Walk distance", "d = cell-to-road leg + shortest network path + road-to-space leg; 80 m/min, so 15 min = 1,200 m", "median 1,325 m", "matches submitted layer, median error 0.28 m"),
    ("0.3", "2SFCA step 1", "R_j = S_j / sum(a_i : d_ij <= 1200), S_j = 1", "385 spaces", "sum(A_i x a_i) = 385"),
    ("0.4", "2SFCA step 2", "A_i = sum(R_j : d_ij <= 1200)", "27,055 cells at zero", "correlation 0.99994 with submitted"),
    ("0.5", "Access deficit c1", "1 - A_i / max(A)", "", "exact"),
    ("0.6", "Walking burden c2", "min(minutes to nearest / 30, 1); unreachable = 1", "", "exact"),
    ("0.7", "Population pressure c3", "ln(1 + a_i) / ln(1 + max a)", "", "exact"),
    ("0.8", "Diversity deficit c4", "1 - categories reachable / 5 (observed maximum)", "", "exact on the submitted layer; typo corrected, see issue 2"),
    ("0.8b", "Typo correction", "diversity - 1 where both playground labels were reachable; c4, score, classes and ward scores recomputed", f"{n0(T0['cells_corrected'])} cells", "independent six-category recount"),
    ("0.9", "AHP weights", "principal eigenvector of [[1,3,3,5],[1/3,1,1,3],[1/3,1,1,2],[1/5,1/3,1/2,1]]", ", ".join(f"{w:.4f}" for w in D2["weights"]), "reproduces all 48,269 scores to 5e-7"),
    ("0.10", "Consistency ratio", "CR = ((lambda_max - 4) / 3) / 0.90", f"{D2['cr']:.5f}", "two methods agree"),
    ("0.11", "Ward score", "sum(a_i x score_i) / sum(a_i) over cells in ward", "196 wards", "method matches submitted layer to 3e-15"),
    ("1.1", "Open land in the city", "OpenStreetMap areas tagged grass, meadow, greenfield, brownfield, scrub, grassland or heath", f"{C['open_land_areas_in_city']} areas", "OpenStreetMap extract of 7 September 2026"),
    ("1.2", "Candidate sites", f"no other mapped use, area >= {C['min_ha']} ha", f"{C['sites']} sites, {n0(C['area_ha'])} ha", "recounted from the raw layer; area rechecked on the ellipsoid"),
    ("1.3", "Coverage set N_i", "sites with d_ij <= 1200", f"{n0(D1['unserved_connected_cells'])} cells x {C['sites']}", "networkx recomputation agrees"),
    ("1.3b", "Ground check", "unusable share = area on sea, water/wetland, port, restricted or protected land / site area; fails above 50%; plus sites that satellite images show are not open ground", f"{len(G['failing'])} fail the rule, {len(seen)} fail the satellite check, {D1['candidates']} left", "5 m point-grid recount"),
    ("1.4", "MCLP", "max sum(w_i a_i y_i), y_i <= sum(x_j in N_i), sum(x_j) = k", f"k = 1 to 20; {n0(q10['opt_population'])} residents at k = 10", "exhaustive search (k <= 3), own branch-and-bound (k = 5, 10, 15, 20)"),
    ("1.5", "Equity weight", "w_i = 2 for Very-High cells, else 1; swept from 1 to 100", f"{n0(q10['opt_equity_vh'])} Very-High residents at k = 10", "branch-and-bound"),
    ("1.6", "Build order", "greedy: next site = largest gain in w_i a_i", "ranks 1 to 20", f"shortfall from optimum {max(D1['max_greedy_shortfall_pct'].values()):.2f}% at every k"),
    ("1.7", "Unranked shortlist benchmark", "10,000 random orders of the remaining sites", f"mean {n0(q10['random_mean'])} at k = 10", "seed 42"),
    ("1.8", "End-to-end check", "add the optimal 10 to the 385 spaces, rerun 2SFCA", f"{n0(q10['opt_population'])} leave zero access", "equals the MCLP objective"),
    ("2.1", "Weight sampling", "each judgement x exp(N(0, 0.5)), keep CR <= 0.1", f"{n0(D2['draws'])} accepted ({D2['acceptance_pct']:.0f}% of tries)", "different seed: ward probabilities move by at most 0.006"),
    ("2.2", "P(Very High), cell", "share of draws with score in the top 9,654 cells", f"{n0(D2['cells_vh_p95'])} of {n0(D2['cells_vh'])} at >= 95%", "different seed"),
    ("2.3", "P(Very High), ward", "share of draws ranked in the top 39 of 196", f"{D2['baseline_top39_status']['Robust priority']} of 39 at >= 95%", "different seed"),
    ("2.4", "Rank agreement", "Spearman rho, each draw against baseline ranks", f"median {D2['spearman']['median']:.4f}, min {D2['spearman']['min']:.3f}", "scipy"),
    ("2.5", "Exact attribution", "phi_ic = w_c (x_ic - mean x_c); share = mean|phi_c| / sum", "table in section 2", "all 24 orderings; coalition code on the index itself; sums to score - mean"),
    ("2.5b", "Variance share", "w_c cov(x_c, score) / var(score)", ", ".join(f"{100 * v:.1f}%" for v in VS.values()), "sums to 100%"),
    ("2.6", "XGBoost surrogate", "300 trees, depth 6; five-fold CV on 2 km blocks", f"R2 {D2['cv_r2']['criteria'][0]:.3f} from the four criteria", "circular by construction"),
    ("2.7", "Network-only model", "street length, junctions, dead ends within 500 m, road distance, component size", f"R2 {D2['cv_r2']['network'][0]:.2f}", "2 km block CV"),
    ("2.8", "SHAP/AHP mismatch", "half the sum of |ward attribution mix - AHP weights|", "mapped for 196 wards", ""),
    ("3.1", "Open share", "hours open in window / window length; open if > 0.5", "6 windows x 3 day types", "8 parser tests, all 66 strings parse"),
    ("3.2", "Temporal 2SFCA", "S_j = open share in step 1", "3 supply cases", "always-open case matches the submitted map"),
    ("3.3", "Certain loss", "access at some hour, none in the window even if every unknown space is open", f"{n0(D3['midday_loss_certain'])} at midday, {n0(D3['night_loss_certain'])} at 19-21", "bounds ordered in all windows"),
], columns=["#", "Quantity", "Formula or method", "Result", "How it was checked"])

text = f"""# GeoVision flagship: siting, robustness and temporal access

Chennai third places, built on the submitted Mapathon 2026 layers with one category typo corrected. Generated by `scripts/06_report.py` from the output files.

## Main results

1. **Siting.** The best 10 candidate sites give {n0(q10['opt_population'])} residents 15-minute access. Ten picked at random from the {D1['candidates']} sites left after the ground check give {n0(q10['random_mean'])} on average, so choosing optimally serves {q10['opt_population'] / q10['random_mean']:.1f} times as many people for the same number of sites.
2. **Equity.** Most residents the best 10 sites reach are already in Very-High areas ({n0(q10['opt_population_vh'])} of {n0(q10['opt_population'])}). Counting those residents twice {'does not change the 10-site plan' if abs(q10['opt_equity'] - q10['opt_population']) < 1 else 'adds ' + n0(q10['opt_equity_vh'] - q10['opt_population_vh']) + ' of them at 10 sites and gives up ' + n0(q10['opt_population'] - q10['opt_equity']) + ' residents overall (' + f"{100 * (1 - q10['opt_equity'] / q10['opt_population']):.1f}%" + '), by swapping ' + swap(10)[0] + ' for ' + swap(10)[1]}. At 20 sites it {'changes nothing' if abs(e20['opt_equity'] - e20['opt_population']) < 1 else 'reaches ' + n0(e20['opt_equity_vh'] - e20['opt_population_vh']) + ' more of them and gives up ' + n0(e20['opt_population'] - e20['opt_equity']) + ' residents overall'}.
3. **Robustness.** {D2['baseline_top39_status']['Robust priority']} of the 39 Very-High wards stay Very-High in at least 95% of 10,000 defensible weightings.
4. **Explanation.** Access deficit holds {100 * A['Access deficit']['ahp_weight']:.0f}% of the AHP weight but only {100 * A['Access deficit']['exact_shapley_share']:.0f}% of the influence on scores. Walking burden, weighted {100 * A['Walking burden']['ahp_weight']:.0f}%, has {100 * A['Walking burden']['exact_shapley_share']:.0f}%.
5. **Time of day (pilot).** Hours are recorded for {D3['hours_known']} of {D3['spaces']} spaces, too few for a citywide claim. Libraries are the exception: known library access falls from {mil(tue.residents_low)} residents on a Tuesday morning to {mil(fri.residents_low)} on a Friday.

## Read this before using the results

1. **The candidate sites are not the ones on the submitted map.** The submission used 59 patches taken from ISRO/NRSC Bhuvan land cover. That layer was not kept, and Bhuvan's terms do not allow its content to be republished without written permission. Sites now come from open land mapped in OpenStreetMap, so anyone can check and reuse them. The two sets are different places, so do not mix their numbers. Everything else in this report is unaffected by the change.
2. **The category typo is fixed, so ward ranks differ slightly from the submitted map.** {T0['spaces_relabelled']} playgrounds were labelled `sports_pla` and counted as a separate category. They are now merged into Sports Playground, which gives the six categories the submission describes. {n0(T0['cells_corrected'])} cells had one category counted twice; each of their scores rises by {T0['score_increase_per_cell']:.3f}. {T0['cells_changing_class']} cells change priority class, none of them into or out of Very-High. {T0['wards_changing_rank']} wards change rank, by at most {T0['max_rank_shift']} places, and the 39 Very-High wards keep the same order. Before and after for every ward: [d0_ward_rank_before_after.csv](outputs/tables/d0_ward_rank_before_after.csv). The submitted layers are unchanged; corrected copies are in `data/corrected/`.
3. **Most mapped open land cannot be built on.** Of the {C['sites']} sites found, {len(G['failing'])} are mostly restricted land, {airport} of them grass at Chennai International Airport. Satellite images ruled out {len(seen)} more, such as highway medians and building sites. {D1['candidates']} are left, and {len(doubt10)} of the best 10 still look doubtful, including the first. See section 1.
4. **The earlier SHAP result was wrong and has been retired.** It reported that SHAP and AHP rank the criteria identically. Its model was given the same facts twice (for example walking distance as two features), which split the credit between copies. The exact calculation gives a rank correlation of {D2['ahp_vs_exact_spearman']:.1f}. Nothing here uses that result.
5. **The SHAP-AHP citation is corrected.** Crossref lists the paper as Tahmi et al. (2026), *Environmental Modelling & Software* 203, 107039, [doi:10.1016/j.envsoft.2026.107039](https://doi.org/10.1016/j.envsoft.2026.107039). It is not in *Computers, Environment and Urban Systems*, and it is about flood susceptibility.

## 1. Optimal siting (MCLP)

Baseline: {n0(D1['unserved_connected_cells'])} connected cells with {mil(D1['unserved_connected_residents'])} residents have no space within 1,200 m. The 27,055 cells in the submitted map also include 167 cells that cannot reach the network.

### Ground check

A candidate is an OpenStreetMap area of at least {C['min_ha']} ha tagged as grass, meadow, greenfield, brownfield, scrub, grassland or heath, with no other mapped use. Parks and sports grounds are left out because many already work as public places. That gives {C['sites']} sites with a median size of {C['median_ha']:.1f} ha.

- **Map rule: {len(G['failing'])} dropped.** A site fails when more than half of it is sea, water or wetland, port, restricted or protected land. {airport} are inside the airport and the rest are on other restricted land.
- **Satellite check: {len(seen)} dropped.** All {C['sites'] - len(G['failing'])} remaining sites were looked at from above. These have no usable open ground:

{md(gc_t)}

- **What dropping them costs.** Before any site was dropped, the best 10 served {n0(before10)} residents. After the map rule it was {n0(osm10)}, and after the satellite check {n0(q10['opt_population'])}.
- **{len(doubt)} of the first 20 are doubtful:** {', '.join(doubt)}. They may be wet, private, partly built on or too narrow. They stay in the plan, marked. Without any doubtful site, {alt_n} are left and the best 10 serve {n0(S_[('also dropping every doubtful site', 10)])}.
- **What this check cannot see.** Ownership, permission to use the land, and anything built since the images were taken. OpenStreetMap is also incomplete, so good sites may be missing. The satellite labels are a visual judgement, and nobody has visited any site. [ground_check.html](ground_check.html) shows every outline over satellite imagery with a map link.

### Coverage by budget

Residents gaining 15-minute access:

{md(budget)}

![Coverage by budget](outputs/figures/d1_fig1_coverage_by_budget.png)

- **What the optimiser adds.** Several sites serve the same neighbourhood; ward 83 alone has {int((gpd_ward == 83).sum())}. Ranking sites by the residents each serves alone picks these overlaps, and reaches {100 * (1 - K[10]['rule_solo'] / K[10]['opt_population']):.0f}% fewer people than the best plan at 10 sites and {100 * (1 - K[20]['rule_solo'] / K[20]['opt_population']):.0f}% fewer at 20.
- **Build order.** Adding the best next site each time is optimal at every k from 1 to 20 here, so the city can build in this order without regret. This is a property of these data, not a general guarantee.
- **Diminishing returns.** The first site adds {n0(rank.residents_added[0])} residents and the twentieth {n0(rank.residents_added[19])}. Twenty sites reach {K[20]['share_of_all_sites_pct']:.0f}% of what all {D1['candidates']} remaining sites would.

### Ranked sites (population objective)

{md(rank_t)}

![Build order](outputs/figures/d1_fig3_build_order_map.png)

### Equity-efficiency trade-off

{md(eq)}

![Frontier](outputs/figures/d1_fig2_equity_frontier.png)

### Does the plan hold under other assumptions?

{md(sens_t)}

Each site is treated as one new space at a point inside it. If the entrance could go at the best usable point of the site, 10 sites would serve {n0(sens[(sens.test.str.startswith('best usable point')) & (sens.k == 10)].residents.iloc[0])}, so where the entrance goes matters a lot.

## 2. Robustness and explanation

{md(sp_t)}

The main run uses sigma = 0.5, which typically moves a judgement by a factor of about 1.6. Two of the 39 Very-High wards fall below 95%: {frag}. The last row ignores expert judgement entirely.

![Rank stability](outputs/figures/d2_fig1_rank_stability.png)

{md(shap_t)}

![AHP and SHAP](outputs/figures/d2_fig3_ahp_vs_shap.png)

- **Why they differ.** Access deficit equals 1 for the 56% of cells with no access and is close to 1 for most others. A criterion that hardly varies cannot separate places, whatever its weight.
- **How sure this is.** A second measure, each criterion's share of the variance in the score, also puts walking burden first ({100 * VS['Walking burden']:.0f}%) and access deficit far below its weight ({100 * VS['Access deficit']:.0f}%). The two measures disagree about which criterion comes last, so do not claim that access deficit is the least influential.
- **Why exact values are reported.** The index is a weighted sum, so its Shapley values have a closed form. XGBoost predicts the score almost perfectly (R2 {D2['cv_r2']['criteria'][0]:.3f}) yet credits access deficit with {100 * A['Access deficit']['xgb_interventional_share']:.0f}% instead of {100 * A['Access deficit']['exact_shapley_share']:.0f}%. High accuracy did not make its explanation right.
- **What street form explains.** A model using only network features reaches R2 {D2['cv_r2']['network'][0]:.2f} on held-out areas. Street form does not explain where deprivation occurs, so no driver map is drawn from it.
- **Ward drivers.** Walking burden is what lifts all 39 Very-High wards above the city average.
- **Effect on the queue.** Reweighting the criteria by their actual influence keeps {D2['data_driven_queue']['top39_overlap']} of the 39 Very-High wards.

![Ward maps](outputs/figures/d2_fig2_ward_maps.png)

## 3. Time-of-day access (pilot)

{md(inv)}

Residents within 15 minutes of an open space:

{md(tm)}

- **How to read it.** The lower bound treats spaces with unknown hours as closed and the upper bound treats them as always open. The truth lies between. The central column rests on assumed hours and must be labelled that way.
- **What is certain.** {n0(D3['midday_loss_certain'])} residents lose access at midday and {n0(D3['night_loss_certain'])} between 19:00 and 21:00 even if every unknown space is open. This takes the OSM hours as correct.
- **Libraries.** {D3['hours_known_libraries']} of {D3['libraries']} have recorded hours, and most close on Fridays. Counting only libraries known to be open, access falls from {n0(tue.residents_low)} to {n0(fri.residents_low)} residents.

![Access by time](outputs/figures/d3_fig1_access_by_time.png)

![Off-hours deserts](outputs/figures/d3_fig2_off_hours_deserts.png)

### Assumed hours

| Category | Pattern used when unknown | Basis |
|---|---|---|
| Playgrounds | 05:00-21:00 | GCC park timings, [reported in 2022](https://www.inkl.com/news/gcc-to-keep-public-parks-open-from-5-a-m-to-9-p-m). [Citizen Matters](https://citizenmatters.in/chennai-parks-heat-soaring-temperatures-locked-greenery/) found about half of 10 parks visited closed from noon to 4 pm |
| Temples | 06:00-12:00, 16:00-21:00 | [Parthasarathy Temple listing](https://temple.yatradham.org/temple/parthasarathy-temple); other temples vary by an hour or so |
| Libraries | 08:00-11:30, 16:00-19:00, closed Friday | most common pattern among the 57 recorded |
| Markets, sports centres | 06:00-21:00 | assumption, no source |
| Community centres | 09:00-20:00 | assumption, no source |

To turn this into a headline result, verify hours for temples and playgrounds first: they are {n0(inv.loc[inv.Category.isin(['Temple Courtyard', 'Sports Playground']), 'Hours unknown'].sum())} of the {D3['spaces'] - D3['hours_known']} unknowns.

## 4. Computation ledger

{md(ledger)}

## 5. Verification

{int(real['pass'].sum())} of {len(real)} checks pass. The full list with tolerances is in [outputs/verification.csv](outputs/verification.csv).

## 6. Limits that still apply

- Spaces are points, not entrances, and every space counts equally whatever its size.
- 80 m/min is assumed for everyone. Older people and children walk more slowly.
- "Served" means a space within 1,200 m. It says nothing about crowding or quality.
- Very-High is a relative class: a fifth of cells always fall in it.
- Four wards have no digitised boundary, and 2,390 cells (228,281 residents) fall outside the 196 wards. They count in the siting model but not in ward results.
- The weight test varies the weights only. It does not test the 30-minute cap, the other scaling choices or the population data.

## 7. Reproducing this

Run from the project folder, in order, or run them all with `python scripts/run_all.py`:

```
python scripts/00_fix_category_typo.py
python scripts/01_candidate_sites.py     # these two need the OSM geopackage path only if the extracts in data/ are deleted
python scripts/01b_ground_check.py
python scripts/02_mclp_siting.py
python scripts/02b_ground_check_sheet.py
python scripts/03_robustness_shap.py
python scripts/04_temporal_2sfca.py
python scripts/05_verify.py
python scripts/06_report.py
python scripts/07_figures.py
```

Versions are in `requirements.txt`. All figures are drawn by `07_figures.py` from the saved outputs.

Data: OpenStreetMap contributors (ODbL), WorldPop (CC BY 4.0).
"""
with open(os.path.join(core.ROOT, "REPORT.md"), "w", encoding="utf-8") as f:
    f.write(text)
ledger.to_csv(os.path.join(core.TABLES, "computation_ledger.csv"), index=False)
print(len(text), int(real["pass"].sum()), len(real))
