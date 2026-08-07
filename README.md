# Household Cooling Adaptation Code

This repository contains the analysis code associated with the manuscript
**“From comfort to survival: The shifting function of household cooling and the adaptation trap in mild climates.”**

The scripts cover heatwave identification, construction of county-level exposure data, projected air-conditioning (AC) ownership, mortality and health-benefit calculations, AC-stock projections, cost–benefit analysis, sensitivity analyses, and the figures derived from those results.

## Repository structure

```text
.
├── 01_heatwave_calculation.py
├── 02_build_exposure_dataset.py
├── 03_ac_penetration.py
├── 04_mortality_and_health_benefits.py
├── 05_ac_stock_projection.py
├── 06_cost_benefit_analysis.py
├── 07_vsl_sensitivity.py
├── 08_ac_protection_sensitivity.py
├── 09_cost_sensitivity.py
├── 10_gcm_aei_sensitivity.R
├── 11_health_inequality.R
├── 12_ac_stock_benchmark.py
├── 13_adaptation_regression.py
├── data/                 # User-supplied inputs; data files are not versioned
└── outputs/              # Generated tables and figures; not versioned
```

## Script guide

| Script | Purpose | Position in workflow |
|---|---|---|
| `01_heatwave_calculation.py` | Calculate grid-cell heatwave days and events using local percentile thresholds. | Run once for each SSP. |
| `02_build_exposure_dataset.py` | Combine GCM results with climate-driven AC changes, mortality, household, and AC-distribution inputs. | After script 01. |
| `03_ac_penetration.py` | Convert mean household AC ownership into the probability of owning at least one unit using a Poisson model. | After script 02. |
| `04_mortality_and_health_benefits.py` | Estimate heatwave mortality with and without AC adaptation and create health/electricity summaries and figures. | After script 03 and provision of the cooling-electricity input. |
| `05_ac_stock_projection.py` | Disaggregate provincial AC stocks to counties and aggregate adjusted future stocks. | After script 02. |
| `06_cost_benefit_analysis.py` | Calculate capital and energy costs, dynamic VSL benefits, benefit–cost ratios, and related figures. | After scripts 04 and 05. |
| `07_vsl_sensitivity.py` | Compare unit costs with alternative VSL specifications. | After script 06. |
| `08_ac_protection_sensitivity.py` | Vary AC protection effectiveness and excess-risk decay. | After script 03. |
| `09_cost_sensitivity.py` | Decompose costs and vary the discount rate and VSL specification. | After script 06. |
| `10_gcm_aei_sensitivity.R` | Summarize adaptation-exposure-index results across GCMs. | After generation of AEI scenario tables. |
| `11_health_inequality.R` | Calculate and plot provincial mortality-benefit inequality. | After script 04. |
| `12_ac_stock_benchmark.py` | Compare modelled and observed provincial AC stocks in 2020. | Independent consistency check. |
| `13_adaptation_regression.py` | Run the provincial adaptation-trap robustness regression. | After scripts 03 and 05. |

Scripts 01–03, 05, and 07–13 provide command-line options; run a script with `--help` to see them. Scripts 04 and 06 preserve the sequential analysis used for the manuscript and should be run from the repository root.

## Software requirements

- Python 3.10 or later
- R 4.0 or later
- Tested workflow inputs use CSV, Excel, GeoJSON, GeoTIFF, and NetCDF formats.

Create a Python environment and install the dependencies:

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Install the required R packages:

```r
install.packages(c(
  "dplyr", "ggplot2", "patchwork", "purrr", "RColorBrewer",
  "readr", "readxl", "scales", "stringr", "tidyr"
))
```

Geospatial Python packages may be easier to install with Conda on systems where compiled geospatial libraries are unavailable.

## Running the main workflow

Place the required input files under `data/` as described in [`data/README.md`](data/README.md). All paths are relative, so no source-code edits are needed for local directories.

From the repository root, calculate heatwave metrics for the three scenarios:

```bash
python 01_heatwave_calculation.py --ssp 126
python 01_heatwave_calculation.py --ssp 245
python 01_heatwave_calculation.py --ssp 585
```

Then run the core data-processing sequence:

```bash
python 02_build_exposure_dataset.py
python 03_ac_penetration.py
python 04_mortality_and_health_benefits.py
python 05_ac_stock_projection.py
python 06_cost_benefit_analysis.py
```

The sensitivity and robustness scripts can be run after their prerequisite outputs have been created. Generated files are written under `outputs/data/` and `outputs/figures/`.

## Data and code availability

This repository distributes analysis code only. Raw mortality records and other restricted or licensed inputs are not included. Access to those inputs is governed by the relevant data providers and by the data-availability statement in the manuscript. The repository therefore documents the expected schemas and filenames without redistributing protected data.

The custom Python and R code used for the reported analysis is included here. The core source code of the proprietary IMED|TEC model is not included and is available from the corresponding author upon reasonable request. Model-derived inputs required by these scripts should be placed in `data/` using the filenames documented in [`data/README.md`](data/README.md).

## License

The code is released under the MIT License; see [`LICENSE`](LICENSE).
