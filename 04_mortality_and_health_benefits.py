"""Estimate heatwave mortality, avoided deaths, and related summary indicators."""

from pathlib import Path

Path("outputs/data").mkdir(parents=True, exist_ok=True)
Path("outputs/figures").mkdir(parents=True, exist_ok=True)

import pandas as pd
import numpy as np


df = pd.read_csv(r"outputs/data/AC_atleastone_poisson.csv")



day_model_cols = [col for col in df.columns if col.startswith('days_')]

for day_col in day_model_cols:
    model_name = day_col.replace('days_', '')  
    
    
    df[f'deaths_noadap_{model_name}'] = df['daily_deaths'] * df['RR_CDC'] * df[day_col]
    
    
    df[f'deaths_ac_{model_name}'] = (
        df['daily_deaths'] * df['RR_CDC'] * df[day_col] * (1 - df['P_2060']) / (1 - df['P_2014'])
    )
    
    
    df[f'benefit_AC_{model_name}'] = (
        df[f'deaths_noadap_{model_name}'] - df[f'deaths_ac_{model_name}']
    )

deaths_noadap_cols = [f'deaths_noadap_{col.replace("days_", "")}' for col in day_model_cols]
deaths_ac_cols = [f'deaths_ac_{col.replace("days_", "")}' for col in day_model_cols]
benefit_cols = [f'benefit_AC_{col.replace("days_", "")}' for col in day_model_cols]

cols_to_keep = [
    'mcode_county', 'Province', 'province_en', 'City', 'District',
    'province_cnshort', 'scenario', 'Year', 'SSP'
] + deaths_noadap_cols + deaths_ac_cols + benefit_cols

df_new = df[cols_to_keep].copy()


df_new['mean_noadap'] = df_new[deaths_noadap_cols].mean(axis=1)
df_new['mean_ac'] = df_new[deaths_ac_cols].mean(axis=1)
df_new['mean_benefit'] = df_new[benefit_cols].mean(axis=1)
df_new['benefit_rate'] = df_new['mean_benefit'] / df_new['mean_noadap'] 


output_path = r"outputs/data/deaths_with_ACbenefit_2060.csv"
df_new.to_csv(output_path, index=False, encoding='utf-8-sig')
print(f"Mortality results written to {output_path}")



# -*- coding: utf-8 -*-
import geopandas as gpd
import pandas as pd
import matplotlib.pyplot as plt
import cartopy.crs as ccrs
import matplotlib.colors as mcolors
from matplotlib.patches import FancyBboxPatch
from matplotlib.patches import Polygon


county_geo_path = r"data/geospatial/china_counties.geojson"
df_data_path = r"outputs/data/deaths_with_ACbenefit_2060.csv"

gdf_county = gpd.read_file(county_geo_path)
df_data = pd.read_csv(df_data_path)
df_data["gb"] = (df_data["mcode_county"] + 156000000).astype(str)
gdf_county["gb"] = gdf_county["gb"].astype(str)
gdf_county = gdf_county.merge(df_data, on="gb", how="left")

province_geo_path = r"data/geospatial/china_provinces.geojson"
gdf_province = gpd.read_file(province_geo_path)
gdf_lines = gdf_province[gdf_province.geometry.type.isin(["LineString", "MultiLineString"])]
gdf_polygons = gdf_province[gdf_province.geometry.type.isin(["Polygon", "MultiPolygon"])]

scenarios = [126, 245, 585]


proj = ccrs.LambertConformal(central_longitude=105, central_latitude=35,
                             standard_parallels=(25, 47))
fig, axes = plt.subplots(3, 2, figsize=(12, 16), subplot_kw={'projection': proj})

cmap1 = plt.cm.Reds
cmap2 = plt.cm.RdYlGn
norm1 = plt.Normalize(vmin=0, vmax=50)
norm2 = plt.Normalize(vmin=0.5, vmax=1.0)

def add_north_arrow(ax, x=0.1, y=0.9, width=0.04, height=0.08):
    """Add a black-and-white north arrow to the map."""
    
    ax.text(x, y + 0.01, 'N', transform=ax.transAxes,
            ha='center', va='bottom', fontsize=12, fontweight='bold')
    
    
    left_poly = Polygon(
        [[x, y], [x - width/2, y - height], [x, y - height* 0.8]], 
        transform=ax.transAxes, facecolor='black', edgecolor='black', zorder=10, clip_on=False
    )
    
    right_poly = Polygon(
        [[x, y], [x, y - height * 0.8], [x + width/2, y - height]], 
        transform=ax.transAxes, facecolor='white', edgecolor='black', zorder=10, clip_on=False
    )
    
    ax.add_patch(left_poly)
    ax.add_patch(right_poly)
    

