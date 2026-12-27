# Related work and what is new

Searched on 26 December 2026. The claim this project makes:

> In the sources reviewed through 26 December 2026, no study was identified that combines, for an Indian city: (i) a network 2SFCA–AHP deprivation index covering several types of informal third place, (ii) a Monte Carlo test of how stable its ward priorities are, and (iii) a ranked set of sites from an exact maximal covering model.

Each method is established. The closest Indian work combines floating catchment analysis with AHP to site parks and playgrounds in Tiruchirappalli (Shanmathi Rekha et al. 2022), and Chennai's Sponge Park framework (2024) already ranks wards by their need for parks.

"Earlier claim" below means a claim in a first draft of this project, which said more than the evidence supports.

## 1. How it was done

- About 25 web searches and 26 Crossref database queries, one group per claim, followed by checks of the closest papers.
- Search terms covered maximal covering, location-allocation, 2SFCA, third places, parks, AHP, SHAP, Monte Carlo, deprivation index and opening hours, with India, Chennai and other Indian cities.
- **Limits:** Scopus, Web of Science and Google Scholar were not searched. OpenAlex refused most requests. Several papers are behind paywalls and were judged from their abstract or title only, as marked below. Indian theses and local journals are poorly covered by these tools. Not finding a study does not prove that none exists.

## 2. Verdict on each claim

| # | Earlier claim | Closest work found | Verdict | What can be said now |
|---|---|---|---|---|
| 1 | No coverage-optimised siting of third places or public space in any Indian city | Tiruchirappalli parks and playgrounds (floating catchment + AHP); Sikar green space (site suitability); Chennai sponge parks (ranked plots); West Bengal heat-relief centres (location-allocation) | **Holds, narrower** | No study was identified that solves a *maximal covering model* for third places or public open space in an Indian city. Site selection for such spaces in India does exist |
| 2 | No comparison of a heuristic with the optimal shortlist | Routine in siting research | **Withdrawn** | The comparison is reported as a result, not as something new |
| 3 | No network 2SFCA–AHP mapping of third places in India | Tiruchirappalli (floating catchment + AHP); Gurugram, Bengaluru, New Delhi, Kalyan-Dombivli (park access); Kolkata (third places) | **Holds, narrower** | No study was identified that builds one 2SFCA–AHP deprivation index over *several types* of third place in an Indian city |
| 4 | No machine-learning study of third-place access in India | None found | **Not claimed** | The street-network model explained only about 6% of the variation |
| 5 | No weight-robustness test of a public-space index in India | Pampa basin, Kerala (AHP with 10,000 Monte Carlo runs, flood and landslide risk); Seoul parks (uncertainty in 2SFCA) | **Only the application holds** | No study was identified that tests *ward priorities of a public-space index in an Indian city* this way |
| 6 | No SHAP-against-AHP comparison | Busan fire study, 2026 (direct comparison); Tahmi et al., 2026 | **Withdrawn as a method claim** | Theirs is stronger in one respect: the Busan model learns from real fire outcomes, ours only from our own score |
| 7 | Opening-hours access to third places is nearly untouched | Ghent libraries, 2011; Ghent government offices, 2012; Seoul healthcare, 2022 | **Method claim withdrawn** | No study was identified that applies opening hours within 2SFCA to third places in an Indian city. Presented as a pilot |

## 3. The closest work

"Read" means the text or slides were read, at least in part. "Abstract" and "title" mean only that much was available.

