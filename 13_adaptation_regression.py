"""Run the provincial adaptation-trap robustness regression."""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf


SCENARIO_MAP = {
    "SSP1": "SSP126",
    "SSP2": "SSP245",
    "SSP5": "SSP585",
    "SSP126": "SSP126",
    "SSP245": "SSP245",
    "SSP585": "SSP585",
}

PROVINCE_MAP = {
    "安徽": "Anhui", "北京": "Beijing", "重庆": "Chongqing",
    "福建": "Fujian", "甘肃": "Gansu", "广东": "Guangdong",
    "广西": "Guangxi", "贵州": "Guizhou", "海南": "Hainan",
    "河北": "Hebei", "黑龙": "Heilongjiang", "河南": "Henan",
    "湖北": "Hubei", "湖南": "Hunan", "内蒙": "InnerMongolia",
    "江苏": "Jiangsu", "江西": "Jiangxi", "吉林": "Jilin",
    "辽宁": "Liaoning", "宁夏": "Ningxia", "青海": "Qinghai",
    "陕西": "Shaanxi", "山东": "Shandong", "上海": "Shanghai",
    "山西": "Shanxi", "四川": "Sichuan", "天津": "Tianjin",
    "西藏": "Tibet", "新疆": "Xinjiang", "云南": "Yunnan",
    "浙江": "Zhejiang",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ac", type=Path, default=Path("outputs/data/AC_atleastone_poisson.csv"))
    parser.add_argument("--gdp", type=Path, default=Path("data/SSPs_GDP_Prov_v2.xlsx"))
    parser.add_argument(
        "--cdd",
        type=Path,
        default=Path("outputs/data/final_socioecon_dataset.xlsx"),
    )
    parser.add_argument(
        "--output-data",
        type=Path,
        default=Path("outputs/data/final_regression_data.csv"),
    )
    parser.add_argument(
        "--output-summary",
        type=Path,
        default=Path("outputs/data/adaptation_regression_summary.txt"),
    )
    return parser.parse_args()


def normalise_scenario(series: pd.Series) -> pd.Series:
    labels = series.astype(str).str.upper().str.replace("-", "", regex=False)
    return labels.map(SCENARIO_MAP)


def require_columns(frame: pd.DataFrame, columns: set[str], label: str) -> None:
    missing = columns.difference(frame.columns)
    if missing:
        raise ValueError(f"{label} is missing required columns: {sorted(missing)}")


def prepare_ac(path: Path) -> pd.DataFrame:
    frame = pd.read_csv(path)
    require_columns(frame, {"province_en", "scenario", "P_2014", "P_2060"}, "AC data")
    frame["SSP"] = normalise_scenario(frame["scenario"])
    if frame["SSP"].isna().any():
        unknown = sorted(frame.loc[frame["SSP"].isna(), "scenario"].astype(str).unique())
        raise ValueError(f"Unrecognised AC scenarios: {unknown}")
    return (
        frame.groupby(["province_en", "SSP"], as_index=False)[["P_2014", "P_2060"]]
        .mean()
    )


def map_provinces(series: pd.Series) -> pd.Series:
    return series.astype(str).str.strip().str[:2].map(PROVINCE_MAP)


def prepare_gdp(path: Path) -> pd.DataFrame:
    baseline = pd.read_excel(path, sheet_name="2016")
    if baseline.shape[1] < 2:
        raise ValueError("The 2016 GDP sheet must contain province and GDP columns.")
    baseline = baseline.iloc[:, :2].copy()
    baseline.columns = ["province_cn", "GDP_2016"]
    baseline["province_en"] = map_provinces(baseline["province_cn"])
    baseline = baseline.dropna(subset=["province_en"])[["province_en", "GDP_2016"]]

    future_frames = []
    for sheet_name, scenario in (("SSP1", "SSP126"), ("SSP2", "SSP245"), ("SSP5", "SSP585")):
        frame = pd.read_excel(path, sheet_name=sheet_name)
        year_column = 2060 if 2060 in frame.columns else "2060"
        if year_column not in frame.columns:
            raise ValueError(f"GDP sheet {sheet_name} does not contain a 2060 column.")
        future = pd.DataFrame(
            {
                "province_cn": frame.iloc[:, 0],
                "GDP_2060": pd.to_numeric(frame[year_column], errors="coerce"),
            }
        )
        future["province_en"] = map_provinces(future["province_cn"])
        future["SSP"] = scenario
        future_frames.append(future.dropna(subset=["province_en"])[["province_en", "SSP", "GDP_2060"]])

    future = pd.concat(future_frames, ignore_index=True)
    return future.merge(baseline, on="province_en", how="left", validate="many_to_one")


def prepare_cdd(path: Path) -> pd.DataFrame:
    frame = pd.read_excel(path)
    require_columns(frame, {"province_en", "scenario", "value"}, "CDD data")
    frame["SSP"] = normalise_scenario(frame["scenario"])
    if frame["SSP"].isna().any():
        unknown = sorted(frame.loc[frame["SSP"].isna(), "scenario"].astype(str).unique())
        raise ValueError(f"Unrecognised CDD scenarios: {unknown}")
    return (
        frame.groupby(["province_en", "SSP"], as_index=False)["value"]
        .mean()
        .rename(columns={"value": "CDD_Ratio"})
    )


def main() -> None:
    args = parse_args()
    for input_path in (args.ac, args.gdp, args.cdd):
        if not input_path.exists():
            raise FileNotFoundError(f"Input file not found: {input_path}")

    final = prepare_ac(args.ac).merge(
        prepare_gdp(args.gdp), on=["province_en", "SSP"], how="inner", validate="one_to_one"
    )
    final = final.merge(
        prepare_cdd(args.cdd), on=["province_en", "SSP"], how="inner", validate="one_to_one"
    )
    final["Delta_AC"] = final["P_2060"] - final["P_2014"]
    valid = (final["GDP_2016"] > 0) & (final["GDP_2060"] > 0)
    final = final.loc[valid].dropna().copy()
    final["Delta_logGDP"] = np.log(final["GDP_2060"]) - np.log(final["GDP_2016"])
    if len(final) < 5:
        raise ValueError(f"Only {len(final)} complete observations remain after merging inputs.")

    model = smf.ols(
        "Delta_AC ~ CDD_Ratio + Delta_logGDP + P_2014", data=final
    ).fit(cov_type="HC3")
    args.output_data.parent.mkdir(parents=True, exist_ok=True)
    args.output_summary.parent.mkdir(parents=True, exist_ok=True)
    final.to_csv(args.output_data, index=False)
    args.output_summary.write_text(model.summary().as_text(), encoding="utf-8")
    print(model.summary())


if __name__ == "__main__":
    main()