def add_inset_map(fig, ax, gdf_polygons, gdf_lines,
                  extent=[105, 125, 3, 25],
                  width_ax=0.22, height_ax=0.28, pad_ax=0.03,
                  facecolor="white", edgecolor="black", linewidth=1.0):
    fig.canvas.draw()

    ax_left = 1.0 - pad_ax - width_ax
    ax_bottom = pad_ax

    trans_fig = fig.transFigure.inverted()
    lb_disp = ax.transAxes.transform((ax_left, ax_bottom))
    rt_disp = ax.transAxes.transform((ax_left + width_ax, ax_bottom + height_ax))
    lb_fig = trans_fig.transform(lb_disp)
    rt_fig = trans_fig.transform(rt_disp)

    fig_left = lb_fig[0]
    fig_bottom = lb_fig[1]
    fig_width = rt_fig[0] - lb_fig[0]
    fig_height = rt_fig[1] - lb_fig[1]

    ax_inset = fig.add_axes([fig_left, fig_bottom, fig_width, fig_height],
                            projection=ccrs.PlateCarree())

    ax_inset.set_facecolor(facecolor)
    ax_inset.set_extent(extent, crs=ccrs.PlateCarree())

    ax_inset.add_geometries(gdf_polygons.geometry, crs=ccrs.PlateCarree(),
                            facecolor="none", edgecolor=edgecolor, linewidth=0.5, zorder=2)
    ax_inset.add_geometries(gdf_lines.geometry, crs=ccrs.PlateCarree(),
                            facecolor="none", edgecolor=edgecolor, linewidth=1.0, zorder=3)

    ax_inset.axis("off")

    rect = FancyBboxPatch((0, 0), 1, 1, transform=ax_inset.transAxes,
                          boxstyle="square,pad=0", linewidth=linewidth,
                          edgecolor=edgecolor, facecolor="none", zorder=10, clip_on=False)
    ax_inset.add_patch(rect)

    return ax_inset


titles_mean = {
    126: "(a) SSP126 Without Adaptation",
    245: "(c) SSP245 Without Adaptation",
    585: "(e) SSP585 Without Adaptation"
}
titles_benefit = {
    126: "(b) SSP126 AC Health Benefit (%)",
    245: "(d) SSP245 AC Health Benefit (%)",
    585: "(f) SSP585 AC Health Benefit (%)"
}


for i, ssp in enumerate(scenarios):
    gdf_ssp = gdf_county[gdf_county["SSP"] == ssp]

    
    vals = gdf_ssp["mean_noadap"]
    colors = cmap1(norm1(vals.values))
    colors[np.isnan(vals.values)] = [0.95, 0.95, 0.95, 1]
    colors[vals.values > 50] = [0, 0, 0, 1]

    ax = axes[i, 0]
    ax.set_extent([73, 136, 15, 55], crs=ccrs.PlateCarree())
    gl = ax.gridlines(crs=ccrs.PlateCarree(), draw_labels=True,
                      linewidth=0.5, color="gray", alpha=0.5, linestyle="--")
    gl.top_labels = False
    gl.right_labels = False
    add_north_arrow(ax)
    #add_horizontal_scalebar(ax, length_km=500)
    if i != 2:  
        gl.bottom_labels = False
    gl.xlabel_style = {"size": 7}
    gl.ylabel_style = {"size": 7}

    ax.add_geometries(gdf_ssp.geometry, crs=ccrs.PlateCarree(),
                      facecolor=colors, edgecolor="none", alpha=0.9)
    ax.add_geometries(gdf_polygons.geometry, crs=ccrs.PlateCarree(),
                      facecolor="none", edgecolor="black", linewidth=0.4, zorder=3)
    ax.add_geometries(gdf_lines.geometry, crs=ccrs.PlateCarree(),
                      facecolor="none", edgecolor="black", linewidth=0.8, zorder=4)

    ax.set_title(titles_mean[ssp], fontsize=11, fontweight="bold")
    ax.axis("off")
        

    
    vals2 = gdf_ssp["benefit_rate"]
    colors2 = cmap2(norm2(vals2.values))
    colors2[np.isnan(vals2.values)] = [0.95, 0.95, 0.95, 1]

    ax = axes[i, 1]
    ax.set_extent([73, 136, 15, 55], crs=ccrs.PlateCarree())
    gl = ax.gridlines(crs=ccrs.PlateCarree(), draw_labels=True,
                      linewidth=0.5, color="gray", alpha=0.5, linestyle="--")
    gl.top_labels = False
    gl.right_labels = False
    add_north_arrow(ax)
    #add_horizontal_scalebar(ax, length_km=500)
    if i != 2:
        gl.bottom_labels = False
    gl.xlabel_style = {"size": 7}
    gl.ylabel_style = {"size": 7}

    ax.add_geometries(gdf_ssp.geometry, crs=ccrs.PlateCarree(),
                      facecolor=colors2, edgecolor="none", alpha=0.9)
    ax.add_geometries(gdf_polygons.geometry, crs=ccrs.PlateCarree(),
                      facecolor="none", edgecolor="black", linewidth=0.4, zorder=2)
    ax.add_geometries(gdf_lines.geometry, crs=ccrs.PlateCarree(),
                      facecolor="none", edgecolor="black", linewidth=0.8, zorder=3)

    ax.set_title(titles_benefit[ssp], fontsize=11, fontweight="bold")
    ax.axis("off")


