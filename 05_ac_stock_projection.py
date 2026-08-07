"""Disaggregate provincial AC-stock projections to counties and aggregate results."""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--input-dir", type=Path, default=Path("outputs/data"))
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/data"))
    return parser.parse_args()


def require_columns(frame: pd.DataFrame, columns: set[str], label: str) -> None:
    missing = columns.difference(frame.columns)
    if missing:
        raise ValueError(f"{label} is missing required columns: {sorted(missing)}")


def main() -> None:
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    population = pd.read_excel(args.data_dir / "pop_in_the_year.xlsx").rename(
        columns={"year": "Year", "Nearest_District": "District"}
    )
    base = pd.read_excel(args.input_dir / "final_base_dataset.xlsx")
    merge_keys = ["Year", "province_en", "District", "SSP"]
    require_columns(
        population,
        set(merge_keys + ["pop_in_2019", "pop_in_year"]),
        "Population projections",
    )
    require_columns(base, set(merge_keys + ["scenario", "value"]), "Base dataset")

    for column in ("Year", "SSP"):
        population[column] = population[column].astype(str)
        base[column] = base[column].astype(str)
    for column in ("province_en", "District"):
        population[column] = population[column].astype(str).str.strip()
        base[column] = base[column].astype(str).str.strip()

    population = population[
        merge_keys + ["pop_in_2019", "pop_in_year"]
    ]
    final = base.merge(
        population, on=merge_keys, how="left", validate="many_to_one"
    )
    if final["pop_in_year"].isna().any():
        count = int(final["pop_in_year"].isna().sum())
        raise ValueError(f"Population projections were not matched for {count} rows.")
    final.to_excel(args.output_dir / "final_socioecon_dataset.xlsx", index=False)

    province_population = (
        final.groupby(["SSP", "province_en"], as_index=False)["pop_in_year"]
        .sum()
        .rename(columns={"pop_in_year": "pop_p_in_year"})
    )
    province_population.rename(columns={"pop_p_in_year": "pop"}).to_excel(
        args.output_dir / "pop_provincial_2060.xlsx", index=False
    )
    final = final.merge(
        province_population,
        on=["SSP", "province_en"],
        how="left",
        validate="many_to_one",
    )
    if (final["pop_p_in_year"] <= 0).any():
        raise ValueError("At least one province-scenario has non-positive population.")
    final.to_excel(args.output_dir / "ac_quantity.xlsx", index=False)

    provincial_stock = pd.read_excel(
        args.data_dir / "ac_quantity_originalfromJiang.xlsx"
    )
    require_columns(
        provincial_stock,
        {"scenario", "province_en", 2014, 2060},
        "Provincial AC-stock projections",
    )
    historical_stock = (
        provincial_stock[["province_en", 2014]]
        .drop_duplicates("province_en")
        .rename(columns={2014: "acq_prov_adjusted"})
    )
    historical_stock["SSP"] = "hist"
    provincial_stock = provincial_stock[["scenario", "province_en", 2060]].rename(
        columns={2060: "acq_prov"}
    )
    final = final.merge(
        provincial_stock,
        on=["scenario", "province_en"],
        how="left",
        validate="many_to_one",
    )
    if final["acq_prov"].isna().any():
        count = int(final["acq_prov"].isna().sum())
        raise ValueError(f"Provincial AC stocks were not matched for {count} rows.")

    final["county_population_weight"] = final["pop_in_year"] / final["pop_p_in_year"]
    final["acq_county"] = final["county_population_weight"] * final["acq_prov"]
    final["acq_county_adjusted"] = final["acq_county"] * final["value"]
    if not np.isfinite(final["acq_county_adjusted"]).all():
        raise ValueError("Adjusted county AC stocks contain non-finite values.")
    final.to_excel(args.output_dir / "ac_quantity_with_county.xlsx", index=False)

    province = (
        final.groupby(["SSP", "province_en"], as_index=False)["acq_county_adjusted"]
        .sum()
        .rename(columns={"acq_county_adjusted": "acq_prov_adjusted"})
    )
    output_path = args.output_dir / "ac_quantity_province.xlsx"
    province.to_excel(output_path, index=False)
    province_with_history = pd.concat(
        [province, historical_stock[["SSP", "province_en", "acq_prov_adjusted"]]],
        ignore_index=True,
    )
    province_with_history.to_excel(
        args.output_dir / "ac_quantity_province_with2014.xlsx", index=False
    )
    print(f"Adjusted provincial AC stocks written to {output_path}")


if __name__ == "__main__":
    main()
