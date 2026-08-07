"""Compare modelled and observed provincial air-conditioner stocks in 2020.

The observed input should contain one row per province and the columns
``province`` (English province name) and ``aircon_per_100_households``.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


HOUSEHOLD_SIZE_2020 = {
    "Beijing": 2.31, "Tianjin": 2.40, "Hebei": 2.75, "Shanxi": 2.52,
    "Inner Mongolia": 2.35, "Liaoning": 2.29, "Jilin": 2.34,
    "Heilongjiang": 2.22, "Shanghai": 2.32, "Jiangsu": 2.60,
    "Zhejiang": 2.35, "Anhui": 2.61, "Fujian": 2.68, "Jiangxi": 2.94,
    "Shandong": 2.70, "Henan": 2.86, "Hubei": 2.65, "Hunan": 2.67,
    "Guangdong": 2.63, "Guangxi": 2.87, "Hainan": 3.06,
    "Chongqing": 2.45, "Sichuan": 2.51, "Guizhou": 2.81,
    "Yunnan": 2.88, "Tibet": 3.19, "Shaanxi": 2.53, "Gansu": 2.77,
    "Qinghai": 2.79, "Ningxia": 2.65, "Xinjiang": 2.81,
}

POPULATION_2020 = {
    "Beijing": 21635196, "Tianjin": 15348173, "Hebei": 77503830,
    "Shanxi": 38024092, "Inner Mongolia": 26237058, "Liaoning": 44933678,
    "Jilin": 27886567, "Heilongjiang": 38734664, "Shanghai": 25042527,
    "Jiangsu": 83377828, "Zhejiang": 59021157, "Anhui": 62993850,
    "Fujian": 40324355, "Jiangxi": 47733202, "Shandong": 100726441,
    "Henan": 101787909, "Hubei": 61048808, "Hunan": 69737901,
    "Guangdong": 117883064, "Guangxi": 51059651, "Hainan": 10024601,
    "Chongqing": 29682602, "Sichuan": 81543077, "Guizhou": 37735142,
    "Yunnan": 49613920, "Tibet": 3283367, "Shaanxi": 39487380,
    "Gansu": 27350661, "Qinghai": 6102395, "Ningxia": 7120993,
    "Xinjiang": 25807923,
}

MODELLED_UNITS_2020 = {
    "Beijing": 18521764.82, "Tianjin": 11233799.13, "Hebei": 41002324.50,
    "Shanxi": 7269628.677, "Inner Mongolia": 1838255.989,
    "Liaoning": 11485236.69, "Jilin": 2316831.195,
    "Heilongjiang": 1933652.348, "Shanghai": 24199986.50,
    "Jiangsu": 70253417.90, "Zhejiang": 54659333.48, "Anhui": 43408874.49,
    "Fujian": 26165143.72, "Jiangxi": 24219075.94,
    "Shandong": 56698594.31, "Henan": 59285652.57, "Hubei": 36737464.42,
    "Hunan": 40650474.53, "Guangdong": 86104454.45,
    "Guangxi": 21700404.81, "Hainan": 5060220.664,
    "Chongqing": 20544317.02, "Sichuan": 38003203.90,
    "Guizhou": 3100325.444, "Yunnan": 925321.3619, "Tibet": 71909.79675,
    "Shaanxi": 15329510.91, "Gansu": 951762.9144, "Qinghai": 56500.4636,
    "Ningxia": 724815.5201, "Xinjiang": 2417615.526,
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--observed",
        type=Path,
        default=Path("data/observed_ac_ownership_2020.csv"),
        help="CSV containing province and aircon_per_100_households columns.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("outputs/ac_stock_benchmark"),
    )
    return parser.parse_args()


def load_observed(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Observed AC ownership file not found: {path}")
    frame = pd.read_csv(path)
    if "province_en" in frame.columns and "province" not in frame.columns:
        frame = frame.rename(columns={"province_en": "province"})
    required = {"province", "aircon_per_100_households"}
    missing = required.difference(frame.columns)
    if missing:
        raise ValueError(f"Missing required observed-data columns: {sorted(missing)}")

    frame = frame.loc[:, list(required)].dropna().copy()
    frame["province"] = frame["province"].astype(str).str.strip()
    duplicate = frame.loc[frame["province"].duplicated(), "province"].tolist()
    if duplicate:
        raise ValueError(f"Duplicate province rows in observed data: {duplicate}")
    expected = set(MODELLED_UNITS_2020)
    missing_provinces = sorted(expected.difference(frame["province"]))
    if missing_provinces:
        raise ValueError(f"Observed data are missing provinces: {missing_provinces}")
    return frame.loc[frame["province"].isin(expected)].copy()


def build_comparison(observed: pd.DataFrame) -> pd.DataFrame:
    observed_lookup = observed.set_index("province")["aircon_per_100_households"]
    records = []
    for province in sorted(MODELLED_UNITS_2020):
        households = POPULATION_2020[province] / HOUSEHOLD_SIZE_2020[province]
        observed_units = observed_lookup[province] / 100 * households
        modelled_units = MODELLED_UNITS_2020[province]
        records.append(
            {
                "province": province,
                "population_2020_persons": POPULATION_2020[province],
                "average_household_size_2020": HOUSEHOLD_SIZE_2020[province],
                "estimated_households_2020": households,
                "observed_ac_per_100_households_2020": observed_lookup[province],
                "observed_ac_units_2020": observed_units,
                "modelled_ac_units_2020": modelled_units,
                "modelled_ac_per_100_households_2020": modelled_units / households * 100,
                "unit_difference_model_minus_observed": modelled_units - observed_units,
                "percent_difference_vs_observed": (modelled_units / observed_units - 1) * 100,
            }
        )
    return pd.DataFrame(records)


def calculate_metrics(result: pd.DataFrame) -> dict[str, float]:
    observed = result["observed_ac_units_2020"]
    modelled = result["modelled_ac_units_2020"]
    errors = modelled - observed
    return {
        "mae": float(np.mean(np.abs(errors))),
        "rmse": float(np.sqrt(np.mean(errors**2))),
        "mape": float(np.mean(np.abs(errors) / observed) * 100),
        "pearson": float(observed.corr(modelled)),
        "spearman": float(observed.rank().corr(modelled.rank())),
    }


def save_figure(result: pd.DataFrame, metrics: dict[str, float], path: Path) -> None:
    fig, ax = plt.subplots(figsize=(7.2, 6.2))
    x = result["observed_ac_units_2020"] / 1e6
    y = result["modelled_ac_units_2020"] / 1e6
    ax.scatter(x, y, color="#2A6F97", edgecolor="white", linewidth=0.5)
    lower = max(min(x.min(), y.min()) * 0.7, 0.01)
    upper = max(x.max(), y.max()) * 1.25
    ax.plot([lower, upper], [lower, upper], "--", color="0.35", linewidth=1)
    ax.set(xscale="log", yscale="log", xlim=(lower, upper), ylim=(lower, upper))
    ax.set_xlabel("Observed AC stock in 2020 (million units)")
    ax.set_ylabel("Modelled AC stock in 2020 (million units)")
    ax.text(
        0.04,
        0.96,
        f"Pearson r = {metrics['pearson']:.3f}\n"
        f"Spearman rho = {metrics['spearman']:.3f}\n"
        f"MAPE = {metrics['mape']:.1f}%",
        transform=ax.transAxes,
        va="top",
    )
    fig.tight_layout()
    fig.savefig(path, dpi=300, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    result = build_comparison(load_observed(args.observed))
    metrics = calculate_metrics(result)

    result.to_csv(
        args.output_dir / "province_ac_stock_benchmark_2020.csv",
        index=False,
        encoding="utf-8-sig",
    )
    save_figure(result, metrics, args.output_dir / "ac_stock_benchmark_2020.png")
    report = (
        "2020 provincial AC stock consistency check\n"
        f"Provinces: {len(result)}\n"
        f"Pearson correlation: {metrics['pearson']:.3f}\n"
        f"Spearman rank correlation: {metrics['spearman']:.3f}\n"
        f"Mean absolute percentage error: {metrics['mape']:.1f}%\n"
        f"Root mean squared error: {metrics['rmse'] / 1e6:.2f} million units\n"
        f"Mean absolute error: {metrics['mae'] / 1e6:.2f} million units\n"
    )
    (args.output_dir / "benchmark_summary.txt").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