for ax_row in axes:
    for ax in ax_row:
        rect = FancyBboxPatch((0, 0), 1, 1, transform=ax.transAxes,
                              boxstyle="square,pad=0", linewidth=0.8,
                              edgecolor="black", facecolor="none",
                              zorder=10, clip_on=False)
        ax.add_patch(rect)


plt.subplots_adjust(left=0.08, right=0.95, top=0.94, bottom=0.1,
                    wspace=0.15, hspace=-0.3)


bounds = [0, 10, 20, 30, 40, 50, 51]
norm1 = mcolors.BoundaryNorm(boundaries=bounds, ncolors=256)
reds = plt.cm.Reds(np.linspace(0, 1, 256))
newcolors = np.vstack([reds, [0, 0, 0, 1]])
cmap1_extended = mcolors.ListedColormap(newcolors)


left_col = axes[:, 0]
bbox_left = left_col[-1].get_position()
cbar_ax1 = fig.add_axes([
    bbox_left.x0,
    bbox_left.y0 - 0.03,
    bbox_left.width,
    0.015
])
sm1 = plt.cm.ScalarMappable(cmap=cmap1_extended, norm=norm1)
cb1 = fig.colorbar(sm1, cax=cbar_ax1, orientation="horizontal")
cb1.set_label("Heatwave Attributed Excess Deaths (person)", fontsize=10, fontweight="bold")
cb1.ax.tick_params(labelsize=8)
cb1.set_ticks([0, 10, 20, 30, 40, 50, 51])
cb1.set_ticklabels(["0", "10", "20", "30", "40", "50", ">50"])


right_col = axes[:, 1]
bbox_right = right_col[-1].get_position()
cbar_ax2 = fig.add_axes([
    bbox_right.x0,
    bbox_right.y0 - 0.03,
    bbox_right.width,
    0.015
])
sm2 = plt.cm.ScalarMappable(cmap=cmap2, norm=norm2)
cb2 = fig.colorbar(sm2, cax=cbar_ax2, orientation="horizontal")
cb2.set_label("Relative Health Benefits (%)", fontsize=10, fontweight="bold")
cb2.ax.tick_params(labelsize=8)


fig.canvas.draw()
for ax_row in axes:
    for ax in ax_row:
        add_inset_map(fig, ax, gdf_polygons, gdf_lines,
                      extent=[105, 125, 3, 25],
                      width_ax=0.18, height_ax=0.28, pad_ax=0.03)


#output_path = r"outputs/figures/health_withandwithout_ac_vertical.pdf"
#plt.savefig(output_path, format='pdf', bbox_inches='tight')

plt.savefig(r"outputs/figures/health_withandwithout_ac_vertical_0709.png",
            dpi=600, bbox_inches="tight")
plt.show()



import pandas as pd
import numpy as np
file_path = r"outputs/data/deaths_with_ACbenefit_2060.csv"
df = pd.read_csv(file_path)



df_2060 = df[df["Year"] == 2060]


summary_tables = {}


results = {}
for ssp in [126, 245, 585]:
    sub = df_2060[df_2060["SSP"] == ssp]
    
    total_noadap = sub["mean_noadap"].sum()
    total_benefit = sub["mean_benefit"].sum()
    benefit_rate = total_benefit / total_noadap * 100
    
    results[ssp] = {
        "no_adap_total": round(total_noadap, 0),
        "benefit_total": round(total_benefit, 0),
        "benefit_rate": round(benefit_rate, 1)
    }

results

