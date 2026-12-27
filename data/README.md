# Data: sources and licences

The map layers are GeoPackages in EPSG:32644 (UTM zone 44N). The MIT licence in the main folder covers the code only, not this data.

| Source | Used for | Terms |
|---|---|---|
| [OpenStreetMap](https://www.openstreetmap.org/copyright) | Streets, public spaces, ward and city boundaries, coastline, land use, candidate sites | © OpenStreetMap contributors, [Open Database License (ODbL) 1.0](https://opendatacommons.org/licenses/odbl/1-0/) |
| [WorldPop](https://www.worldpop.org/) India 2025, 100 m constrained, release R2025A v1 (`ind_pop_2025_CN_100m_R2025A_v1`) | Residents per cell, scaled to 7.1 million for Greater Chennai | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |

Layers here that are built from OpenStreetMap, including the results in `outputs/layers/`, are shared under the ODbL. If you publish a database built from them, credit OpenStreetMap contributors and use the same licence.

## How the population data was used

`Chennai_WorldPop_2025_100m.tif` is the WorldPop raster clipped to Chennai. It has 48,359 cells holding 3,720,713 people. The 90 cells with nobody in them were left out, which gives the 48,269 cells used here. Every cell was then multiplied by 1.908 so that the total matches the 7.1 million residents assumed for Greater Chennai. The pattern of where people live is WorldPop's. The total is the project's own assumption, so all resident counts depend on it.

The raster is included for reference. The scripts start from the cell layers made from it in QGIS. Those earlier steps are recorded in [the processing log](../docs/submission_processing_log.txt).

## Files

| File | Contents |
|---|---|
| `Chennai_WorldPop_2025_100m.tif` | WorldPop 2025 population raster, clipped to Chennai (EPSG:4326) |
| `Chennai_Demand_AHP_FINAL_32644.gpkg` | 48,269 population cells with access, criteria, score and priority class, as submitted |
| `Chennai_Population_Demand_CONNECTED_SNAPPED_32644.gpkg` | The 48,102 cells that connect to the street network, moved onto it |
| `Chennai_Public_Spaces_SUPPLY_*.gpkg` | The 385 public spaces: original position (`ID`), snapped to the network (`SNAPPED`), used in the model (`MODEL_385`) |
| `Chennai_Walkable_Roads_NETWORK_32644.gpkg` | 67,040 walkable street links |
| `Chennai_Wards_GCC_32644.gpkg` | 196 ward boundaries |
| `Chennai_Ward_Underservice_Summary_32644.gpkg` | Ward scores, as submitted |
| `chennai_bound_32644.gpkg` | City boundary |
| `corrected/` | The same demand, supply and ward layers after the category fix. The analysis uses these |
| `OSM_open_land_32644.gpkg` | Open land mapped in OpenStreetMap (extract of 7 September 2026), from which the candidate sites are picked |
| `OSM_polygons_on_candidates_32644.gpkg`, `OSM_sea_32644.gpkg`, `Unusable_land_32644.gpkg` | OpenStreetMap extracts for the ground check |
| `ground_check_visual_notes.csv` | What each site looks like on satellite images |

Columns holding local file paths, contributor names and phone numbers were removed from these copies. No column used by the analysis was changed.
