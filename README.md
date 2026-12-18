# Manhattan Affordable Housing and Neighborhood Income

This project looks at whether the location of affordable housing projects across Manhattan is associated with neighborhood household income and renter cost burden, using the 38 Manhattan 2020 Neighborhood Tabulation Areas (NTAs) as the unit of analysis.

[Read the published project report](https://aashnijoshi.github.io/manhattan-housing-affordability/)

## Project Information

**Group Number:** 28  
**Track:** Track B

**Group Members:**
- Kainoa Tomikawa
- Susan Huang
- Viraj Gupta
- Aashni Joshi

## Repository Structure

```text
manhattan-housing-affordability/
├── main.ipynb                 # single entry point: runs the full analysis top to bottom
├── main.py                    # regenerates only the five final report figures (also called by main.ipynb)
├── analysis/                  # reusable functions
│   ├── __init__.py
│   ├── data_processing.py     # cleaning, spatial joins, tract → NTA aggregation
│   ├── visualize.py           # final maps and charts
│   └── map_template.html      # HTML/JS template for the interactive maps
├── notebooks/                 # original step-by-step notebooks (combined into main.ipynb)
│   ├── 01_analysis.ipynb
│   ├── 02_pluto_analysis.ipynb
│   ├── 03_pluto_nta_aggregation.ipynb
│   ├── 04_combined_analysis.ipynb
│   └── 05_rent_burden_analysis.ipynb
├── data/
│   ├── raw/                   # source data, never edited by hand
│   └── processed/             # outputs written by the code
├── visualizations/            # figures written by the code
├── docs/                      # GitHub Pages report site (index.html + published figures in docs/figures/)
├── requirements.txt
├── README.md
└── .gitignore
```

All paths in the code are relative to the repository root.

## Running the Analysis

1. Use Python 3.11 or newer (pandas 3 requires it). Install the dependencies from the repository root:

```bash
pip install -r requirements.txt
```

2. Check that every raw file listed under **Data Sources** is in `data/raw/`. All of them are committed to the repository.

3. Start Jupyter from the repository root, open **`main.ipynb`**, and run **Kernel → Restart & Run All**.

`main.ipynb` is the project's single entry point. It runs every step in order and regenerates everything in `data/processed/` and `visualizations/`:

| Part | What it does | Original source |
|---|---|---|
| 1 | HPD and ACS income cleaning, HPD → NTA spatial join, tract → NTA aggregation, exploratory figures | `notebooks/01_analysis.ipynb` |
| 2 | PLUTO cleaning and housing-stock charts | `notebooks/02_pluto_analysis.ipynb` |
| 3 | PLUTO → NTA spatial join and residential units by NTA | `notebooks/03_pluto_nta_aggregation.ipynb` |
| 4 | ACS rent burden by NTA and map | `notebooks/05_rent_burden_analysis.ipynb` |
| 5 | Combined NTA dataset, affordable units per 1,000 residential units, correlations | `notebooks/04_combined_analysis.ipynb` |
| 6 | Five final report figures (two interactive maps, three charts) | `main.py` / `analysis/visualize.py` |

Cleaning steps print how many rows each filter removed, and the spatial joins print how many records matched.

**Other ways to run it**

- `python main.py` regenerates only the five final figures (Part 6). It reads `data/raw/`, rebuilds the analysis in memory, prints the spatial-join audit, and writes the figures to `visualizations/`.
- The original notebooks in `notebooks/` can be run on their own from that folder (they use `../data/` paths). Run them in this order: 01, 02, 03, 05, 04. Notebook 05 must run before 04 because 04 reads the rent-burden file 05 writes.

## Final Figures

The report website in `docs/` embeds copies of these five files from `docs/figures/`. After regenerating the figures, copy them again with `cp visualizations/{map_income_hpd_buildings.html,map_housing_need_and_provision.html,income_housing_outcomes.png,hpd_units_by_neighborhood_and_type.png,rent_burden_vs_hpd_provision.png} docs/figures/`.

For the optional Figure 3 explorer, also copy `visualizations/income_vs_normalized_affordable_housing.html` and `visualizations/income_vs_rent_burden.html` to `docs/figures/` after running the notebook. GitHub Pages publishes `main` from `/docs`; the report uses relative asset links.

Open either HTML map directly in a browser. Each embeds its geometry, data, styles and scripts and works offline. The PNGs are exported at 240 dpi.

| Figure | Output | Purpose |
|---|---|---|
| 1 | [`map_income_hpd_buildings.html`](visualizations/map_income_hpd_buildings.html) | Locate HPD building records by mean neighborhood income, project start year and construction type. |
| 2 | [`map_housing_need_and_provision.html`](visualizations/map_housing_need_and_provision.html) | Compare the geography of rent burden, severe rent burden and HPD counted units per 1,000 residential units. |
| 3 | [`income_housing_outcomes.png`](visualizations/income_housing_outcomes.png) | Compare the neighborhood income gradients in HPD provision and rent burden. |
| 4 | [`hpd_units_by_neighborhood_and_type.png`](visualizations/hpd_units_by_neighborhood_and_type.png) | Show how preservation and new construction contribute to the ten largest neighborhood totals. |
| 5 | [`rent_burden_vs_hpd_provision.png`](visualizations/rent_burden_vs_hpd_provision.png) | Compare renter cost burden with historical HPD provision and quantify the influence of Stuyvesant Town. |

The other files in `visualizations/` are earlier exploratory figures from the notebooks, kept for provenance. Figure 3 uses the PLUTO residential-unit denominator from notebook 04. Notebook 01's exploratory scatter used ACS households.

## Measures and validation

- **Income.** Sum ACS B19025 aggregate household income and B11001 households within each NTA, using NYC Planning's tract-to-NTA crosswalk. Divide the sums to estimate mean household income in 2024 dollars. The pipeline excludes nine tracts with zero households and unavailable income.
- **Rent burden.** Sum ACS B25070 renter counts before dividing. Counts at 30% and above are burdened, and counts at 50% and above are severely burdened. Both rates use renter households with a computable gross-rent-to-income ratio. The regenerated counts and rates agree with the current processed rent-burden and combined snapshots.
- **HPD provision.** Sum HPD’s `All Counted Units` for Manhattan building records with project starts from 2014 through June 2026. A project start is the closing or marketing milestone recorded by HPD. Filter to Manhattan, remove 86 records without coordinates, deduplicate by project/building ID and inner-join points to NTA polygons with `within` in EPSG:2263. Five further records miss the polygons. The 1,394 matched records account for 73,793 units and 589 distinct projects. The 91 excluded records account for 545 counted units.
- **Residential stock.** Use PLUTO 26v2 residential units by tax lot. The same point-in-polygon rule matches 41,688 of 42,441 Manhattan lots with known counts. The 753 unmatched lots contain 3,693 of 958,956 known residential units. Both joins use the New York Long Island State Plane CRS (EPSG:2263), a local projected CRS, before drawing the north-up maps.
- **Choropleths.** Use fixed manual classes with rounded, interpretable thresholds, keeping income breaks constant across all timeline states. The need/provision map uses metric-specific breaks to show the observed spread of each measure. Unavailable rates use hatching. When the residential denominator is positive, an HPD numerator of zero has its own swatch. Six NTAs lack usable income and burden estimates and have zero PLUTO residential units, leaving 32 NTAs for the comparable rates and correlations.
- **Interpretation.** Pearson coefficients weight neighborhoods equally. Stuyvesant Town remains in the full sample and is also shown in a sensitivity check. The HPD numerator measures cumulative counted starts, including preservation, against a PLUTO stock snapshot. ACS measures describe 2020–24 conditions. Treat the associations as descriptive and the NTA boundaries as one choice of geography. The calculations use ACS point estimates without propagating margins of error.

## Analysis Steps by Notebook

In `01_analysis.ipynb`, we have:

- loaded the NYC 2020 Neighborhood Tabulation Area shapefile
- filtered it to the 38 Manhattan NTAs
- confirmed the CRS is `EPSG:2263`
- loaded 2024 ACS household income and household count data
- filtered the ACS data to Manhattan census tracts
- removed 9 census tracts with 0 households and missing income
- created a cleaned tract GEOID
- saved the cleaned ACS data to `data/processed/`
- loaded NYC HPD Affordable Housing Production by Building, filtered to Manhattan, dropped records without coordinates, and deduplicated on (Project ID, Building ID)
- spatially joined HPD buildings to the 2020 Manhattan NTAs (EPSG:2263) and summed affordable units per NTA
- aggregated ACS tract income and households to NTAs using the DCP 2020 census tract → NTA crosswalk, and computed mean household income
- produced one map and three charts with captions (saved to `visualizations/`)

Outputs:

```text
data/processed/manhattan_acs_income_by_tract.csv
data/processed/manhattan_hpd_units_by_nta.csv
data/processed/manhattan_acs_income_by_nta.csv
data/processed/manhattan_nta_income_hpd.csv
visualizations/map_income_hpd_buildings.png
visualizations/scatter_income_vs_affordable_units.png
visualizations/bar_top10_nta_affordable_units.png
visualizations/bar_hpd_units_by_income_band.png
```

In `02_pluto_analysis.ipynb`, we have:

- Loaded the NYC PLUTO 26v2 dataset directly from its compressed ZIP file.
- Filtered the dataset to Manhattan.
- Checked for duplicate tax-lot identifiers and missing values.
- Removed records with missing residential-unit counts.
- Standardized land-use and construction-period categories.
- Saved the cleaned Manhattan PLUTO dataset to `data/processed/`.
- Generated two preliminary housing-stock visualizations.

Outputs:

```text
data/processed/manhattan_pluto_26v2_cleaned.csv.gz
data/processed/pluto_residential_units_by_land_use.csv
data/processed/pluto_residential_units_by_construction_period.csv
visualizations/pluto_residential_units_by_land_use.png
visualizations/pluto_residential_units_by_construction_period.png
```

In `03_pluto_nta_aggregation.ipynb`, we have:

- spatially joined the cleaned Manhattan PLUTO tax lots to the 2020 NTAs (EPSG:2263)
- summed residential units and counted tax lots per NTA
- matched 41,688 tax lots across all 38 NTAs (955,263 residential units); 753 unmatched lots holding 3,693 units (0.39%) were excluded

```text
data/processed/manhattan_pluto_units_by_nta.csv
```

In `05_rent_burden_analysis.ipynb`, we have:

- loaded ACS 2024 B25070 (gross rent as a percentage of household income) for Manhattan tracts
- defined rent-burdened households as those paying 30% or more of income on rent (B25070_007E–010E) and severely burdened as 50% or more (B25070_010E)
- excluded households where rent burden is "not computed" (B25070_011E) from the renter-household denominator
- aggregated tracts to NTAs with the DCP 2020 tract → NTA crosswalk and computed `rent_burden_pct` and `severe_rent_burden_pct`
- mapped rent burden by NTA

```text
data/processed/manhattan_rent_burden_by_nta.csv
visualizations/rent_burden_map.png
```

In `04_combined_analysis.ipynb`, we have:

- merged NTA income and HPD units (from 01) with PLUTO residential units (from 03) and rent burden (from 05)
- normalized affordable housing production as affordable units per 1,000 existing residential units
- analyzed the 32 NTAs with residential units and income data (the 6 non-residential NTAs are excluded: Central Park, Highbridge Park, Inwood Hill Park, Randall's Island, United Nations, and The Battery–Governors Island–Ellis Island–Liberty Island)
- found a correlation of **r = −0.52** between mean household income and affordable units per 1,000 residential units, and **r = −0.77** between mean household income and rent burden

```text
data/processed/manhattan_nta_income_hpd_pluto.csv
data/processed/manhattan_nta_income_hpd_pluto_rent_burden.csv
visualizations/income_vs_normalized_affordable_housing.html   (interactive)
visualizations/income_vs_rent_burden.html                     (interactive)
visualizations/map_affordable_units_per_1000_residential.png
```

## Data Sources

All raw files go in `data/raw/`. Projected CRS used throughout: **EPSG:2263** (NAD83 / New York Long Island, US feet).

| Dataset | Source | Files in `data/raw/` | How to download |
|---|---|---|---|
| 2020 Neighborhood Tabulation Areas (NTAs) | NYC Dept. of City Planning | `nynta2020.shp` (+ `.shx`, `.dbf`, `.prj`) | [NYC Planning – Community/NTA boundaries](https://www.nyc.gov/content/planning/pages/resources/datasets/neighborhood-tabulation) → "2020 Neighborhood Tabulation Areas (NTAs)", Shapefile (clipped to shoreline); unzip into `data/raw/` |
| 2020 Census Tracts (tract → NTA crosswalk) | NYC Dept. of City Planning | `nyct2020.shp` (+ `.shx`, `.dbf`, `.prj`) | [NYC Planning – Census Tracts](https://www.nyc.gov/content/planning/pages/resources/datasets/census-tracts) → "2020 Census Tracts", Shapefile (clipped to shoreline); unzip into `data/raw/` |
| ACS 2024 5-Year, B19025 Aggregate Household Income | U.S. Census Bureau | `ACSDT5Y2024.B19025-Data.csv` | [data.census.gov](https://data.census.gov) → search `B19025` → Geography: Census Tract → New York → New York County → All tracts → **Download Table Data** → check only "2024 ACS 5-Year Estimates Detailed Tables", CSV → unzip and copy the `-Data.csv` |
| ACS 2024 5-Year, B11001 Household Type (total households) | U.S. Census Bureau | `ACSDT5Y2024.B11001-Data.csv` | Same steps as above, searching `B11001` |
| ACS 2024 5-Year, B25070 Gross Rent as % of Income | U.S. Census Bureau | `ACSDT5Y2024.B25070-Data.csv` | Same steps as above, searching `B25070` (used for rent burden) |
| Affordable Housing Production by Building | NYC HPD, NYC Open Data | `Affordable_Housing_Production_by_Building_20261102.csv` | [NYC Open Data hg8x-zxpr](https://data.cityofnewyork.us/Housing-Development/Affordable-Housing-Production-by-Building/hg8x-zxpr) → Export → CSV (downloaded Nov 2, 2026) |
| PLUTO 26v2 | NYC Dept. of City Planning | `nyc_pluto.zip` (read directly; not unzipped) | [NYC Planning – PLUTO and MapPLUTO](https://www.nyc.gov/content/planning/pages/resources/datasets/mappluto-pluto-change) → PLUTO (CSV), save the zip as `data/raw/nyc_pluto.zip` |

`data/raw/` also holds two reference-only files that no code reads: `acs_income.csv` and `acs_household.csv` are the data.census.gov column-label lookups for B19025 and B11001 (column code → description). The `-Table-Notes.txt` files are the Census table notes.

Do **not** use the "Export" button on data.census.gov tables; it produces a transposed file without `GEO_ID`. Use "Download Table Data" so the format matches the code.

## Main Datasets

- **NYC 2020 Neighborhood Tabulation Areas:** the unit of analysis (38 Manhattan NTAs).
- **NYC 2020 Census Tracts:** each tract's `NTA2020` code is used to aggregate ACS tract data to NTAs.
- **2024 ACS 5-Year Estimates:** tract-level aggregate household income and household counts, used to compute NTA mean household income, plus gross rent as a percentage of income (B25070), used to compute NTA rent burden.
- **NYC HPD Affordable Housing Production by Building:** affordable units started since 2014, spatially joined to NTAs.
- **NYC PLUTO 26v2:** tax-lot data on residential units, land use, and building age.

## Helper Functions

Repeated steps are written as functions in `analysis/` and imported by `main.ipynb`, `main.py` and the notebooks.

`analysis/data_processing.py`

- `record_drops`: logs rows and percentage removed by each cleaning step
- `process_hpd_data`: filters HPD to Manhattan, drops rows without coordinates, deduplicates on (Project ID, Building ID)
- `points_lonlat`: builds point geometries and reprojects EPSG:4326 → EPSG:2263
- `spatial_join_to_nta`: point-in-polygon join to NTAs (`predicate="within"`)
- `load_acs_table`: loads a data.census.gov ACS CSV and keeps Manhattan tracts
- `aggregate_tracts_to_nta`: sums tract income and households by NTA and computes mean household income
- `load_manhattan_income`: sums aggregate income and households by NTA before dividing
- `load_manhattan_rent_burden`: aggregates ACS B25070 renter counts to NTAs and computes rent-burden rates
- `load_manhattan_pluto`: applies the PLUTO lot filters and point-in-polygon rollup to NTAs
- `build_visualization_data`: rebuilds the NTA metrics and matched HPD building records from `data/raw/`

`analysis/visualize.py`

- `render_map`: writes an interactive HTML map from `map_template.html`: either the income map with its project-start timeline and HPD building points (Figure 1) or the rent burden and HPD provision map (Figure 2)
- `classification`: assigns each NTA value its color from the fixed manual choropleth classes (hatching for missing values)
- `income_figure`, `production_figure`, `need_figure`: draw the three numbered PNG charts
- `export_collection`: exports all five final figures to `visualizations/`