for ssp in [126, 245, 585]:
    sub = (
        df_2060[df_2060["SSP"] == ssp]
        .groupby("Province")
        .agg(
            no_adap_total=("mean_noadap", "sum"),
            adap_deaths=("mean_ac", "sum"),
            benefit_total=("mean_benefit", "sum"),
            benefit_rate=("benefit_rate", "mean")  
        )
        .reset_index()
    )
    
    
    top_noadap = sub.sort_values("no_adap_total", ascending=False).head(5)
    top_noadap["Rank_type"] = "Highest no_adap_total"
    top_noadap["SSP"] = ssp
    
    
    top_acdeaths = sub.sort_values("adap_deaths", ascending=False).head(5)
    top_acdeaths["Rank_type"] = "Highest ac_deaths_total"
    top_acdeaths["SSP"] = ssp
    
    
    top_benefit = sub.sort_values("benefit_rate", ascending=False).head(5)
    top_benefit["Rank_type"] = "Highest benefit_rate"
    top_benefit["SSP"] = ssp
    
    
    down_benefit = sub.sort_values("benefit_rate", ascending=True).head(5)
    down_benefit["Rank_type"] = "Lowest benefit_rate"
    down_benefit["SSP"] = ssp
    
    summary_tables[ssp] = pd.concat([top_noadap, top_acdeaths, top_benefit, down_benefit], ignore_index=True)


final_summary = pd.concat(summary_tables.values(), ignore_index=True)


final_summary.to_excel(r"outputs/data/Top_Provinces_SSP2060.xlsx", index=False)
print("Provincial rankings written to outputs/data/Top_Provinces_SSP2060.xlsx")



import pandas as pd

# -------------------------

# -------------------------
file_path = r"outputs/data/deaths_with_ACbenefit_2060.csv"
df = pd.read_csv(file_path)


df_2060 = df[df["Year"] == 2060]

# -------------------------

# -------------------------
df_health_prov = (
    df_2060.groupby(["province_en", "SSP"], as_index=False)
    .agg(
        lives_saved=("mean_benefit", "sum")  
    )
)



# -------------------------

# -------------------------
out_path = r"outputs/data/Province_AC_lives_saved_2060.csv"
df_health_prov.to_csv(out_path, index=False, encoding='utf-8-sig')
print(f"Provincial mean benefits written to {out_path}")

# -------------------------

# -------------------------

def map_scenario(s):
    s = str(s)
    if s.startswith("SSP1"):
        return 126
    elif s.startswith("SSP2"):
        return 245
    elif s.startswith("SSP5"):
        return 585
    else:
        return None  


energy_file = r"data/provincial_cooling_electricity_and_cost.xlsx"
df_energy = pd.read_excel(energy_file, sheet_name="所有年份的居民制冷用电量")


df_energy = df_energy[["Region", "Scenario", "Electricity", "miltoe", 2060]]


df_energy["SSP"] = df_energy["Scenario"].apply(map_scenario)



import pandas as pd

# -------------------------

# -------------------------
file_path = r"outputs/data/deaths_with_ACbenefit_2060.csv"
df = pd.read_csv(file_path)


df_2060 = df[df["Year"] == 2060]


df_health_prov = (
    df_2060.groupby(["province_en", "SSP"], as_index=False)
    .agg(
        lives_saved=("mean_benefit", "sum"),
        total_deaths=("mean_noadap", "sum")  
    )
)
# -------------------------

# -------------------------
def map_scenario(s):
    s = str(s)
    if s.startswith("SSP1"):
        return 126
    elif s.startswith("SSP2"):
        return 245
    elif s.startswith("SSP5"):
        return 585
    else:
        return None

energy_file = r"data/provincial_cooling_electricity_and_cost.xlsx"
df_energy = pd.read_excel(energy_file, sheet_name="所有年份的居民制冷用电量")


df_energy = df_energy[["Region", "Scenario", "Electricity", "miltoe", 2060]]


df_energy["SSP"] = df_energy["Scenario"].apply(map_scenario)
df_energy["E_kWh100m"] = df_energy[2060] * 116.3

# -------------------------

# -------------------------
df_merge = pd.merge(
    df_health_prov,
    df_energy,
    left_on=["province_en", "SSP"],
    right_on=["Region", "SSP"],
    how="inner"
)

# -------------------------

# -------------------------
unit_price_usd_per_kwh = 4367987.2 / 1e8  

# -------------------------

# -------------------------
df_merge["elec_per_life_saved"] = df_merge["E_kWh100m"] / df_merge["lives_saved"]
df_merge["milusd_per_life_saved"] = df_merge["elec_per_life_saved"] * unit_price_usd_per_kwh * 100
# -------------------------

# -------------------------
out_path = r"outputs/data/provincial_electricity_per_life_saved.csv"
df_merge.to_csv(out_path, index=False, encoding="utf-8-sig")

print(f"Merged electricity and health results written to {out_path}")


# Prepare lives saved per 100,000 population, electricity use per capita,
# and changes in AC penetration for the summary figure.

import pandas as pd
data = pd.read_csv(r'outputs/data/provincial_electricity_per_life_saved.csv')

# Prepare the provincial plotting dataset.

