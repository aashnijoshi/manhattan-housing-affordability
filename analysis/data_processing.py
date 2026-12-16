import pandas as pd
import geopandas as gpd

HPD_COLUMNS = [
    "Project ID",
    "Project Name",
    "Building ID",
    "Project Start Date",
    "Reporting Construction Type",
    "Latitude",
    "Longitude",
    "Extremely Low Income Units",
    "Very Low Income Units",
    "Low Income Units",
    "Moderate Income Units",
    "Middle Income Units",
    "Other Income Units",
    "All Counted Units",
    "Total Units",]

def record_drops(label, before, after):
    removed = before - after
    if before:
        p = removed / before * 100
    else:
        p = 0
    print(f"{label}: ({p:.2f}%) removed from {before} to {after}")

def process_hpd_data(path, borough="Manhattan"):
    df = pd.read_csv(path)
    initial_rows = len(df)
    manhattan_df = df[df['Borough'] == borough].copy()
    record_drops("Manhattan filter", initial_rows, len(manhattan_df))
    valid_cord = manhattan_df['Latitude'].notnull() & manhattan_df['Longitude'].notnull()
    located_df = manhattan_df[valid_cord].copy()
    record_drops("Missing coordinates filter", len(manhattan_df), len(located_df))
    dedup = located_df.drop_duplicates(subset=['Project ID', 'Building ID']).copy()
    record_drops("Deduplication filter", len(located_df), len(dedup))
    clean_df = dedup[HPD_COLUMNS].copy()
    unit_cols = [
        "Extremely Low Income Units",
        "Very Low Income Units",
        "Low Income Units",
        "Moderate Income Units",
        "Middle Income Units",
        "Other Income Units",
        "All Counted Units",
        "Total Units",
    ]
    for col in unit_cols:
        clean_df[col] = pd.to_numeric(
            clean_df[col].astype(str).str.replace(",", ""), errors="coerce"
        ).fillna(0)
    return clean_df

def points_lonlat(df):
    gdf = gpd.GeoDataFrame(
        df,
        geometry=gpd.points_from_xy(df['Longitude'], df['Latitude']),
        crs="EPSG:4326"
    )
    return gdf.to_crs("EPSG:2263")  # Convert to NAD83 / New York Long Island (ftUS)

def spatial_join_to_nta(points_gdf, nta_gdf, nta_cols):
    if points_gdf.crs != nta_gdf.crs:
        points_gdf = points_gdf.to_crs(nta_gdf.crs)
    initial_count = len(points_gdf)
    joined = gpd.sjoin(points_gdf, nta_gdf[nta_cols + ["geometry"]], how="inner", predicate="within")
    joined = joined.drop(columns=["index_right"]).copy()
    record_drops("Spatial join to NTA", initial_count, len(joined))
    return joined

def load_acs_table(file_path, id_col, columns=None, rename_dict=None):
    df = pd.read_csv(file_path, skiprows=[1])
    initial_rows = len(df)
    df = df[df[id_col].astype(str).str.startswith("1400000US36061")].copy()
    record_drops("Manhattan tract filter", initial_rows, len(df))
    df["tract_geoid"] = df[id_col].astype(str).str.replace("1400000US", "")
    if columns:
        cols_to_keep = ["tract_geoid"] + [c for c in columns if c in df.columns]
        df = df[cols_to_keep].copy()
    if rename_dict:
        df = df.rename(columns=rename_dict)
    num_cols = [c for c in df.columns if c != "tract_geoid"]
    for c in num_cols:
        df[c] = pd.to_numeric(
            df[c].astype(str).str.replace(",", ""), errors="coerce"
        )
    return df

def aggregate_tracts_to_nta(acs_tract_df, crosswalk_df):
    merged = acs_tract_df.merge(
        crosswalk_df[["GEOID", "NTA2020"]],
        left_on="tract_geoid",
        right_on="GEOID",
        how="inner",
        validate="many_to_one",)
    record_drops("Tract to NTA crosswalk", len(acs_tract_df), len(merged))
    acs_nta = (
        merged.groupby("NTA2020")
        .agg(
            aggregate_household_income=("aggregate_household_income", "sum"),
            total_households=("total_households", "sum"),
        )
        .reset_index())
    acs_nta["mean_household_income"] = (
        acs_nta["aggregate_household_income"] / acs_nta["total_households"]
    ).where(acs_nta["total_households"] > 0)
    return acs_nta

def load_manhattan_income(raw, tracts):
    """Sum aggregate income and household counts before dividing at NTA level."""
    income = load_acs_table(
        raw / "ACSDT5Y2024.B19025-Data.csv", "GEO_ID", ["B19025_001E"],
        {"B19025_001E": "aggregate_household_income"},
    )
    households = load_acs_table(
        raw / "ACSDT5Y2024.B11001-Data.csv", "GEO_ID", ["B11001_001E"],
        {"B11001_001E": "total_households"},
    )
    acs = income.merge(households, on="tract_geoid", validate="one_to_one")
    valid = acs["total_households"].gt(0) & acs["aggregate_household_income"].notna()
    record_drops("Income tracts without a usable household/income pair", len(acs), valid.sum())
    return aggregate_tracts_to_nta(acs.loc[valid], tracts)


