"""Evaluate mortality benefits across AC protection and excess-risk decay assumptions."""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input", type=Path, default=Path("outputs/data/AC_atleastone_poisson.csv")
    )
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/data"))
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    data = pd.read_csv(args.input)
    model_columns = [column for column in data.columns if column.startswith("days_")]
    required = {"RR_CDC", "daily_deaths", "P_2014", "P_2060", "Year", "SSP"}
    missing = required.difference(data.columns)
    if missing or not model_columns:
        raise ValueError(
            f"Input is missing columns: {sorted(missing)}; heatwave model columns: {len(model_columns)}"
        )
    args.output_dir.mkdir(parents=True, exist_ok=True)

    efficiencies = [0.35, 0.50, 0.65, 0.80, 1.0]
    excess_risk_decays = [0.0, 0.10, 0.20]
    summaries = []
    for decay in excess_risk_decays:
        for efficiency in efficiencies:
            result = data.copy()
            no_adaptation_columns = []
            adapted_columns = []
            benefit_columns = []
            current_risk = result["RR_CDC"] * (1 - decay)
            for day_column in model_columns:
                model = day_column.removeprefix("days_")
                no_adaptation = result["daily_deaths"] * current_risk * result[day_column]
                denominator = 1 - result["P_2014"] * efficiency
                adapted = no_adaptation * (1 - result["P_2060"] * efficiency) / denominator
                result[f"deaths_noadap_{model}"] = no_adaptation
                result[f"deaths_ac_{model}"] = adapted
                result[f"benefit_AC_{model}"] = no_adaptation - adapted
                no_adaptation_columns.append(f"deaths_noadap_{model}")
                adapted_columns.append(f"deaths_ac_{model}")
                benefit_columns.append(f"benefit_AC_{model}")
            result["mean_noadap"] = result[no_adaptation_columns].mean(axis=1)
            result["mean_ac"] = result[adapted_columns].mean(axis=1)
            result["mean_benefit"] = result[benefit_columns].mean(axis=1)
            result["benefit_rate"] = np.where(
                result["mean_noadap"] != 0,
                result["mean_benefit"] / result["mean_noadap"],
                np.nan,
            )
            output = args.output_dir / (
                f"deaths_benefit_2060_gamma_{int(efficiency * 100)}_"
                f"erdecay_{int(decay * 100)}.csv"
            )
            result.to_csv(output, index=False, encoding="utf-8-sig")

            year_2060 = result.loc[pd.to_numeric(result["Year"], errors="coerce") == 2060]
            scenarios = pd.to_numeric(year_2060["SSP"], errors="coerce")
            for scenario in (126, 245, 585):
                subset = year_2060.loc[scenarios == scenario]
                total_no_adaptation = subset["mean_noadap"].sum()
                total_benefit = subset["mean_benefit"].sum()
                summaries.append(
                    {
                        "SSP": scenario,
                        "ER_Decay": f"{int(decay * 100)}%",
                        "AC_Effectiveness": f"{int(efficiency * 100)}%",
                        "NoAdap_Deaths": round(total_no_adaptation),
                        "Avoided_Deaths": round(total_benefit),
                        "National_Benefit_Rate(%)": round(
                            total_benefit / total_no_adaptation * 100, 2
                        ) if total_no_adaptation > 0 else np.nan,
                    }
                )

    summary = pd.DataFrame(summaries).sort_values(
        ["SSP", "ER_Decay", "AC_Effectiveness"]
    )
    summary_path = args.output_dir / "dual_sensitivity_summary.csv"
    summary.to_csv(summary_path, index=False)
    print(f"Dual sensitivity summary written to {summary_path}")


if __name__ == "__main__":
    main()
