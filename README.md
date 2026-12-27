# GeoVision: Chennai's missing third places

![Overview: need by area, and the first ten sites to build](outputs/figures/overview.png)

Libraries, playgrounds, markets, temple courtyards and community centres are everyday "third places", the public spots people use outside home and work. This project measures who in Greater Chennai can walk to one, tests how far that ranking can be trusted, and works out where new ones would help the most people.

It extends Team GeoVision's entry to the IIT Bombay FOSSEE Geospatial Mapathon 2026.

## Main results

| Question | Answer |
|---|---|
| Who is missing out? | About 3.29 million of 7.1 million residents have no third place within a 15-minute walk |
| Where should new ones go? | The best ten sites would reach **167,542** residents, 2.2 times the average for ten sites picked at random |
| Does the ranking depend on the weights? | 37 of the 39 top-priority wards stay a priority in at least 95% of 10,000 alternative weightings |
| What drives the ranking? | Walking distance has 57% of the influence. Access deficit has the largest weight (53%) but 8% of the influence |
| Does time of day matter? | **Pilot only.** Opening hours are known for 66 of 385 places |

Methods, tables and checks are in [REPORT.md](REPORT.md).

### Where to build first

![Map of the first ten sites in build order](outputs/figures/d1_fig3_build_order_map.png)

![Residents reached by number of sites](outputs/figures/d1_fig1_coverage_by_budget.png)

Picking the ten sites that each serve the most people alone would reach 21% fewer residents, because several of them serve the same streets. Adding the best next site one at a time gives the same result as the exact model here, so the build order loses nothing.

### How stable the priorities are

![Range of ward ranks under alternative weights](outputs/figures/d2_fig1_rank_stability.png)

![AHP weight against actual influence](outputs/figures/d2_fig3_ahp_vs_shap.png)

<details>
<summary>More figures</summary>

![Ward maps](outputs/figures/d2_fig2_ward_maps.png)
![Equity trade-off](outputs/figures/d1_fig2_equity_frontier.png)
![Access by time of day (pilot)](outputs/figures/d3_fig1_access_by_time.png)
![Who loses access when places close (pilot)](outputs/figures/d3_fig2_off_hours_deserts.png)

</details>

## Read this before using the results

- **The candidate sites are open land mapped in OpenStreetMap**: grass, scrub and vacant land. 93 were found and 37 remained. 47 were mostly restricted land, chiefly airport grass, and 9 had no usable ground on satellite images. OpenStreetMap is incomplete, so good sites may be missing.
- **Nobody has visited the sites**, and ownership has not been checked. Four of the first ten look doubtful on satellite images, including the first (S045). Without any doubtful site, the best ten would reach 121,466 residents. See [sites to visit](docs/sites_to_visit.md).
- **The time-of-day part is a pilot.** Most of its numbers rest on assumed opening hours.
- "Reached" means a site within 1,200 m along the street network. It says nothing about size, quality or crowding.
- Each method used here is established. What is and is not new is set out in [related work](docs/related_work.md).

## Data and architecture

| Source | What it provides | Used for |
|---|---|---|
| [WorldPop](https://www.worldpop.org/) 2025, 100 m constrained (R2025A v1) | 48,269 populated cells | Where people live. Scaled to 7.1 million residents |
| [OpenStreetMap](https://www.openstreetmap.org/copyright) | Streets, public spaces, ward and city boundaries, land use | Walking distances, the 385 places (2 were added by hand), ward results, candidate sites and their ground check |
| Visual check | What each site looks like on satellite images | Dropping sites that are not open ground |

```mermaid
flowchart TD
    WP["WorldPop 2025<br/>population"] --> CELLS["48,269 population cells"]
    OSM["OpenStreetMap<br/>streets and places"] --> NET["Street network and 385 places"]
    OSM --> SITES["93 open land sites"]
    CELLS --> ACC["Walking access (2SFCA)"]
    NET --> ACC
    ACC --> IDX["Deprivation index (AHP)"]
    IDX --> ROB["Robustness test"]
    ACC --> TIME["Opening-hours pilot"]
    CHECK["Restricted land rule<br/>and satellite check"] --> KEPT["37 sites kept"]
    SITES --> KEPT
    KEPT --> SITING["Best sites to build"]
    IDX --> SITING
```

The Mapathon entry used a different set of candidate sites, taken from another land cover source. They are not used or included here. Licences and file details are in [data/README.md](data/README.md).

## Method

1. **Access.** Walking distance along 552,924 street-network edges from 48,269 population cells to 385 places, then a two-step floating catchment (2SFCA) score.
2. **Deprivation index.** Access deficit, walking burden, population pressure and diversity deficit, combined with Analytic Hierarchy Process (AHP) weights.
3. **Siting.** A maximal covering location model, solved exactly for 1 to 20 sites, with and without extra weight for the most deprived residents.
4. **Robustness.** 10,000 random weightings that pass the AHP consistency test, plus exact Shapley shares of influence.
5. **Time of day (pilot).** The same access score limited to places that are open, given as a lower and an upper bound.

## Run it

Needs Python 3.14 (the versions in `requirements.txt` were tested with 3.14.3).

```bash
python -m venv .venv
.venv\Scripts\activate        # macOS or Linux: source .venv/bin/activate
pip install -r requirements.txt
python scripts/run_all.py
```

The full run takes three to five minutes on a 12-thread laptop and needs no data downloads. To redraw only the figures, run `python scripts/07_figures.py`.

| Script | What it does |
|---|---|
| `00_fix_category_typo.py` | Merges a misspelt category and recomputes the index |
| `01_candidate_sites.py` | Picks the candidate sites from open land in OpenStreetMap |
| `01b_ground_check.py` | Measures how much of each site is water, port, rail or protected land |
| `02_mclp_siting.py` | Siting model, build order, equity trade-off, sensitivity |
| `02b_ground_check_sheet.py` | Writes `ground_check.html`, a satellite view of every site |
| `03_robustness_shap.py` | Alternative weights and what drives the score |
| `04_temporal_2sfca.py` | Opening-hours pilot |
| `05_verify.py` | Recomputes the results a second way and checks them |
| `06_report.py` | Writes `REPORT.md` |
| `07_figures.py` | Draws every figure |

## What is in this repository

| Folder | Contents |
|---|---|
| `data/` | Input layers (GeoPackage, EPSG:32644). Sources and licences are in [data/README.md](data/README.md) |
| `scripts/` | The analysis |
| `outputs/` | Figures, result tables, map layers and the check results |
| `docs/` | Related work, sites to visit and the processing log of the original entry |

## Licence

Code: [MIT](LICENSE). Data and map layers have their own terms, listed in [data/README.md](data/README.md).

## Credits

Hasini Kanneganti, Team GeoVision. Data: © OpenStreetMap contributors, WorldPop. To cite this work, see [CITATION.cff](CITATION.cff).