pop = pd.read_excel(r"data/pop_in_the_year.xlsx").rename(columns={"year": "Year"})
pop["SSP"] = (
    pop["SSP"].astype(str).str.upper().replace(
        {"SSP1": "126", "SSP2": "245", "SSP5": "585"}
    )
)
pop["SSP"] = pd.to_numeric(pop["SSP"], errors="coerce")
pop["Year"] = pd.to_numeric(pop["Year"], errors="coerce")
pop = (
    pop.loc[pop["Year"] == 2060]
    .groupby(["province_en", "SSP"], as_index=False)["pop_in_year"]
    .sum()
    .rename(columns={"pop_in_year": "pop"})
)


data = data.merge(pop[['province_en', 'SSP', 'pop']], on=['province_en', 'SSP'], how='left')


data['lives_saved_per_100k'] = data['lives_saved'] / data['pop'] * 100000


missing_pop = data[data['pop'].isna()]
if not missing_pop.empty:
    print("Warning: province-scenario rows not matched in the population table:")
    print(missing_pop[['province_en', 'SSP']])

data['elec_per_capita_kWh'] = data['E_kWh100m'] / data['pop'] * 100000



ac = pd.read_csv(r"outputs/data/AC_atleastone_poisson.csv")
ac_grouped = (
    ac.groupby(['province_en', 'scenario'], as_index=False)
      [['P_2014', 'P_2060']]
      .mean()
)


ac_grouped['SSP'] = ac_grouped['scenario'].map({
    'SSP1': 126,
    'SSP2': 245,
    'SSP5': 585
})

ac_grouped['P_diff'] = ac_grouped['P_2060'] - ac_grouped['P_2014']


data = data.merge(ac_grouped[['province_en', 'SSP', 'P_2014', 'P_2060', 'P_diff']],
                  on=['province_en', 'SSP'],
                  how='left')


missing = data[data['P_diff'].isna()]
if not missing.empty:
    print("Warning: province-scenario rows not matched in the AC data:")
    print(missing[['province_en', 'SSP']])



output_path = r"outputs/data/lives_saved_per100k.xlsx"
data.to_excel(output_path, index=False)

import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

data = pd.read_excel(r"outputs/data/lives_saved_per100k.xlsx")


province_to_index = {
    "Beijing": 0,
    "Tianjin": 1,
    "Hebei": 2,
    "Shanxi": 3,
    "InnerMongolia": 4,
    "Liaoning": 5,
    "Jilin": 6,
    "Heilongjiang": 7,
    "Shanghai": 8,
    "Jiangsu": 9,
    "Zhejiang": 10,
    "Anhui": 11,
    "Fujian": 12,
    "Jiangxi": 13,
    "Shandong": 14,
    "Henan": 15,
    "Hubei": 16,
    "Hunan": 17,
    "Guangdong": 18,
    "Guangxi": 19,
    "Hainan": 20,
    "Chongqing":21,
    "Sichuan": 22,
    "Guizhou": 23,
    "Yunnan": 24,
    "Tibet": 25,
    "Shaanxi": 26,
    "Gansu": 27,
    "Qinghai": 28,
    "Ningxia": 29,
    "Xinjiang": 30
}


data['index'] = data['province_en'].map(province_to_index)
data = data.sort_values(by='index')

province_to_region_mapping = {
    "Beijing": "North China",
    "Tianjin": "North China",
    "Hebei": "North China",
    "Shanxi": "North China",
    "InnerMongolia": "North China",
    "Liaoning": "Northeast China",
    "Jilin": "Northeast China",
    "Heilongjiang": "Northeast China",
    "Shanghai": "East China",
    "Jiangsu": "East China",
    "Zhejiang": "East China",
    "Anhui": "East China",
    "Fujian": "East China",
    "Jiangxi": "East China",
    "Shandong": "East China",
    "Henan": "Central China",
    "Hubei": "Central China",
    "Hunan": "Central China",
    "Guangdong": "South China",
    "Guangxi": "South China",
    "Hainan": "South China",
    "Chongqing": "Southwest China",
    "Sichuan": "Southwest China",
    "Guizhou": "Southwest China",
    "Yunnan": "Southwest China",
    "Tibet": "Southwest China",
    "Shaanxi": "Northwest China",
    "Gansu": "Northwest China",
    "Qinghai": "Northwest China",
    "Ningxia": "Northwest China",
    "Xinjiang": "Northwest China",
    "Taiwan": "South China",  # Taiwan is generally classified as South China but can sometimes be considered separately
    "Macao": "South China",
    "Hong Kong": "South China"
}


data['region'] = data['province_en'].map(province_to_region_mapping)

import matplotlib.colors as mcolors