| Work | Place | What it does | What it does not do | Basis |
|---|---|---|---|---|
| [Shanmathi Rekha, Radhakrishnan & Mathew (2022)](https://doi.org/10.1007/s40030-022-00705-6) | Tiruchirappalli | Three-step floating catchment for parks and playgrounds by ward (33 of 65 wards had no park within 3 km), then AHP to map how suitable land is | The abstract text found mentions no covering model or weight test | Abstract, from search extracts |
| [Sponge Park Framework, GCC and GIZ (2024)](https://community.connective-cities.net/system/files/2024-08/Sponge%20Park%20Framework_Final%20Workshop.pdf) | Chennai | Ward Social Needs Index (park area per person, parks within a 10-minute walk, greenery, built-up share); scores 1,126 open space plots | Unweighted sum. The slides show no 2SFCA, covering model or weight test | Read (slides) |
| [Durai (2026), preprint](https://doi.org/10.21203/rs.3.rs-10531025/v1) | Chennai | Green space shortage and heat, from 300, 500 and 800 m buffers and weighted overlay | Despite "optimization" in its title, no covering model, AHP or 2SFCA | Read |
| [Sangwan et al. (2024)](https://doi.org/10.1007/s12665-024-11898-3) | Sikar | AHP map of land suitable for urban green space, from six factors (47.23 ha found suitable) | The extracts found mention no access index, weight test or covering model | Abstract, from search extracts |
| [De, Das & Mazumder (2024)](https://doi.org/10.1080/02614367.2024.2343308) | Kolkata | Third places: survey, travel distance, hotspots | No deprivation index or siting in the abstract | Abstract |
| [Kanav & Kumar (2024)](https://doi.org/10.23917/forgeo.v38i2.4759) | Gurugram | Ward-level open space access by network analysis | No 2SFCA or siting model in the abstract | Abstract |
| [Bhor & Mayavel (2024)](https://doi.org/10.3390/challe15020020) | Bengaluru | Park access by road network, compared with social indicators | No 2SFCA, no siting | Read |
| [Dasgupta, Thakur & Hashimoto (2025)](https://doi.org/10.1007/s44327-025-00142-7) | New Delhi | Green space access by gravity model | No siting in the abstract | Abstract |
| [Bahale, Arora & Schuetze (2025)](https://doi.org/10.3390/ijgi14120479) | Kalyan-Dombivli | 15-minute access to parks and playgrounds in one ward | No 2SFCA, no siting | Read in part |
| [Roy & Mondal (2026)](https://doi.org/10.21276/amit.2026.v13.i2.713) | West Bengal | Places 20 heat-relief centres with a location-allocation model and a vulnerability index | Not public space, not maximal covering | Abstract |
| [Sekar, Natarajan & Joseph (2026)](https://doi.org/10.1007/s11069-026-08468-0) | Pampa basin, Kerala | AHP with 10,000 Monte Carlo runs to test ranks | Hazard risk, not public space | Abstract |
| [Jeong et al. (2026), preprint](https://doi.org/10.21203/rs.3.rs-10927481/v1) | Seoul | Uncertainty and sensitivity of 2SFCA park access, by time of day | No AHP or siting in the abstract | Abstract |
| [Lee et al. (2026)](https://doi.org/10.3390/fire9100462) | Busan | Compares AHP weights with SHAP importance for seven indicators | Fire casualties, not access | Read |
| [Delafontaine et al. (2011)](https://doi.org/10.1016/j.compenvurbsys.2011.02.005) | Ghent | How library opening hours affect equity of access | Not 2SFCA as far as could be seen | Abstract summary, and a related 2010 paper |
| [Zhao & Gong (2024)](https://doi.org/10.3389/fpubh.2024.1310340) | Nanchang | Gaussian 2SFCA, then optimised park sites | Not India, no AHP in the abstract | Abstract |
| [Smith et al. (2022)](https://doi.org/10.1186/s12889-022-13981-5) | Australia | Deprivation-weighted siting of 100 free exercise events | Not India, so equity weighting is not new | Abstract |
| [Seo & Oh (2026)](https://doi.org/10.1016/j.cities.2026.107574) | Seoul | Third-place access for older adults | Unknown | **Title only** |

## 4. Still to be read in full

1. **Shanmathi Rekha et al. (2022), Tiruchirappalli.** If the full text includes a covering or location-allocation model, claim 1 fails.
2. **Seo & Oh (2026), Seoul.** Behind a paywall and not read. The main claim is limited to Indian cities, so it does not depend on this paper. Make no claim about third-place access outside India.
3. **Sangwan et al. (2024), Sikar.** Confirm it stops at suitability mapping.

## 5. A practical lead

The Sponge Park framework ranks 1,126 Open Space Reservation plots, using data from the Greater Chennai Corporation. They are already set aside as open space, which our sites are not known to be. Running the same siting model on those plots would answer the ownership question that our sites cannot. The slides describe a geodatabase of these plots, so it is worth asking the Corporation for it.

## 6. Sources

**Closest work:** linked in section 3.

**Methods and context**

- Church, R. & ReVelle, C. (1974). [The maximal covering location problem](https://doi.org/10.1111/j.1435-5597.1974.tb00902.x). *Papers in Regional Science*, 32(1), 101–118.
- Ibarra-Rojas, O., Ozuna, L. & López-Piñón, D. (2020). [The maximal covering location problem with accessibility indicators](https://doi.org/10.1016/j.seps.2019.100758). *Socio-Economic Planning Sciences*, 71, 100758.
- Chen, Y., Yu, J. & Khan, S. (2013). [The spatial framework for weight sensitivity analysis in AHP-based multi-criteria decision making](https://doi.org/10.1016/j.envsoft.2013.06.010). *Environmental Modelling & Software*, 48, 129–140.
- Tahmi, S., Rui, X., Benzaoui, S., Khelali, M., Chebika, H. & Guechi, I. (2026). [Weight-level integration of SHAP-interpreted machine learning and AHP for flood susceptibility mapping in a semi-arid region](https://doi.org/10.1016/j.envsoft.2026.107039). *Environmental Modelling & Software*, 203, 107039.
- Paruolo, P., Saisana, M. & Saltelli, A. (2013). [Ratings and rankings: voodoo or science?](https://doi.org/10.1111/j.1467-985x.2012.01059.x) *Journal of the Royal Statistical Society A*, 176(3), 609–634.
- Becker, W., Saisana, M., Paruolo, P. & Vandecasteele, I. (2017). [Weights and importance in composite indicators: Closing the gap](https://doi.org/10.1016/j.ecolind.2017.03.056). *Ecological Indicators*, 80, 12–22.
- Neutens, T., Delafontaine, M., Schwanen, T. & Van de Weghe, N. (2012). [The relationship between opening hours and accessibility of public service delivery](https://doi.org/10.1016/j.jtrangeo.2011.03.004). *Journal of Transport Geography*, 25, 128–140.
- Kim & Kwon (2022). [Time-varying spatial accessibility of primary healthcare services, Seoul](https://doi.org/10.21203/rs.3.rs-1548274/v1). Preprint.
- Liao, Y., Pereira, R., Gil, J., De Sojo Caso, S. & Alessandretti, L. (2026). [Space–time accessibility supports participation in after-work leisure activities](https://doi.org/10.1016/j.jtrangeo.2026.104780). *Journal of Transport Geography*, 136, 104780.
- [Large-scale urban facility location selection with knowledge-informed reinforcement learning](https://arxiv.org/abs/2409.01588). arXiv 2409.01588.
- [Chennai built-up extraction with U-Net](https://github.com/Athithiyanmr/chennai_urban_climate). GitHub.
