"""Convert mean household AC ownership into penetration probabilities."""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("outputs/data/final_base_dataset.xlsx"),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("outputs/data/AC_atleastone_poisson.csv"),
    )
    return parser.parse_args()


def probability_at_least_one(mean_units: pd.Series | np.ndarray) -> np.ndarray:
    """Return P(X >= 1) when household AC units follow Poisson(mean_units)."""
    values = np.asarray(mean_units, dtype=float)
    return np.where(values > 0, 1.0 - np.exp(-values), 0.0)


def main() -> None:
    args = parse_args()
    data = pd.read_excel(args.input)
    required = {"AC_2014", "AC_2060_adjusted"}
    missing = required.difference(data.columns)
    if missing:
        raise ValueError(f"Input table is missing columns: {sorted(missing)}")

    result = data.copy()
    result["P_2014"] = probability_at_least_one(result["AC_2014"])
    result["P_2060"] = probability_at_least_one(result["AC_2060_adjusted"])

    args.output.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(args.output, index=False, encoding="utf-8-sig")
    print(f"Wrote {len(result):,} rows to {args.output}")


if __name__ == "__main__":
    main()