region_colors = {
    "Northeast China": "#0099B4E5",
    "Northwest China": "#00468BE5",
    "North China": "#925E9FE5",
    "East China": "#42B540E5",
    "Central China": "#FDAF91E5",
    "Southwest China": "#ED0000E5",
    "South China": "#AD002AE5"
}



def add_gray(color, gray_level=0.5, mix_ratio=0.2):
    """Mix a colour with grey to reduce its saturation."""
    rgba = mcolors.to_rgba(color)  
    gray = (gray_level, gray_level, gray_level, 1)  
    mixed = [
        (1 - mix_ratio) * rgba[i] + mix_ratio * gray[i] for i in range(3)
    ]  
    return mcolors.to_hex(mixed)  


region_colors_with_gray = {
    region: add_gray(color, gray_level=0.5, mix_ratio=0.2)  
    for region, color in region_colors.items()
}


region_colors_with_gray


region_colors = {'Northeast China': '#1a94aa',
 'Northwest China': '#1a5289',
 'North China': '#8e6599',
 'East China': '#4eaa4d',
 'Central China': '#e4a68e',
 'Southwest China': '#d71a1a',
 'South China': '#a41a3b'}




exclude_provinces = ["Hainan", "Tibet", "Qinghai"]
data_filtered = data[~data["province_en"].isin(exclude_provinces)].copy()

# =====================

# =====================

scenarios = ["SSP126", "SSP245", "SSP585", "SSP126_Tech", "SSP245_Tech", "SSP585_Tech"]

# ================

# ================
from sklearn.cluster import KMeans
import matplotlib.pyplot as plt

fig, axes = plt.subplots(2, 3, figsize=(16, 12))
axes = axes.flatten()



output_results_path = r"outputs/figures/cluster_results.csv"


all_cluster_results = []


for i, scenario in enumerate(scenarios):
    ax = axes[i]
    df_plot = data_filtered[data_filtered["Scenario"] == scenario].copy()

    
    df_plot = df_plot.sort_values("P_diff", ascending=False)
    
    
    X = df_plot[["elec_per_capita_kWh", "lives_saved_per_100k"]]
    
    
    kmeans = KMeans(n_clusters=3, random_state=0)
    df_plot['cluster'] = kmeans.fit_predict(X)
    
    all_cluster_results.append(df_plot[['province_en', 'Scenario', 'cluster', 'elec_per_capita_kWh', 'lives_saved_per_100k']])

    
    scatter = ax.scatter(
        x=df_plot["elec_per_capita_kWh"],
        y=df_plot["lives_saved_per_100k"],
        s=df_plot["P_diff"] * 1000,
        c=df_plot["region"].map(region_colors),
        alpha=0.7,
        edgecolors='none',     
        zorder=2
    )

    
    sns.regplot(
        x="elec_per_capita_kWh", 
        y="lives_saved_per_100k", 
        data=df_plot, 
        scatter=False,   
        line_kws={'color': 'red', 'lw': 2},  
        ax=ax, 
        ci=None  
    )
    
    
    for _, row in df_plot.iterrows():
        ax.text(
            row["elec_per_capita_kWh"],
            row["lives_saved_per_100k"] + 0.3,  
            row["province_en"],
            fontsize=8,
            ha='center',
            va='bottom',
            color='black',
            zorder=3
            )

    
    ax.set_title(scenario, fontsize=13)
    ax.set_xlabel("Electricity Consumption per Capita (kWh)", fontsize=11)
    ax.set_ylabel("Lives Saved per 100,000 People", fontsize=11)
    ax.set_xlim(-0.1, 1.7)    
    ax.set_ylim(-0.1, 7.2)      
    ax.grid(True, linestyle='--', alpha=0.3)


handles = [plt.Line2D([], [], marker='o', color='w', label=r, markerfacecolor=c, markersize=12) 
           for r, c in region_colors.items()]
fig.legend(handles=handles, title="Region", bbox_to_anchor=(0.98, 0.6), loc='upper left', frameon=False)

plt.tight_layout()
output_path = r"outputs/figures/bubble_combined_with_lines.pdf"
plt.savefig(output_path, format='pdf', bbox_inches='tight')
#output_path = r"outputs/figures/bubble_all.png"
#plt.savefig(output_path, dpi=300, bbox_inches='tight')
plt.show()


final_cluster_results = pd.concat(all_cluster_results)


final_cluster_results.to_csv(output_results_path, index=False)

print(f"Combined figure written to {output_path}")



import pandas as pd
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Patch
from matplotlib.lines import Line2D


df = pd.read_csv(r"outputs/data/provincial_electricity_per_life_saved.csv")


