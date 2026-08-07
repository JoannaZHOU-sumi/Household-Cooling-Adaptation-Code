"""Decompose costs and evaluate discount-rate and VSL sensitivity."""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd


HISTORICAL_ENERGY_100M_KWH = {
    "Anhui": 103.98, "Beijing": 60.25, "Chongqing": 70.89, "Fujian": 125.03,
    "Gansu": 0.49, "Guangdong": 437.03, "Guangxi": 88.12, "Guizhou": 1.91,
    "Hainan": 17.97, "Hebei": 97.13, "Heilongjiang": 1.24, "Henan": 133.02,
    "Hubei": 111.81, "Hunan": 116.28, "InnerMongolia": 1.12, "Jiangsu": 232.63,
    "Jiangxi": 73.27, "Jilin": 0.92, "Liaoning": 6.21, "Ningxia": 0.34,
    "Qinghai": 0.01, "Shaanxi": 34.34, "Shandong": 122.73, "Shanghai": 109.88,
    "Shanxi": 7.02, "Sichuan": 77.89, "Tianjin": 29.49, "Tibet": 0.01,
    "Xinjiang": 1.47, "Yunnan": 0.22, "Zhejiang": 214.97,
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input", type=Path, default=Path("outputs/data/full_results_BCR_dynamicVSL.xlsx")
    )
    parser.add_argument(
        "--output", type=Path, default=Path("outputs/data/CBA_decomposition_sensitivity.xlsx")
    )
    return parser.parse_args()


def capital_recovery_factor(rate: float, years: int = 10) -> float:
    return rate * (1 + rate) ** years / ((1 + rate) ** years - 1)


def main() -> None:
    args = parse_args()
    data = pd.read_excel(args.input)
    required = {
        "province_en", "SSP", "TSC_hist", "capital_cost_milUSD",
        "energy_cost_milUSD_tech", "delta_TSC_milUSD_tech", "BCR_tech",
        "Benefit_milUSD", "BCR_tech_global", "Benefit_milUSD_global",
    }
    missing = required.difference(data.columns)
    if missing:
        raise ValueError(f"Input data are missing columns: {sorted(missing)}")
    data = data.loc[pd.to_numeric(data["SSP"], errors="coerce").isin([126, 245, 585])].copy()

    energy_price_million_usd_per_100m_kwh = 4367987.2 / 1e8 * 100
    data["energy_cost_hist_milUSD"] = (
        data["province_en"].map(HISTORICAL_ENERGY_100M_KWH)
        * energy_price_million_usd_per_100m_kwh
    )
    data["capital_cost_hist_milUSD"] = data["TSC_hist"] - data["energy_cost_hist_milUSD"]
    data["Marginal_Cap_Cost_15"] = data["capital_cost_milUSD"] - data["capital_cost_hist_milUSD"]
    data["Marginal_Eng_Cost"] = data["energy_cost_milUSD_tech"] - data["energy_cost_hist_milUSD"]
    data["Cost_Pct_from_Capital(%)"] = data["Marginal_Cap_Cost_15"] / data["delta_TSC_milUSD_tech"] * 100
    data["Cost_Pct_from_Energy(%)"] = data["Marginal_Eng_Cost"] / data["delta_TSC_milUSD_tech"] * 100

    ratio = capital_recovery_factor(0.05) / capital_recovery_factor(0.15)
    data["Marginal_Cap_Cost_05"] = data["Marginal_Cap_Cost_15"] * ratio
    data["delta_TSC_milUSD_tech_DR5"] = data["Marginal_Cap_Cost_05"] + data["Marginal_Eng_Cost"]
    data["BCR_Base(15%DR_ChinaVSL)"] = data["BCR_tech"]
    data["BCR_Sens1(5%DR_ChinaVSL)"] = data["Benefit_milUSD"] / data["delta_TSC_milUSD_tech_DR5"]
    data["BCR_Sens2(15%DR_GlobalVSL)"] = data["BCR_tech_global"]
    data["BCR_Combined(5%DR_GlobalVSL)"] = data["Benefit_milUSD_global"] / data["delta_TSC_milUSD_tech_DR5"]

    columns = [
        "province_en", "SSP", "Marginal_Cap_Cost_15", "Marginal_Eng_Cost",
        "Cost_Pct_from_Capital(%)", "Cost_Pct_from_Energy(%)",
        "BCR_Base(15%DR_ChinaVSL)", "BCR_Sens1(5%DR_ChinaVSL)",
        "BCR_Sens2(15%DR_GlobalVSL)", "BCR_Combined(5%DR_GlobalVSL)",
    ]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    data[columns].to_excel(args.output, index=False)
    print(f"Cost sensitivity results written to {args.output}")


if __name__ == "__main__":
    main()
