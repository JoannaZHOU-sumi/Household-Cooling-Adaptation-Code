"""Plot unit costs against alternative value-of-statistical-life specifications."""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd


REGION = {
    "Beijing": "North China", "Tianjin": "North China", "Hebei": "North China",
    "Shanxi": "North China", "InnerMongolia": "North China",
    "Liaoning": "Northeast China", "Jilin": "Northeast China",
    "Heilongjiang": "Northeast China", "Shanghai": "East China",
    "Jiangsu": "East China", "Zhejiang": "East China", "Anhui": "East China",
    "Fujian": "East China", "Jiangxi": "East China", "Shandong": "East China",
    "Henan": "Central China", "Hubei": "Central China", "Hunan": "Central China",
    "Guangdong": "South China", "Guangxi": "South China",
    "Chongqing": "Southwest China", "Sichuan": "Southwest China",
    "Guizhou": "Southwest China", "Yunnan": "Southwest China",
    "Shaanxi": "Northwest China", "Gansu": "Northwest China",
    "Ningxia": "Northwest China", "Xinjiang": "Northwest China",
}

REGION_COLOURS = {
    "Northeast China": "#1a94aa", "Northwest China": "#1a5289",
    "North China": "#8e6599", "East China": "#4eaa4d",
    "Central China": "#e4a68e", "Southwest China": "#d71a1a",
    "South China": "#a41a3b",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("outputs/data/full_results_BCR_with_dynamicVSL_bilUSD.xlsx"),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("outputs/figures/unit_cost_vsl_sensitivity.png"),
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    data = pd.read_excel(args.input)
    required = {
        "province_en", "SSP", "delta_TSC_bilUSD_tech", "lives_saved",
        "VSL_dynamic_China_milUSD", "VSL_dynamic_Global_milUSD",
    }
    missing = required.difference(data.columns)
    if missing:
        raise ValueError(f"Input data are missing columns: {sorted(missing)}")
    data = data.loc[~data["province_en"].isin(["Tibet", "Qinghai", "Hainan"])].copy()
    data["unit_cost_milUSD_tech"] = (
        data["delta_TSC_bilUSD_tech"] / data["lives_saved"] * 1000
    )

    vsl = data.loc[
        data["SSP"].astype(str).isin(["245", "SSP245"]),
        ["province_en", "VSL_dynamic_China_milUSD", "VSL_dynamic_Global_milUSD"],
    ].drop_duplicates("province_en")
    costs = data.pivot(
        index="province_en", columns="SSP", values="unit_cost_milUSD_tech"
    ).drop(columns="hist", errors="ignore")
    costs.columns = [f"SSP{str(column).removeprefix('SSP')}" for column in costs.columns]
    required_scenarios = {"SSP126", "SSP245", "SSP585"}
    if not required_scenarios.issubset(costs.columns):
        raise ValueError(f"Unit-cost data must contain scenarios {sorted(required_scenarios)}")
    result = costs.reset_index().merge(vsl, on="province_en", how="left")
    result["VSL_dynamic_US_milUSD"] = (
        9.5 * result["VSL_dynamic_China_milUSD"] / 1.7
    )
    result["min_cost"] = result[["SSP126", "SSP585"]].min(axis=1)
    result["max_cost"] = result[["SSP126", "SSP585"]].max(axis=1)
    result["region"] = result["province_en"].map(REGION)
    result = result.sort_values(["region", "province_en"]).reset_index(drop=True)

    x = range(len(result))
    upper = max(result["max_cost"].max(), result["VSL_dynamic_US_milUSD"].max()) * 1.1
    fig, ax = plt.subplots(figsize=(18, 6))
    ax.fill_between(x, 0, result["VSL_dynamic_China_milUSD"], color="lightgreen", alpha=0.15)
    ax.plot(x, result["VSL_dynamic_China_milUSD"], "--", color="#4CAF50")
    ax.fill_between(
        x, result["VSL_dynamic_China_milUSD"], result["VSL_dynamic_US_milUSD"],
        color="mistyrose", alpha=0.3,
    )
    ax.plot(x, result["VSL_dynamic_Global_milUSD"], "--", color="#FF9800")
    ax.plot(x, result["VSL_dynamic_US_milUSD"], "--", color="#F44336")
    ax.vlines(x, result["min_cost"], result["max_cost"], color="gray", alpha=0.6)
    ax.scatter(
        x, result["SSP245"], c=result["region"].map(REGION_COLOURS),
        edgecolor="black", linewidth=0.5, s=100, zorder=3,
    )
    ax.set_xticks(list(x), result["province_en"], rotation=90)
    ax.set_ylabel("Unit cost (million USD per life saved)")
    ax.set_title("SSP245 unit cost under alternative VSL specifications")
    ax.set_ylim(0, upper)
    fig.tight_layout()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.output, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"VSL sensitivity figure written to {args.output}")


if __name__ == "__main__":
    main()