province_to_region = {
    "Beijing":"North", "Tianjin":"North", "Hebei":"North", "Shanxi":"North", "InnerMongolia":"North",
    "Liaoning":"Northeast", "Jilin":"Northeast", "Heilongjiang":"Northeast",
    "Shanghai":"East", "Jiangsu":"East", "Zhejiang":"East", "Anhui":"East", "Fujian":"East", "Jiangxi":"East", "Shandong":"East",
    "Henan":"Central", "Hubei":"Central", "Hunan":"Central",
    "Guangdong":"South", "Guangxi":"South", "Hainan":"South",
    "Chongqing":"Southwest", "Sichuan":"Southwest", "Guizhou":"Southwest", "Yunnan":"Southwest", "Tibet":"Southwest",
    "Shaanxi":"Northwest", "Gansu":"Northwest", "Qinghai":"Northwest", "Ningxia":"Northwest", "Xinjiang":"Northwest"
}
df["Region"] = df["province_en"].map(province_to_region)
drop_prov = ["Tibet", "Qinghai", "Hainan"]
df = df[~df["province_en"].isin(drop_prov)]


PALETTE7 = [
    "#4eaa4d",
    "#8e6599",
    "#e4a68e",
    "#1a5289",
    "#a41a3b",
    "#1a94aa",
    "#d71a1a",  
]

region_list = df["Region"].dropna().unique()
region_color = dict(zip(region_list, PALETTE7[:len(region_list)]))

plt.rcParams['font.family'] = 'Arial'
plt.rcParams['axes.linewidth'] = 1.2
plt.rcParams['axes.labelsize'] = 12
plt.rcParams['axes.titlesize'] = 14


scenarios = ["SSP126", "SSP245", "SSP585"]
min_width_ratio = 0.01  

fig, axes = plt.subplots(3, 1, figsize=(12, 14), sharey=True)


df585 = df[df["Scenario"]=="SSP585_Tech"].copy()
df585.sort_values("lives_saved", ascending=False, inplace=True)
df585.reset_index(drop=True, inplace=True)
province_order = df585["province_en"]

for scenario, ax in zip(scenarios, axes):
    
    df_tech = df[df["Scenario"]==scenario+"_Tech"].copy()
    df_tech = df_tech.set_index("province_en").loc[province_order].reset_index()

    
    total_energy = df_tech["E_kWh100m"].sum()
    widths = df_tech["E_kWh100m"] / total_energy
    widths = widths.clip(lower=min_width_ratio)
    widths = widths / widths.sum() * total_energy

    
    x_left = np.zeros(len(df_tech))
    for i in range(1, len(df_tech)):
        x_left[i] = x_left[i-1] + widths[i-1]

    
    ax2 = ax.twinx()
    ax2.set_ylabel("Energy per life saved (kWh/person)", fontsize=12)
    ax2.set_ylim(df["elec_per_life_saved"].min()*0.9, df["elec_per_life_saved"].max()*1.1)

    ymax = df_tech["lives_saved"].max() * 1.1

    
    for i, row in df_tech.iterrows():
        left = x_left[i]
        width = widths[i]
        region = row["Region"]

        ax.bar(left, row["lives_saved"], width=width,
               color=region_color[region], edgecolor="black",
               align='edge', alpha=0.9, zorder=2)
        center = left + width/2
        ax2.scatter(center, row["elec_per_life_saved"], color='red', marker='^', s=60, zorder=5)

        
        if i >= len(df_tech) - 8:
            continue
        
        
        ax.text(center, row["lives_saved"] + ymax*0.01, row["province_en"],
                ha='center', va='bottom', fontsize=10)
    
    scenario_title = {
        "SSP126": "SSP1-2.6",
        "SSP245": "SSP2-4.5",
        "SSP585": "SSP5-8.5"
    }
    ax.set_title(scenario_title[scenario], fontsize=14, loc="left")
    ax.set_xlim(0, x_left[-1] + widths.iloc[-1])
    ax.set_ylim(0, ymax)

    
    x_centers = x_left
    ax.set_xticks(x_centers)
    ax.set_xticklabels([f"{v:.0f}" for v in x_left + widths/2], rotation=90, fontsize=10)
    ax.set_xlabel("Cumulative Energy Consumed (100 million kWh)", fontsize=12)
    
    ax.set_ylabel("Lives Saved", fontsize=12)

region_elements = [Patch(facecolor=region_color[r], edgecolor='black', label=r) for r in region_list]
#style_elements = [Patch(facecolor='gray', edgecolor='black', alpha=0.9, label="Actual demand after tech")]
scatter_elements = [Line2D([0], [0], marker='^', color='red', label='Tech', markersize=6, linestyle='')]
handles = region_elements + scatter_elements
axes[0].legend(handles=handles, fontsize=10, loc='upper right', title='Legend', title_fontsize=12, frameon=False, ncol=1)

