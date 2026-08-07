"""Calculate grid-cell heatwave days and events using local thresholds."""

from __future__ import annotations

import argparse
import logging
import re
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr


DEFAULT_BOUNDS = (73.5, 135.0, 18.0, 53.5)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ssp", default="126", choices=("126", "245", "585"))
    parser.add_argument("--start-year", type=int, default=2060)
    parser.add_argument("--end-year", type=int, default=2065)
    parser.add_argument("--min-duration", type=int, default=2)
    parser.add_argument("--percentile", type=float, default=0.99)
    parser.add_argument(
        "--climate-dir",
        type=Path,
        default=Path("data/climate"),
        help="Directory containing bias-adjusted daily maximum-temperature NetCDF files.",
    )
    parser.add_argument(
        "--thresholds",
        type=Path,
        default=Path("data/thresholds/threshold_SSPhist_2000_2014_0.99.xlsx"),
        help="Grid-cell threshold table used by the manuscript analysis.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("outputs/data/model_results"),
    )
    parser.add_argument("--temperature-variable", default="Tmax_daily")
    parser.add_argument("--lon-min", type=float, default=DEFAULT_BOUNDS[0])
    parser.add_argument("--lon-max", type=float, default=DEFAULT_BOUNDS[1])
    parser.add_argument("--lat-min", type=float, default=DEFAULT_BOUNDS[2])
    parser.add_argument("--lat-max", type=float, default=DEFAULT_BOUNDS[3])
    return parser.parse_args()


def count_heatwave_events(
    temperature: np.ndarray,
    threshold: float,
    min_duration: int = 2,
) -> tuple[int, int]:
    """Return total heatwave days and the number of qualifying events."""
    exceedance = np.asarray(temperature) >= threshold
    total_days = 0
    event_count = 0
    index = 0
    while index < exceedance.size:
        if not exceedance[index]:
            index += 1
            continue
        streak = 1
        while index + streak < exceedance.size and exceedance[index + streak]:
            streak += 1
        if streak >= min_duration:
            total_days += streak
            event_count += 1
        index += streak
    return total_days, event_count


def model_name_from_path(path: Path) -> str:
    match = re.search(r"_(?P<model>[^_]+)_ssp(?:126|245|585)_", path.stem, re.IGNORECASE)
    if match:
        return match.group("model")
    fields = path.stem.split("_")
    return fields[5] if len(fields) > 5 else path.stem


def load_thresholds(path: Path) -> dict[tuple[float, float], float]:
    thresholds = pd.read_excel(path)
    required = {"Latitude", "Longitude", "Percentile Temperature"}
    missing = required.difference(thresholds.columns)
    if missing:
        raise ValueError(f"Threshold table is missing columns: {sorted(missing)}")
    thresholds = thresholds.copy()
    thresholds["Latitude"] = thresholds["Latitude"].round(1)
    thresholds["Longitude"] = thresholds["Longitude"].round(1)
    return {
        (row["Latitude"], row["Longitude"]): row["Percentile Temperature"]
        for _, row in thresholds.iterrows()
    }


def process_file(
    path: Path,
    threshold_lookup: dict[tuple[float, float], float],
    args: argparse.Namespace,
    year: int,
) -> pd.DataFrame:
    model = model_name_from_path(path)
    records: list[dict[str, object]] = []
    with xr.open_dataset(path, engine="netcdf4") as dataset:
        subset = dataset.sel(
            lat=slice(args.lat_min, args.lat_max),
            lon=slice(args.lon_min, args.lon_max),
        )
        if args.temperature_variable not in subset:
            raise KeyError(
                f"{args.temperature_variable!r} is not present in {path.name}. "
                f"Available variables: {list(subset.data_vars)}"
            )
        for latitude in subset.lat.values:
            for longitude in subset.lon.values:
                latitude_rounded = round(float(latitude), 1)
                longitude_rounded = round(float(longitude), 1)
                threshold = threshold_lookup.get(
                    (latitude_rounded, longitude_rounded), np.nan
                )
                if np.isnan(threshold):
                    continue
                temperature = subset[args.temperature_variable].sel(
                    lat=latitude, lon=longitude
                ).values
                days, events = count_heatwave_events(
                    temperature, threshold, args.min_duration
                )
                records.append(
                    {
                        "Longitude": longitude_rounded,
                        "Latitude": latitude_rounded,
                        "Year": year,
                        "Model": model,
                        "Threshold": threshold,
                        "HighTempDays": days,
                        "HeatwaveEvents": events,
                    }
                )
    return pd.DataFrame.from_records(records)


def main() -> None:
    args = parse_args()
    if args.start_year > args.end_year:
        raise ValueError("--start-year cannot exceed --end-year")
    if args.min_duration < 1:
        raise ValueError("--min-duration must be positive")

    args.output_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=args.output_dir / "heatwave_processing.log",
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    threshold_lookup = load_thresholds(args.thresholds)

    processed = 0
    for year in range(args.start_year, args.end_year + 1):
        pattern = f"*ssp{args.ssp}*_2055_{year}mean.nc"
        files = sorted(args.climate_dir.glob(pattern))
        if not files:
            logging.warning("No files matched %s in %s", pattern, args.climate_dir)
            continue
        for path in files:
            result = process_file(path, threshold_lookup, args, year)
            model = model_name_from_path(path)
            output_path = args.output_dir / f"heatwave_{model}_ssp{args.ssp}_{year}.csv"
            result.to_csv(output_path, index=False)
            logging.info("Wrote %s", output_path)
            processed += 1

    if processed == 0:
        raise FileNotFoundError(
            "No climate files were processed. Check --climate-dir and the filename pattern."
        )
    print(f"Processed {processed} model-year files into {args.output_dir}")


if __name__ == "__main__":
    main()
