"""Assemble the county-level heat-exposure and socioeconomic dataset."""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from scipy.spatial import cKDTree


SCENARIOS = {"SSP1": "126", "SSP2": "245", "SSP5": "585"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument(
        "--model-results-dir",
        type=Path,
        default=Path("outputs/data/model_results"),
    )
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/data"))
    parser.add_argument(
        "--heatwave-year",
        type=int,
        default=2065,
        help="Year label used in the heatwave-model output filenames.",
    )
    return parser.parse_args()


def require_columns(frame: pd.DataFrame, columns: set[str], label: str) -> None:
    missing = columns.difference(frame.columns)
    if missing:
        raise ValueError(f"{label} is missing required columns: {sorted(missing)}")


def merge_heatwave_models(
    model_dir: Path, output_dir: Path, scenario: str, year: int
) -> pd.DataFrame:
    paths = sorted(model_dir.glob(f"heatwave_*_ssp{scenario}_{year}.csv"))
    if not paths:
        raise FileNotFoundError(
            f"No model files matched heatwave_*_ssp{scenario}_{year}.csv in {model_dir}"
        )

    merged: pd.DataFrame | None = None
    for path in paths:
        frame = pd.read_csv(path)
        require_columns(frame, {"Longitude", "Latitude", "HighTempDays"}, path.name)
        model = path.stem.removeprefix("heatwave_").rsplit(f"_ssp{scenario}_{year}", 1)[0]
        frame = frame[["Longitude", "Latitude", "HighTempDays"]].rename(
            columns={"HighTempDays": model}
        )
        merged = frame if merged is None else merged.merge(
            frame, on=["Longitude", "Latitude"], how="outer", validate="one_to_one"
        )

    assert merged is not None
    merged.insert(2, "SSP", scenario)
    path = output_dir / f"heatwave_SSP{scenario}_allmodels_wide.csv"
    merged.to_csv(path, index=False)
    print(f"Combined {len(paths)} heatwave-model files: {path}")
    return merged


def read_raster_points(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Raster file not found: {path}")
    with rasterio.open(path) as source:
        values = source.read(1)
        rows, columns = np.indices(values.shape)
        longitude, latitude = rasterio.transform.xy(source.transform, rows, columns)
        longitude = np.asarray(longitude).ravel()
        latitude = np.asarray(latitude).ravel()
        values = values.ravel()
        valid = np.isfinite(values)
        if source.nodata is not None:
            valid &= ~np.isclose(values, source.nodata)
    return pd.DataFrame(
        {"lon": longitude[valid], "lat": latitude[valid], "value": values[valid]}
    )


def attach_heatwave_days(delta_points: pd.DataFrame, heatwave: pd.DataFrame) -> pd.DataFrame:
    model_columns = [
        column
        for column in heatwave.columns
        if column not in {"Longitude", "Latitude", "SSP"}
    ]
    tree = cKDTree(heatwave[["Longitude", "Latitude"]].to_numpy())
    distances, indices = tree.query(delta_points[["lon", "lat"]].to_numpy(), k=5)
    output = delta_points.copy()
    for model in model_columns:
        values = heatwave[model].to_numpy(dtype=float)[indices]
        values[~np.isfinite(distances)] = np.nan
        with np.errstate(all="ignore"):
            output[f"days_{model}"] = np.nanmax(values, axis=1)
    return output


def build_socioeconomic_data(data_dir: Path) -> pd.DataFrame:
    deaths = pd.read_excel(data_dir / "future_deaths_updated0923.xlsx")
    identifiers = [
        "mcode_county", "Province", "province_en", "City", "District",
        "province_cnshort", "scenario",
    ]
    require_columns(deaths, set(identifiers), "Future mortality data")
    deaths = deaths.melt(
        id_vars=identifiers, var_name="Year", value_name="daily_deaths"
    )
    deaths["Year"] = pd.to_numeric(deaths["Year"], errors="coerce")
    deaths = deaths.loc[deaths["Year"] == 2060].copy()
    deaths["scenario"] = deaths["scenario"].astype(str).str.upper()

    family = pd.read_excel(
        data_dir / "household_size_2060.xlsx", sheet_name="人口及家庭规模_全"
    )
    require_columns(family, {"SSPs", "Prov", "2060"}, "Household-size data")
    family = family[["SSPs", "Prov", "2060"]].rename(
        columns={"SSPs": "SSP", "Prov": "province_en", "2060": "household_size_2060"}
    )
    family["SSP"] = family["SSP"].astype(str).str.upper()
    family["household_size_2060"] = pd.to_numeric(
        family["household_size_2060"], errors="coerce"
    )
    family = family.dropna(subset=["household_size_2060", "province_en"])

    socioeconomic = deaths.merge(
        family,
        left_on=["scenario", "province_en"],
        right_on=["SSP", "province_en"],
        how="left",
        validate="many_to_one",
    ).drop(columns="SSP")
    socioeconomic = socioeconomic.loc[
        socioeconomic["scenario"].isin(SCENARIOS)
    ].copy()

    risk = pd.read_csv(data_dir / "province_heatwave_excess_risk.csv", encoding="gbk")
    require_columns(risk, {"省", "暴反"}, "Heatwave excess-risk data")
    risk = risk.groupby("省", as_index=False)["暴反"].first().rename(
        columns={"省": "Province", "暴反": "RR_CDC"}
    )
    return socioeconomic.merge(risk, on="Province", how="left", validate="many_to_one")


def nearest_raster_rows(counties: pd.DataFrame, raster: pd.DataFrame) -> pd.DataFrame:
    tree = cKDTree(raster[["lon", "lat"]].to_numpy())
    distances, indices = tree.query(counties[["Longitude", "Latitude"]].to_numpy(), k=5)
    selected = []
    for row_distances, row_indices in zip(distances, indices):
        valid = row_indices[np.isfinite(row_distances)]
        if len(valid) == 0:
            selected.append(pd.Series(dtype="object"))
            continue
        candidates = raster.iloc[valid]
        selected.append(candidates.loc[candidates["value"].idxmax()])
    return pd.DataFrame(selected).reset_index(drop=True)


def add_ac_trajectory(frame: pd.DataFrame, data_dir: Path) -> pd.DataFrame:
    trajectory = pd.read_excel(
        data_dir / "ac_ownership_socioeconomic_trajectory.xlsx", header=2
    )
    require_columns(trajectory, {"Prov", 2014, 2060}, "AC ownership trajectory")
    trajectory["Prov"] = trajectory["Prov"].replace(
        {"Inner Mongolia": "InnerMongolia"}
    )
    missing = sorted(set(frame["province_en"]) - set(trajectory["Prov"]))
    if missing:
        raise ValueError(f"AC ownership trajectory is missing provinces: {missing}")
    frame = frame.merge(
        trajectory[["Prov", 2014, 2060]],
        left_on="province_en",
        right_on="Prov",
        how="left",
        validate="many_to_one",
    ).drop(columns="Prov")
    frame = frame.rename(columns={2014: "AC_2014", 2060: "AC_2060"})
    frame["AC_2060_adjusted"] = frame["value"] * frame["AC_2060"]
    return frame


def add_ac_distribution(frame: pd.DataFrame, data_dir: Path) -> pd.DataFrame:
    distribution = pd.read_excel(data_dir / "AC_distribution.xlsx", sheet_name="Sheet1")
    columns = {
        "prov", "gini_in_2014", "gini_2060_ssp2", "gini_2060_ssp1",
        "gini_2060_ssp5", "hhs_2014", "hhs_ssp1", "hhs_ssp2", "hhs_ssp5",
    }
    require_columns(distribution, columns, "AC distribution data")
    missing = sorted(set(frame["province_en"]) - set(distribution["prov"]))
    if missing:
        raise ValueError(f"AC distribution data are missing provinces: {missing}")
    return frame.merge(
        distribution[list(columns)],
        left_on="province_en",
        right_on="prov",
        how="left",
        validate="many_to_one",
    )


def main() -> None:
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    raster_by_scenario: dict[str, pd.DataFrame] = {}
    for scenario in SCENARIOS.values():
        heatwave = merge_heatwave_models(
            args.model_results_dir, args.output_dir, scenario, args.heatwave_year
        )
        delta = read_raster_points(args.data_dir / f"SSP{scenario}_deltaP.tif")
        delta.to_csv(args.output_dir / f"SSP{scenario}_deltaP.csv", index=False)
        raster_by_scenario[scenario] = attach_heatwave_days(delta, heatwave)
        raster_by_scenario[scenario]["SSP"] = scenario
        raster_by_scenario[scenario].to_csv(
            args.output_dir / f"SSP{scenario}_deltaP_with_days_allmodels.csv",
            index=False,
        )

    socioeconomic = build_socioeconomic_data(args.data_dir)
    socioeconomic.to_csv(
        args.output_dir / "provincial_socioecon_2060.csv",
        index=False,
        encoding="utf-8-sig",
    )
    coordinates = pd.read_excel(args.data_dir / "coordinates.xlsx")
    require_columns(coordinates, {"mcode_county", "Longitude", "Latitude"}, "Coordinates")
    socioeconomic = socioeconomic.merge(
        coordinates[["mcode_county", "Longitude", "Latitude"]],
        on="mcode_county",
        how="left",
        validate="many_to_one",
    )
    if socioeconomic[["Longitude", "Latitude"]].isna().any().any():
        raise ValueError("Some counties could not be matched to coordinates.")

    scenario_frames = []
    for label, code in SCENARIOS.items():
        subset = socioeconomic.loc[socioeconomic["scenario"] == label].reset_index(drop=True)
        matched = nearest_raster_rows(subset, raster_by_scenario[code])
        scenario_frames.append(pd.concat([subset, matched], axis=1))
    combined = pd.concat(scenario_frames, ignore_index=True)
    combined.to_csv(args.output_dir / "county_socio_days.csv", index=False)

    combined = add_ac_trajectory(combined, args.data_dir)
    combined.to_csv(
        args.output_dir / "county_socio_days_with_deltaP.csv", index=False
    )
    final = add_ac_distribution(combined, args.data_dir)
    output_path = args.output_dir / "final_base_dataset.xlsx"
    final.to_excel(output_path, index=False, engine="openpyxl")
    print(f"Final exposure dataset written to {output_path}")


if __name__ == "__main__":
    main()