plt.tight_layout()
plt.savefig(r"outputs/figures/ENERGY_CONSUMED_tech.png",
            dpi=600, bbox_inches="tight")
plt.show()


import pandas as pd
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Patch
from matplotlib.lines import Line2D


df = pd.read_csv(r"outputs/data/provincial_electricity_per_life_saved.csv")


df = df.reset_index(drop=True)


province_to_region = {
    "Beijing":"North", "Tianjin":"North", "Hebei":"North", "Shanxi":"North", "InnerMongolia":"North",
    "Liaoning":"Northeast", "Jilin":"Northeast", "Heilongjiang":"Northeast",
    "Shanghai":"East", "Jiangsu":"East", "Zhejiang":"East", "Anhui":"East", "Fujian":"East", "Jiangxi":"East", "Shandong":"East",
    "Henan":"Central", "Hubei":"Central", "Hunan":"Central",
    "Guangdong":"South", "Guangxi":"South", "Hainan":"South",
    "Chongqing":"Southwest", "Sichuan":"Southwest", "Guizhou":"Southwest", "Yunnan":"Southwest", "Tibet":"Southwest",
    "Shaanxi":"Northwest", "Gansu":"Northwest", "Qinghai":"Northwest", "Ningxia":"Northwest", "Xinjiang":"Northwest"
}
df["Region"] = df["province_en"].map(province_to_region)
drop_prov = ["Tibet", "Qinghai", "Hainan"]
df = df[~df["province_en"].isin(drop_prov)]


PALETTE7 = [
    "#4eaa4d", "#8e6599", "#e4a68e", "#1a5289", "#a41a3b", "#1a94aa", "#d71a1a",  
]
region_list = df["Region"].dropna().unique()
region_color = dict(zip(region_list, PALETTE7[:len(region_list)]))

plt.rcParams['font.family'] = 'Arial'
plt.rcParams['axes.linewidth'] = 1.2
plt.rcParams['axes.labelsize'] = 12
plt.rcParams['axes.titlesize'] = 14


scenarios = ["SSP126", "SSP245", "SSP585"]
min_width_ratio = 0.01  


for scenario in scenarios:
    fig, ax = plt.subplots(figsize=(18, 7))

    
    df_tech = df[df["Scenario"] == scenario + "_Tech"].copy()
    
    
    df_tech_sorted = df_tech.sort_values("lives_saved", ascending=True).head(8)
    
    
    total_energy = df_tech_sorted["E_kWh100m"].sum()
    widths = df_tech_sorted["E_kWh100m"] / total_energy
    widths = widths.clip(lower=min_width_ratio)
    widths = widths / widths.sum() * total_energy
    
    
    widths = widths.values
    
    
    ax2 = ax.twinx()
    ax2.set_ylabel("Energy per life saved (kWh/person)", fontsize=12)
    ax2.set_ylim(df["elec_per_life_saved"].min() * 0.9, df["elec_per_life_saved"].max() * 1.1)
    
    ymax = df_tech_sorted["lives_saved"].max() * 1.1
    
    
    for i, row in df_tech_sorted.iterrows():
        left = i  
        width = widths[i]
        region = row["Region"]
        
        ax.bar(left, row["lives_saved"], width=width,
               color=region_color[region], edgecolor="black", align='edge', alpha=0.9, zorder=2)
        center = left + width / 2
        ax2.scatter(center, row["elec_per_life_saved"], color='red', marker='^', s=60, zorder=5)
        
        
        ax.text(center, row["lives_saved"] + ymax * 0.01, row["province_en"],
                ha='center', va='bottom', fontsize=10)
    
    ax.set_title(scenario, fontsize=14, loc="left")
    ax.set_ylim(0, ymax)
    
    
    ax.set_xticks(np.arange(len(df_tech_sorted)))
    ax.set_xticklabels(df_tech_sorted["province_en"], rotation=90, fontsize=10)
    ax.set_xlabel("Provinces", fontsize=12)

    
    region_elements = [Patch(facecolor=region_color[r], edgecolor='black', label=r) for r in region_list]
    style_elements = [Patch(facecolor='gray', edgecolor='black', alpha=0.9, label="Actual demand after tech")]
    scatter_elements = [Line2D([0], [0], marker='^', color='red', label='Tech', markersize=6, linestyle='')]
    handles = region_elements + style_elements + scatter_elements
    ax.legend(handles=handles, fontsize=10, loc='upper left', title='Legend', title_fontsize=12, frameon=False, ncol=3)

    plt.tight_layout()
    
    plt.savefig(f"outputs/figures/ENERGY_CONSUMED_{scenario}_last8.png", dpi=600, bbox_inches="tight")
    plt.show()