def load_manhattan_rent_burden(raw, tracts):
    """Aggregate ACS counts for renters with a computable rent-to-income ratio."""
    columns = [f"B25070_{n:03d}E" for n in (1, 7, 8, 9, 10, 11)]
    rent = load_acs_table(raw / "ACSDT5Y2024.B25070-Data.csv", "GEO_ID", columns)
    if rent[columns].isna().any().any() or rent[columns].lt(0).any().any():
        raise ValueError("Missing or invalid B25070 estimates require review.")
    rent["total_renter_households"] = rent["B25070_001E"] - rent["B25070_011E"]
    rent["rent_burdened_households"] = rent[columns[1:5]].sum(axis=1)
    rent["severely_rent_burdened_households"] = rent["B25070_010E"]
    measures = [
        "total_renter_households", "rent_burdened_households",
        "severely_rent_burdened_households",
    ]
    rent = rent.merge(
        tracts[["GEOID", "NTA2020"]], left_on="tract_geoid", right_on="GEOID",
        validate="one_to_one",
    )
    counts = rent.groupby("NTA2020")[measures].sum()
    denominator = counts["total_renter_households"].where(counts["total_renter_households"].gt(0))
    counts["rent_burden_pct"] = 100 * counts["rent_burdened_households"] / denominator
    counts["severe_rent_burden_pct"] = 100 * counts["severely_rent_burdened_households"] / denominator
    return counts.reset_index()


def load_manhattan_pluto(raw, nta):
    """Replicate the notebook's PLUTO lot filters and point-in-polygon rollup."""
    from zipfile import ZipFile

    columns = ["borough", "bbl", "unitsres", "latitude", "longitude"]
    with ZipFile(raw / "nyc_pluto.zip") as archive:
        member = next(name for name in archive.namelist() if name.endswith(".csv"))
        with archive.open(member) as source:
            chunks = pd.read_csv(source, usecols=columns, chunksize=75_000)
            lots = pd.concat(
                [chunk.loc[chunk["borough"].eq("MN")] for chunk in chunks],
                ignore_index=True,
            )
    lots = lots.dropna(subset=["unitsres"])
    located = lots.dropna(subset=["longitude", "latitude"]).rename(
        columns={"longitude": "Longitude", "latitude": "Latitude"},
    )
    matched = spatial_join_to_nta(points_lonlat(located), nta, ["NTA2020"])
    if not matched.index.is_unique:
        raise ValueError("A PLUTO tax lot matched multiple NTAs.")
    print(
        f"PLUTO: {len(matched):,} of {len(lots):,} lots with known unit counts matched. "
        f"Unmatched residential units: {lots['unitsres'].sum() - matched['unitsres'].sum():,.0f}."
    )
    return matched.groupby("NTA2020", as_index=False).agg(
        total_residential_units=("unitsres", "sum"), tax_lot_count=("bbl", "count"),
    )


def build_visualization_data(raw):
    """Rebuild the NTA metrics and matched HPD building records from raw snapshots."""
    nta = gpd.read_file(raw / "nynta2020.shp").query("BoroCode == 1").to_crs(2263)
    tracts = gpd.read_file(raw / "nyct2020.shp").query("BoroName == 'Manhattan'").copy()
    tracts["GEOID"] = tracts["GEOID"].astype(str)
    path = raw / "Affordable_Housing_Production_by_Building_20261102.csv"
    buildings = spatial_join_to_nta(
        points_lonlat(process_hpd_data(path)), nta, ["NTA2020", "NTAName"],
    )
    if not buildings.index.is_unique:
        raise ValueError("An HPD building record matched multiple NTAs.")
    buildings["year"] = pd.to_datetime(buildings["Project Start Date"], format="%m/%d/%Y").dt.year
    kinds = ["Preservation", "New Construction"]
    if buildings["year"].isna().any() or not buildings["Reporting Construction Type"].isin(kinds).all():
        raise ValueError("Unclassified HPD building type or project start year.")
    source = pd.read_csv(path, usecols=["Borough", "All Counted Units"])
    source = source.loc[source["Borough"].eq("Manhattan"), "All Counted Units"]
    print(
        f"HPD: {len(buildings):,} of {len(source):,} Manhattan building records matched. "
        f"Excluded counted units: {source.sum() - buildings['All Counted Units'].sum():,.0f}."
    )
    by_nta = buildings.groupby("NTA2020", as_index=False).agg(
        affordable_units=("All Counted Units", "sum"),
        project_count=("Project ID", "nunique"),
        building_count=("Building ID", "nunique"),
    )
    types = buildings.pivot_table(
        index="NTA2020", columns="Reporting Construction Type", values="All Counted Units",
        aggfunc="sum", fill_value=0,
    ).reindex(columns=kinds, fill_value=0)
    by_nta = by_nta.merge(types, on="NTA2020", validate="one_to_one")
    nta = nta.merge(by_nta, on="NTA2020", how="left", validate="one_to_one")
    hpd_columns = ["affordable_units", "project_count", "building_count", *kinds]
    nta[hpd_columns] = nta[hpd_columns].fillna(0)
    for data in (
        load_manhattan_income(raw, tracts),
        load_manhattan_rent_burden(raw, tracts),
        load_manhattan_pluto(raw, nta),
    ):
        nta = nta.merge(data, on="NTA2020", how="left", validate="one_to_one")
    stock = nta["total_residential_units"].where(nta["total_residential_units"].gt(0))
    nta["affordable_units_per_1000_residential"] = 1000 * nta["affordable_units"] / stock
    return nta.sort_values("NTA2020"), buildings
