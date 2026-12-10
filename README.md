# Household Cooling Adaptation Code

This repository contains the analysis of household air conditioning (AC), heat-related mortality, cooling electricity use and direct costs in China. The county-level analysis covers 2,456 counties in 28 provinces under SSP126, SSP245 and SSP585, using daily mean temperatures from 21 climate models.

## Analysis scenarios

| Scenario | Days used to estimate mortality | Days eligible for protection from additional AC adoption |
| --- | --- | --- |
| M2 (main analysis) | June–September days above 22°C that reach a county heat-risk threshold | Eligible risk days above 26°C |
| M1 | Same four heat-risk grades and temperature floor as M2 | All eligible risk days |
| S1 | Year-round heatwave events with at least two consecutive days at or above the local 99th percentile of daily mean temperature | All event days |

The reference case holds AC coverage at its 2014 level. Mortality protection is avoided deaths divided by reference deaths. Figure 2 orders counties by their increase in AC coverage from 2014 to 2060. The energy analysis reports projected 2060 cooling electricity per additional death avoided. The cost-offset ratio divides the value of avoided deaths by annual additional direct costs. The China VSL calculation uses a 2020 baseline of US$1.70 million, national GDP per capita of RMB 73,338 and an income elasticity of 0.5.

## Set up

Run the commands from the repository root in a Python environment. Install the analysis and plotting packages with `python -m pip install -r requirements.txt`. The temperature settings are in [settings.json](settings.json).

Place the prepared study files in the following locations relative to the repository root. The manuscript’s Data availability statement gives access information for the source datasets. The proprietary IMED|TEC model code is available from the corresponding author upon reasonable request.

| Location | Prepared inputs |
| --- | --- |
| `inputs/` | `Heat_Health_Warning.xlsx` (county thresholds and national excess risks), `graded_ER_original.csv` (risk estimates and uncertainty limits) |
| `inputs/` | `county_locations.csv`, `county_population.csv`, `future_daily_baseline_2060.csv`, `AC_atleastone_poisson.csv` |
| `inputs/` | `economic_reference.csv`, `electricity_reference.csv`, `original_province_AC_axis.csv`, `historical_electricity.json` |
| `inputs/daily_manifest.json` and `inputs/daily_tmean/` | Model list and 63 files named `SSP{ssp}_{model}.npz`. Each file contains county codes, matched grid coordinates, month, daily mean temperature in kelvin and the local P99 threshold in kelvin. |
| `maps/` | Figure 1 uses `中国_省.geojson` and `china_county/中国_县.geojson`. |

## Run the analysis

```shell
python code/0_run_all_main_and_sensitivity.py
```

The driver runs stages 1.1–1.8 for exposure, county inputs, AC coverage, mortality, electricity and costs. Results are written to `results/M2/`, `results/M1/` and `results/S1/`. Figure 3 electricity totals are written to `results/common/figure3_electricity_unchanged.csv`.

Run `python code/supplementary_table_13b.py` after the main analysis to generate `results/supplementary_table_13b.csv`. It compares provincial reference deaths for warning level 3, daily mean-temperature heatwaves and daily maximum-temperature heatwaves. The maximum-temperature calculation uses the model-specific event-day counts in `AC_atleastone_poisson.csv`.

## Draw the figures

Run the desired figure scripts after the main analysis.

```shell
python code/1.4a_Figure1.py
python code/1.4b_Figure1_sensitivity.py
python code/1.4c_Figure2.py
python code/1.5a_Figure4.py
python code/1.6a_Figure5.py
```

Figures and their plotting tables are saved under `figures/`. For the version of Figure 2 with the 21°C and 23°C sensitivity ranges, run the following after `1.4c_Figure2.py`.

```shell
python code/2_absolute_floor_sensitivity.py
python code/1.4d_Figure2_floor_sensitivity.py
```

## Propagate uncertainty

After the main analysis and `1.4c_Figure2.py`, run these two scripts in order. The first combines excess-risk draws with climate-model variation and checks the point estimates against the Figure 2 table. The second carries those draws into the economic results.

```shell
python code/7_ER_GCM_uncertainty.py
python code/1.9_Uncertainty_economics.py
```

Outputs are saved under `results/uncertainty_ER_GCM_20261113/` and `results/uncertainty_economics/`.

The [August 2026 workflow](https://github.com/JoannaZHOU-sumi/Household-Cooling-Adaptation-Code/tree/1ef00228cec0de39f7956c45fa6205b0061d3142) contains the earlier daily maximum-temperature analysis and the scripts for AC stock projections and benchmarking.
