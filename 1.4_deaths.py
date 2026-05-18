# -*- coding: utf-8 -*-
"""
Created on Tue Sep 16 14:42:44 2025

@author: zhouz
"""
#%%  noadap and AC deaths
import pandas as pd
import numpy as np

# 1. 读取数据
df = pd.read_csv(r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0902\AC_atleastone_poisson.csv")

# 假设 df 里面已经有 2014年和2060年空调渗透率（P2014, P2060）
# 并且 RR_CDC = RR2014 - 1 （已经在表里）
day_model_cols = [col for col in df.columns if col.startswith('days_')]

for day_col in day_model_cols:
    model_name = day_col.replace('days_', '')  # 模型名
    
    # 不考虑适应（P2014）
    df[f'deaths_noadap_{model_name}'] = df['daily_deaths'] * df['RR_CDC'] * df[day_col]
    
    # 考虑 2060 空调适应（P2060）
    df[f'deaths_ac_{model_name}'] = (
        df['daily_deaths'] * df['RR_CDC'] * df[day_col] * (1 - df['P_2060']) / (1 - df['P_2014'])
    )
    
    # 空调带来的收益
    df[f'benefit_AC_{model_name}'] = (
        df[f'deaths_noadap_{model_name}'] - df[f'deaths_ac_{model_name}']
    )
# 提取需要的列
deaths_noadap_cols = [f'deaths_noadap_{col.replace("days_", "")}' for col in day_model_cols]
deaths_ac_cols = [f'deaths_ac_{col.replace("days_", "")}' for col in day_model_cols]
benefit_cols = [f'benefit_AC_{col.replace("days_", "")}' for col in day_model_cols]

cols_to_keep = [
    'mcode_county', 'Province', 'province_en', 'City', 'District',
    'province_cnshort', 'scenario', 'Year', 'SSP'
] + deaths_noadap_cols + deaths_ac_cols + benefit_cols

df_new = df[cols_to_keep].copy()

# === 新增 mean 列 ===
df_new['mean_noadap'] = df_new[deaths_noadap_cols].mean(axis=1)
df_new['mean_ac'] = df_new[deaths_ac_cols].mean(axis=1)
df_new['mean_benefit'] = df_new[benefit_cols].mean(axis=1)
df_new['benefit_rate'] = df_new['mean_benefit'] / df_new['mean_noadap'] 

# 保存
output_path = r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0902\deaths_with_ACbenefit_2060.csv"
df_new.to_csv(output_path, index=False, encoding='utf-8-sig')
print(f"结果已保存到 {output_path}")

print(df_new.columns)

#%% fig!(map) wide （我觉得下面那个地图更清晰）
# -*- coding: utf-8 -*-
import geopandas as gpd
import pandas as pd
import matplotlib.pyplot as plt
import cartopy.crs as ccrs
import numpy as np
import matplotlib.colors as mcolors
from mpl_toolkits.axes_grid1.anchored_artists import AnchoredSizeBar
import matplotlib.font_manager as fm
from matplotlib.patches import FancyBboxPatch
from matplotlib.patches import FancyBboxPatch as FBP

# -------------------------
# （前面你已经做的数据读入部分，这里假设 gdf_county, gdf_province 已有）
# -------------------------
county_geo_path = r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\fig and maps\china_county\中国_县.geojson"
df_data_path = r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0902\deaths_with_ACbenefit_2060.csv"

gdf_county = gpd.read_file(county_geo_path)
df_data = pd.read_csv(df_data_path)
df_data["gb"] = (df_data["mcode_county"] + 156000000).astype(str)
gdf_county["gb"] = gdf_county["gb"].astype(str)
gdf_county = gdf_county.merge(df_data, on="gb", how="left")

province_geo_path = r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\fig and maps\中国_省.geojson"
gdf_province = gpd.read_file(province_geo_path)
gdf_lines = gdf_province[gdf_province.geometry.type.isin(["LineString", "MultiLineString"])]
gdf_polygons = gdf_province[gdf_province.geometry.type.isin(["Polygon", "MultiPolygon"])]

scenarios = [126, 245, 585]

# ---------- 绘图基本设置 ----------
proj = ccrs.LambertConformal(central_longitude=105, central_latitude=35,
                             standard_parallels=(25, 47))
fig, axes = plt.subplots(2, 3, figsize=(18, 10), subplot_kw={'projection': proj})

cmap1 = plt.cm.Reds
cmap2 = plt.cm.RdYlGn
norm1 = plt.Normalize(vmin=0, vmax=50)
norm2 = plt.Normalize(vmin=0.5, vmax=1.0)

# 北箭头 / 比例尺
def add_north_arrow(ax, x=0.1, y=0.9, size=0.05):
    ax.text(x, y, 'N', transform=ax.transAxes,
            ha='center', va='bottom', fontsize=12, fontweight='bold')
    ax.annotate('', xy=(x, y-size), xytext=(x, y),
                arrowprops=dict(facecolor='black', width=3, headwidth=10),
                xycoords=ax.transAxes)

def add_scalebar(ax, length=500, location='lower left'):
    scalebar = AnchoredSizeBar(ax.transData,
                               length, f'{length} km', location,
                               pad=0.1, color='black', frameon=False,
                               size_vertical=1, fontproperties=fm.FontProperties(size=10))
    ax.add_artist(scalebar)

# --------------- 关键：创建 inset 的函数（不在循环内调用） ---------------
def add_inset_map(fig, ax, gdf_polygons, gdf_lines,
                  extent=[105, 125, 3, 25],
                  width_ax=0.22, height_ax=0.25, pad_ax=0.03,
                  facecolor="white", edgecolor="black", linewidth=1.0):
    """
    在给定的大子图 ax 的右下角添加 cartopy 的 inset 小图（白底 + 九段线 + 黑框）。
    它基于 ax 的最终位置计算 fig 坐标，适用于在完成 subplots_adjust 和 colorbars 后调用。
    """
    # 确保 figure 坐标已计算（非常重要）
    fig.canvas.draw()

    # inset 相对于父 axis 的 axes 坐标 (0..1)
    ax_left = 1.0 - pad_ax - width_ax
    ax_bottom = pad_ax

    # 将父轴的 axes 相对坐标转换为 figure 归一化坐标
    trans_fig = fig.transFigure.inverted()
    lb_disp = ax.transAxes.transform((ax_left, ax_bottom))  # 左下 display
    rt_disp = ax.transAxes.transform((ax_left + width_ax, ax_bottom + height_ax))  # 右上 display
    lb_fig = trans_fig.transform(lb_disp)
    rt_fig = trans_fig.transform(rt_disp)

    fig_left = lb_fig[0]
    fig_bottom = lb_fig[1]
    fig_width = rt_fig[0] - lb_fig[0]
    fig_height = rt_fig[1] - lb_fig[1]

    # 新建 inset（cartopy GeoAxes）
    ax_inset = fig.add_axes([fig_left, fig_bottom, fig_width, fig_height],
                            projection=ccrs.PlateCarree())

    # 白底并设地理范围
    ax_inset.set_facecolor(facecolor)
    ax_inset.set_extent(extent, crs=ccrs.PlateCarree())

    # 画多边形与九段线
    ax_inset.add_geometries(gdf_polygons.geometry, crs=ccrs.PlateCarree(),
                            facecolor="none", edgecolor=edgecolor, linewidth=0.5, zorder=2)
    ax_inset.add_geometries(gdf_lines.geometry, crs=ccrs.PlateCarree(),
                            facecolor="none", edgecolor=edgecolor, linewidth=1.0, zorder=3)

    ax_inset.axis("off")

    # 外框（相对于 inset 的 axes）
    rect = FBP((0, 0), 1, 1, transform=ax_inset.transAxes,
               boxstyle="square,pad=0", linewidth=linewidth,
               edgecolor=edgecolor, facecolor="none", zorder=10, clip_on=False)
    ax_inset.add_patch(rect)

    return ax_inset

# ---------- 标题字典 ----------
titles_mean = {
    126: "SSP1-2.6 Without Adapation",
    245: "SSP2-4.5 Without Adapation",
    585: "SSP5-8.5 Without Adapation"
}
titles_benefit = {
    126: "SSP1-2.6 AC Health Benefit%",
    245: "SSP2-4.5 AC Health Benefit%",
    585: "SSP5-8.5 AC Health Benefit%"
}

# ------------------------- 主图（不在循环内创建 inset） -------------------------
for i, ssp in enumerate(scenarios):
    gdf_ssp = gdf_county[gdf_county["SSP"] == ssp]

    # 第一排 mean_noadap
    vals = gdf_ssp["mean_noadap"]
    colors = cmap1(norm1(vals.values))
    colors[np.isnan(vals.values)] = [0.95, 0.95, 0.95, 1]
    colors[vals.values > 50] = [0, 0, 0, 1]

    ax = axes[0, i]
    ax.set_extent([70, 140, 15, 55], crs=ccrs.PlateCarree())
    gl = ax.gridlines(crs=ccrs.PlateCarree(), draw_labels=True,
                      linewidth=0.5, color="gray", alpha=0.5, linestyle="--")
    gl.top_labels = False
    gl.right_labels = False
    if i != 0:
        gl.left_labels = False
    gl.xlabel_style = {"size": 8}
    gl.ylabel_style = {"size": 8}

    ax.add_geometries(gdf_ssp.geometry, crs=ccrs.PlateCarree(),
                      facecolor=colors, edgecolor="none", alpha=0.9)
    ax.add_geometries(gdf_polygons.geometry, crs=ccrs.PlateCarree(),
                      facecolor="none", edgecolor="black", linewidth=0.5, zorder=3)
    ax.add_geometries(gdf_lines.geometry, crs=ccrs.PlateCarree(),
                      facecolor="none", edgecolor="black", linewidth=1, zorder=4)

    ax.set_title(titles_mean[ssp], fontsize=12)
    ax.axis("off")

    if i == 0:
        add_north_arrow(ax)
        add_scalebar(ax, length=500)

    # 第二排 benefit_rate
    vals2 = gdf_ssp["benefit_rate"]
    colors2 = cmap2(norm2(vals2.values))
    colors2[np.isnan(vals2.values)] = [0.95, 0.95, 0.95, 1]

    ax = axes[1, i]
    ax.set_extent([70, 140, 15, 55], crs=ccrs.PlateCarree())
    gl = ax.gridlines(crs=ccrs.PlateCarree(), draw_labels=True,
                      linewidth=0.5, color="gray", alpha=0.5, linestyle="--")
    gl.top_labels = False
    gl.right_labels = False
    if i != 0:
        gl.left_labels = False
    if ax != axes[-1, i]:
        gl.bottom_labels = False
    gl.xlabel_style = {"size": 8}
    gl.ylabel_style = {"size": 8}

    ax.add_geometries(gdf_ssp.geometry, crs=ccrs.PlateCarree(),
                      facecolor=colors2, edgecolor="none", alpha=0.9)
    ax.add_geometries(gdf_polygons.geometry, crs=ccrs.PlateCarree(),
                      facecolor="none", edgecolor="black", linewidth=0.5, zorder=2)
    ax.add_geometries(gdf_lines.geometry, crs=ccrs.PlateCarree(),
                      facecolor="none", edgecolor="black", linewidth=1, zorder=3)

    ax.set_title(titles_benefit[ssp], fontsize=12)
    ax.axis("off")

# ---------- 给每个子图加外框 ----------
for ax_row in axes:
    for ax in ax_row:
        rect = FancyBboxPatch((0,0), 1, 1, transform=ax.transAxes,
                              boxstyle="square,pad=0", linewidth=1,
                              edgecolor="black", facecolor="none",
                              zorder=10, clip_on=False)
        ax.add_patch(rect)

# ---------- 调整子图间距（必须在此之前不要创建 inset！） ----------
plt.subplots_adjust(left=0.05, right=0.95, top=0.92, bottom=0.08,
                    wspace=0.1, hspace=0.2)

# ---------- 共用 colorbar（也要在 inset 之前完成） ----------
bounds = [0, 10, 20, 30, 40, 50, 51]
norm1 = mcolors.BoundaryNorm(boundaries=bounds, ncolors=256)
reds = plt.cm.Reds(np.linspace(0, 1, 256))
newcolors = np.vstack([reds, [0, 0, 0, 1]])
cmap1_extended = mcolors.ListedColormap(newcolors)

cbar_ax1 = fig.add_axes([0.25, 0.52, 0.5, 0.02])
sm1 = plt.cm.ScalarMappable(cmap=cmap1_extended, norm=norm1)
cb1 = fig.colorbar(sm1, cax=cbar_ax1, orientation="horizontal")
cb1.set_label("Heatwave Attributed Excess Deaths(person)")
cb1.set_ticks([0, 10, 20, 30, 40, 50, 51])
cb1.set_ticklabels(["0", "10", "20", "30", "40", "50", ">50"])

cbar_ax2 = fig.add_axes([0.25, 0.06, 0.5, 0.02])
sm2 = plt.cm.ScalarMappable(cmap=cmap2, norm=norm2)
cb2 = fig.colorbar(sm2, cax=cbar_ax2, orientation="horizontal")
cb2.set_label("Relative Health Benefits(%)")

# ---------- 关键步骤：布局固定后再创建 inset ----------
fig.canvas.draw()   # 强制计算所有 transform / axes 位置（必须）

# now add inset to each axis (right-bottom)
for ax_row in axes:
    for ax in ax_row:
        add_inset_map(fig, ax, gdf_polygons, gdf_lines,
                      extent=[105,125,3,25],
                      width_ax=0.22, height_ax=0.25, pad_ax=0.03)

# ---------- 最后保存/显示 ----------
plt.savefig(r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\fig and maps\health_withandwithout_actest.png",
            dpi=600, bbox_inches="tight", transparent=True)
plt.show()

#%% fig!(map) tall
# -*- coding: utf-8 -*-
import geopandas as gpd
import pandas as pd
import matplotlib.pyplot as plt
import cartopy.crs as ccrs
import numpy as np
import matplotlib.colors as mcolors
from mpl_toolkits.axes_grid1.anchored_artists import AnchoredSizeBar
import matplotlib.font_manager as fm
from matplotlib.patches import FancyBboxPatch
import matplotlib.patches as Rectangle

# ------------------------- 数据读入 -------------------------
county_geo_path = r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\fig and maps\china_county\中国_县.geojson"
df_data_path = r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0902\deaths_with_ACbenefit_2060.csv"

gdf_county = gpd.read_file(county_geo_path)
df_data = pd.read_csv(df_data_path)
df_data["gb"] = (df_data["mcode_county"] + 156000000).astype(str)
gdf_county["gb"] = gdf_county["gb"].astype(str)
gdf_county = gdf_county.merge(df_data, on="gb", how="left")

province_geo_path = r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\fig and maps\中国_省.geojson"
gdf_province = gpd.read_file(province_geo_path)
gdf_lines = gdf_province[gdf_province.geometry.type.isin(["LineString", "MultiLineString"])]
gdf_polygons = gdf_province[gdf_province.geometry.type.isin(["Polygon", "MultiPolygon"])]

scenarios = [126, 245, 585]

# ---------- 绘图基本设置 ----------
proj = ccrs.LambertConformal(central_longitude=105, central_latitude=35,
                             standard_parallels=(25, 47))
fig, axes = plt.subplots(3, 2, figsize=(12, 16), subplot_kw={'projection': proj})

cmap1 = plt.cm.Reds
cmap2 = plt.cm.RdYlGn
norm1 = plt.Normalize(vmin=0, vmax=50)
norm2 = plt.Normalize(vmin=0.5, vmax=1.0)

# 北箭头 / 比例尺
def add_north_arrow(ax, x=0.1, y=0.9, size=0.05):
    ax.text(x, y, 'N', transform=ax.transAxes,
            ha='center', va='bottom', fontsize=10, fontweight='bold')
    ax.annotate('', xy=(x, y-size), xytext=(x, y),
                arrowprops=dict(facecolor='black', width=2, headwidth=6),
                xycoords=ax.transAxes)

#很失败的比例尺所以最后没用
def add_horizontal_scalebar(ax, length_km=500, num_segments=2, y_pos=0.99):
    """
    在子图的上方中间添加横向黑白相间比例尺.
    ax: matplotlib Axes (cartopy投影)
    length_km: 比例尺总长度（公里）
    num_segments: 黑白相间的段数
    y_pos: 比例尺在子图坐标中的纵向位置 (0~1之间)
    """
    # 经纬度 → 米 的大概换算（假设 1° ≈ 111 km, 在中纬度够用）
    length_deg = length_km / 111.0  

    # 子图范围
    x0, x1 = ax.get_extent(ccrs.PlateCarree())[:2]
    x_mid = (x0 + x1) / 2  

    # 比例尺起点和终点
    start_x = x_mid - length_deg / 2
    end_x = x_mid + length_deg / 2

    # 每一段长度
    seg_length = (end_x - start_x) / num_segments

    # 画黑白相间矩形
    for i in range(num_segments):
        color = "black" if i % 2 == 0 else "white"
        ax.add_patch(plt.Rectangle(
            (start_x + i * seg_length, y_pos * (ax.get_extent(ccrs.PlateCarree())[2] + ax.get_extent(ccrs.PlateCarree())[3]) / 2),
            seg_length, 0.3,  # 0.3° 高度，能看到黑白块
            transform=ccrs.PlateCarree(),
            edgecolor="black", facecolor=color, zorder=10
        ))

    # 添加文字
    ax.text(x_mid, y_pos * 55, f"{length_km} km", transform=ccrs.PlateCarree(),
            ha="center", va="bottom", fontsize=8, fontweight="bold")

# --------------- 插入南海九段线 inset ---------------
#其实只有最下面的那个insert才有用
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

# ---------- 标题字典 ----------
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

# ------------------------- 主图 -------------------------
for i, ssp in enumerate(scenarios):
    gdf_ssp = gdf_county[gdf_county["SSP"] == ssp]

    # 上行 mean_noadap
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
    if i != 2:  # 最右列保留右侧标签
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
        

    # 下行 benefit_rate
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

# ---------- 给每个子图加外框 ----------
for ax_row in axes:
    for ax in ax_row:
        rect = FancyBboxPatch((0, 0), 1, 1, transform=ax.transAxes,
                              boxstyle="square,pad=0", linewidth=0.8,
                              edgecolor="black", facecolor="none",
                              zorder=10, clip_on=False)
        ax.add_patch(rect)

# ---------- 调整子图间距 ----------
plt.subplots_adjust(left=0.08, right=0.95, top=0.94, bottom=0.1,
                    wspace=0.15, hspace=-0.3)

# ---------- 两列分开的 colorbar ----------
bounds = [0, 10, 20, 30, 40, 50, 51]
norm1 = mcolors.BoundaryNorm(boundaries=bounds, ncolors=256)
reds = plt.cm.Reds(np.linspace(0, 1, 256))
newcolors = np.vstack([reds, [0, 0, 0, 1]])
cmap1_extended = mcolors.ListedColormap(newcolors)

# 左列 colorbar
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

# 右列 colorbar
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

# ---------- 添加 inset ----------
fig.canvas.draw()
for ax_row in axes:
    for ax in ax_row:
        add_inset_map(fig, ax, gdf_polygons, gdf_lines,
                      extent=[105, 125, 3, 25],
                      width_ax=0.18, height_ax=0.28, pad_ax=0.03)

# ---------- 保存 ----------
#output_path = r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\fig and maps\health_withandwithout_ac_vertical.pdf"
#plt.savefig(output_path, format='pdf', bbox_inches='tight')

plt.savefig(r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\fig and maps\health_withandwithout_ac_vertical.png",
            dpi=600, bbox_inches="tight")
plt.show()


#%% analyse
import pandas as pd
import numpy as np
file_path = rf"D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0902\deaths_with_ACbenefit_2060.csv"
df = pd.read_csv(file_path)
print(df.columns)


# 只取 2060 年的数据
df_2060 = df[df["Year"] == 2060]


summary_tables = {}

# 分 SSP 统计全国总量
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
            benefit_rate=("benefit_rate", "mean")  # 或者改成加权平均
        )
        .reset_index()
    )
    
    # 前五省份（死亡负担最大）
    top_noadap = sub.sort_values("no_adap_total", ascending=False).head(5)
    top_noadap["Rank_type"] = "Highest no_adap_total"
    top_noadap["SSP"] = ssp
    
    # 前五省份（AC后死亡最大）
    top_acdeaths = sub.sort_values("adap_deaths", ascending=False).head(5)
    top_acdeaths["Rank_type"] = "Highest ac_deaths_total"
    top_acdeaths["SSP"] = ssp
    
    # 前五省份（适应效益最高）
    top_benefit = sub.sort_values("benefit_rate", ascending=False).head(5)
    top_benefit["Rank_type"] = "Highest benefit_rate"
    top_benefit["SSP"] = ssp
    
    # 后五省份（适应效益最差）
    down_benefit = sub.sort_values("benefit_rate", ascending=True).head(5)
    down_benefit["Rank_type"] = "Lowest benefit_rate"
    down_benefit["SSP"] = ssp
    
    summary_tables[ssp] = pd.concat([top_noadap, top_acdeaths, top_benefit, down_benefit], ignore_index=True)

# 合并所有 SSP
final_summary = pd.concat(summary_tables.values(), ignore_index=True)

# 保存到 Excel 看
final_summary.to_excel(rf"D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0902\Top_Provinces_SSP2060.xlsx", index=False)
print("结果已保存到 Top_Provinces_SSP2060.xlsx")

#%% energy consumption per life saved

import pandas as pd

# -------------------------
# 1. 读取原始健康数据
# -------------------------
file_path = r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0902\deaths_with_ACbenefit_2060.csv"
df = pd.read_csv(file_path)

# 只取 2060 年数据
df_2060 = df[df["Year"] == 2060]

# -------------------------
# 2. 按省份 + SSP 汇总 mean_benefit
# -------------------------
df_health_prov = (
    df_2060.groupby(["province_en", "SSP"], as_index=False)
    .agg(
        lives_saved=("mean_benefit", "sum")  # 汇总每个省拯救人数
    )
)

# 查看前几行
print(df_health_prov.head())

# -------------------------
# 3. 保存结果
# -------------------------
out_path = r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0902\Province_AC_lives_saved_2060.csv"
df_health_prov.to_csv(out_path, index=False, encoding='utf-8-sig')
print(f"每个省的 mean_benefit 已保存到 {out_path}")

# -------------------------
# 1. 读取能源数据
# -------------------------
# 定义映射函数
def map_scenario(s):
    s = str(s)
    if s.startswith("SSP1"):
        return 126
    elif s.startswith("SSP2"):
        return 245
    elif s.startswith("SSP5"):
        return 585
    else:
        return None  # 不匹配的情况

# 应用在 energy 数据里
energy_file = r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0902\副本各省制冷用电量及用电成本_to子乔.xlsx"
df_energy = pd.read_excel(energy_file, sheet_name="所有年份的居民制冷用电量")

# 只保留 2060 年 + Region + Scenario
df_energy = df_energy[["Region", "Scenario", "Electricity", "miltoe", 2060]]

# 添加 SSP 数字列（用于和 deaths 数据对齐）
df_energy["SSP"] = df_energy["Scenario"].apply(map_scenario)

print(df_energy[["Region", "Scenario", "SSP"]].head(10))

#%%
import pandas as pd

# -------------------------
# 1. 读取原始健康数据
# -------------------------
file_path = r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0902\deaths_with_ACbenefit_2060.csv"
df = pd.read_csv(file_path)

# 只取 2060 年数据
df_2060 = df[df["Year"] == 2060]

# 按省份 + SSP 汇总 mean_benefit
df_health_prov = (
    df_2060.groupby(["province_en", "SSP"], as_index=False)
    .agg(
        lives_saved=("mean_benefit", "sum"),
        total_deaths=("mean_noadap", "sum")  # 新增列，总死亡
    )
)
# -------------------------
# 2. 读取能源数据 + 建立映射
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

energy_file = r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0902\副本各省制冷用电量及用电成本_to子乔.xlsx"
df_energy = pd.read_excel(energy_file, sheet_name="所有年份的居民制冷用电量")

# 只保留必要字段
df_energy = df_energy[["Region", "Scenario", "Electricity", "miltoe", 2060]]

# 添加 SSP 映射列
df_energy["SSP"] = df_energy["Scenario"].apply(map_scenario)
df_energy["E_kWh100m"] = df_energy[2060] * 116.3

# -------------------------
# 3. 合并数据 (省份 + SSP)
# -------------------------
df_merge = pd.merge(
    df_health_prov,
    df_energy,
    left_on=["province_en", "SSP"],
    right_on=["Region", "SSP"],
    how="inner"
)

# -------------------------
# 4.1 计算单位电价 (USD/kWh) 2020不变价
# -------------------------
unit_price_usd_per_kwh = 4367987.2 / 1e8  # ≈0.04368 USD/kWh

# -------------------------
# 4.2 计算每拯救一命对应的电力消耗 + 电费
# -------------------------
df_merge["elec_per_life_saved"] = df_merge["E_kWh100m"] / df_merge["lives_saved"]
df_merge["milusd_per_life_saved"] = df_merge["elec_per_life_saved"] * unit_price_usd_per_kwh * 100
# -------------------------
# 5. 保存结果
# -------------------------
out_path = r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0902\prov_Elec_per_life_saved_1017.csv"
df_merge.to_csv(out_path, index=False, encoding="utf-8-sig")

print(f"合并结果已保存到 {out_path}")
print(df_merge.head())

#%% update, focus more on the trade-off
# so this fig is about lives saved per 100,000 population for Y, ele consumption per capita for X and the 2060/2014 or 2060-2014%

import pandas as pd
data = pd.read_csv(r'D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0902\prov_Elec_per_life_saved_1017.csv')
print(data.columns)

#data prepare 1017

pop = pd.read_excel(r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0902\pop_provincial_2060.xlsx")

# 3. 按 province_en 和 SSP 匹配，复制人口列
data = data.merge(pop[['province_en', 'SSP', 'pop']], on=['province_en', 'SSP'], how='left')

# 4. 计算每10万人对应的挽救生命数
data['lives_saved_per_100k'] = data['lives_saved'] / data['pop'] * 100000

# 5. 检查是否有未匹配到人口数据的行
missing_pop = data[data['pop'].isna()]
if not missing_pop.empty:
    print("⚠️ 以下省份或SSP在人口表中未匹配到：")
    print(missing_pop[['province_en', 'SSP']])

data['elec_per_capita_kWh'] = data['E_kWh100m'] / data['pop'] * 100000


#6. 读取空调数据
ac = pd.read_csv(r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0902\AC_atleastone_poisson.csv")
ac_grouped = (
    ac.groupby(['province_en', 'scenario'], as_index=False)
      [['P_2014', 'P_2060']]
      .mean()
)

# 2. 新建 SSP 列
ac_grouped['SSP'] = ac_grouped['scenario'].map({
    'SSP1': 126,
    'SSP2': 245,
    'SSP5': 585
})
# 3. 计算差值列
ac_grouped['P_diff'] = ac_grouped['P_2060'] - ac_grouped['P_2014']

# 4. 与主数据 data 合并
data = data.merge(ac_grouped[['province_en', 'SSP', 'P_2014', 'P_2060', 'P_diff']],
                  on=['province_en', 'SSP'],
                  how='left')

# 5. 检查是否有未匹配成功的省份或情景
missing = data[data['P_diff'].isna()]
if not missing.empty:
    print("⚠️ 以下省份或SSP未匹配到AC数据：")
    print(missing[['province_en', 'SSP']])


# 6. 保存结果
output_path = r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0902\lives_saved_per100k.xlsx"
data.to_excel(output_path, index=False)
#%%
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

data = pd.read_excel(r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0902\lives_saved_per100k.xlsx")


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

# 将大区信息映射到 DataFrame 中
data['region'] = data['province_en'].map(province_to_region_mapping)

import matplotlib.colors as mcolors

# 原始（R代码）
region_colors = {
    "Northeast China": "#0099B4E5",
    "Northwest China": "#00468BE5",
    "North China": "#925E9FE5",
    "East China": "#42B540E5",
    "Central China": "#FDAF91E5",
    "Southwest China": "#ED0000E5",
    "South China": "#AD002AE5"
}


# 混合颜色函数（加灰度）
def add_gray(color, gray_level=0.5, mix_ratio=0.2):
    """
    将颜色与灰色混合，降低饱和度
    :param color: 原始颜色，HEX 或 RGB 格式
    :param gray_level: 灰色亮度（0~1，0是黑色，1是白色）
    :param mix_ratio: 混合比例，越大颜色越接近灰色
    :return: 新的 HEX 颜色值
    """
    rgba = mcolors.to_rgba(color)  # 转为 RGBA
    gray = (gray_level, gray_level, gray_level, 1)  # 灰色的 RGBA
    mixed = [
        (1 - mix_ratio) * rgba[i] + mix_ratio * gray[i] for i in range(3)
    ]  # 混合 RGB
    return mcolors.to_hex(mixed)  # 转为 HEX 格式

# 为每个区域颜色加灰度
region_colors_with_gray = {
    region: add_gray(color, gray_level=0.5, mix_ratio=0.2)  # 混合 30% 的灰色
    for region, color in region_colors.items()
}

# 打印调整后的颜色
region_colors_with_gray

# 调整后 EN
region_colors = {'Northeast China': '#1a94aa',
 'Northwest China': '#1a5289',
 'North China': '#8e6599',
 'East China': '#4eaa4d',
 'Central China': '#e4a68e',
 'Southwest China': '#d71a1a',
 'South China': '#a41a3b'}


#%%

exclude_provinces = ["Hainan", "Tibet", "Qinghai"]
data_filtered = data[~data["province_en"].isin(exclude_provinces)].copy()

# =====================
# 4. 设置情景顺序（两排）
# =====================
# 情景顺序
scenarios = ["SSP126", "SSP245", "SSP585", "SSP126_Tech", "SSP245_Tech", "SSP585_Tech"]

# ================
# 2. 画多图
# ================
import seaborn as sns
from sklearn.cluster import KMeans
import matplotlib.pyplot as plt

fig, axes = plt.subplots(2, 3, figsize=(16, 12))
axes = axes.flatten()


# 输出聚类结果的路径
output_results_path = r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\fig and maps\cluster_results.csv"

# 存储聚类结果的 DataFrame
all_cluster_results = []


for i, scenario in enumerate(scenarios):
    ax = axes[i]
    df_plot = data_filtered[data_filtered["Scenario"] == scenario].copy()

    # 按气泡大小从大到小排序，避免遮挡
    df_plot = df_plot.sort_values("P_diff", ascending=False)
    
    # 选择要聚类的特征（人均电力消耗和每10万人挽救生命数）
    X = df_plot[["elec_per_capita_kWh", "lives_saved_per_100k"]]
    
    # 执行 K-means 聚类，假设我们选择 2 个簇（可以调整聚类数）
    kmeans = KMeans(n_clusters=3, random_state=0)
    df_plot['cluster'] = kmeans.fit_predict(X)
    # 将聚类结果添加到 all_cluster_results 中
    all_cluster_results.append(df_plot[['province_en', 'Scenario', 'cluster', 'elec_per_capita_kWh', 'lives_saved_per_100k']])

    # 绘制散点
    scatter = ax.scatter(
        x=df_plot["elec_per_capita_kWh"],
        y=df_plot["lives_saved_per_100k"],
        s=df_plot["P_diff"] * 1000,
        c=df_plot["region"].map(region_colors),
        alpha=0.7,
        edgecolors='none',     # 🔹去掉黑边防止遮挡
        zorder=2
    )

    # 添加拟合线
    sns.regplot(
        x="elec_per_capita_kWh", 
        y="lives_saved_per_100k", 
        data=df_plot, 
        scatter=False,   # 只绘制拟合线，不绘制散点
        line_kws={'color': 'red', 'lw': 2},  # 红色拟合线
        ax=ax, 
        ci=None  # 禁用置信区间带
    )
    
    # 添加省份名称
    for _, row in df_plot.iterrows():
        ax.text(
            row["elec_per_capita_kWh"],
            row["lives_saved_per_100k"] + 0.3,  # 🔹轻微上移
            row["province_en"],
            fontsize=8,
            ha='center',
            va='bottom',
            color='black',
            zorder=3
            )

    # 设置标题与坐标轴
    ax.set_title(scenario, fontsize=13)
    ax.set_xlabel("Electricity Consumption per Capita (kWh)", fontsize=11)
    ax.set_ylabel("Lives Saved per 100,000 People", fontsize=11)
    ax.set_xlim(-0.1, 1.7)    # 🔹固定 X 轴
    ax.set_ylim(-0.1, 7.2)      # 🔹固定 Y 轴
    ax.grid(True, linestyle='--', alpha=0.3)

# 公共图例
handles = [plt.Line2D([], [], marker='o', color='w', label=r, markerfacecolor=c, markersize=12) 
           for r, c in region_colors.items()]
fig.legend(handles=handles, title="Region", bbox_to_anchor=(0.98, 0.6), loc='upper left', frameon=False)

plt.tight_layout()
output_path = r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\fig and maps\bubble_combined_with_lines.pdf"
plt.savefig(output_path, format='pdf', bbox_inches='tight')
#output_path = r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\fig and maps\bubble_all.png"
#plt.savefig(output_path, dpi=300, bbox_inches='tight')
plt.show()

# 合并所有聚类结果
final_cluster_results = pd.concat(all_cluster_results)

# 保存聚类结果为 CSV 文件
final_cluster_results.to_csv(output_results_path, index=False)

print(f"✅ 已生成拼图：{output_path}")


#%%
import pandas as pd
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Patch
from matplotlib.lines import Line2D
from mpl_toolkits.axes_grid1.inset_locator import inset_axes

# ========== 读取数据 ========== 
df = pd.read_csv(r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0902\Elec_per_life_saved_2060.csv")

# 大区映射（英文）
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

# ========== 区域配色（英文） ========== 
PALETTE7 = [
    "#4eaa4d",
    "#8e6599",
    "#e4a68e",
    "#1a5289",
    "#a41a3b",
    "#1a94aa",
    "#d71a1a",  # Central (华中地区)
]

region_list = df["Region"].dropna().unique()
region_color = dict(zip(region_list, PALETTE7[:len(region_list)]))

plt.rcParams['font.family'] = 'Arial'
plt.rcParams['axes.linewidth'] = 1.2
plt.rcParams['axes.labelsize'] = 12
plt.rcParams['axes.titlesize'] = 14

# ========== 参数 ========== 
scenarios = ["SSP126", "SSP245", "SSP585"]
min_width_ratio = 0.01  # 柱子最小宽度比例

fig, axes = plt.subplots(3, 1, figsize=(12, 14), sharey=True)

# 使用 SSP585 的省份顺序作为统一顺序
df585 = df[df["Scenario"]=="SSP585_Tech"].copy()
df585.sort_values("lives_saved", ascending=False, inplace=True)
df585.reset_index(drop=True, inplace=True)
province_order = df585["province_en"]

for scenario, ax in zip(scenarios, axes):
    # 只取 tech 数据
    df_tech = df[df["Scenario"]==scenario+"_Tech"].copy()
    df_tech = df_tech.set_index("province_en").loc[province_order].reset_index()

    # 计算柱子宽度按 tech 电量比例
    total_energy = df_tech["E_kWh100m"].sum()
    widths = df_tech["E_kWh100m"] / total_energy
    widths = widths.clip(lower=min_width_ratio)
    widths = widths / widths.sum() * total_energy

    # 左边界
    x_left = np.zeros(len(df_tech))
    for i in range(1, len(df_tech)):
        x_left[i] = x_left[i-1] + widths[i-1]

    # 右侧副轴
    ax2 = ax.twinx()
    ax2.set_ylabel("Energy per life saved (kWh/person)", fontsize=12)
    ax2.set_ylim(df["elec_per_life_saved"].min()*0.9, df["elec_per_life_saved"].max()*1.1)

    ymax = df_tech["lives_saved"].max() * 1.1

    # 绘柱 + 散点
    for i, row in df_tech.iterrows():
        left = x_left[i]
        width = widths[i]
        region = row["Region"]

        ax.bar(left, row["lives_saved"], width=width,
               color=region_color[region], edgecolor="black",
               align='edge', alpha=0.9, zorder=2)
        center = left + width/2
        ax2.scatter(center, row["elec_per_life_saved"], color='red', marker='^', s=60, zorder=5)

        # 如果是倒数8个省份，则跳过显示省份名字
        if i >= len(df_tech) - 8:
            continue
        
        # 在每个柱子的顶部显示省份名
        ax.text(center, row["lives_saved"] + ymax*0.01, row["province_en"],
                ha='center', va='bottom', fontsize=10)
    # 修改子图的标题为具体的 SSP 情景名称
    scenario_title = {
        "SSP126": "SSP1-2.6",
        "SSP245": "SSP2-4.5",
        "SSP585": "SSP5-8.5"
    }
    ax.set_title(scenario_title[scenario], fontsize=14, loc="left")
    ax.set_xlim(0, x_left[-1] + widths.iloc[-1])
    ax.set_ylim(0, ymax)

    # ====== 每个子图自己的 X 轴刻度（累计电量） ======
    x_centers = x_left
    ax.set_xticks(x_centers)
    ax.set_xticklabels([f"{v:.0f}" for v in x_left + widths/2], rotation=90, fontsize=10)
    ax.set_xlabel("Cumulative Energy Consumed (100 million kWh)", fontsize=12)
    # 为左侧添加 Y 轴标签
    ax.set_ylabel("Lives Saved", fontsize=12)
# ====== 图例 ====== 
region_elements = [Patch(facecolor=region_color[r], edgecolor='black', label=r) for r in region_list]
#style_elements = [Patch(facecolor='gray', edgecolor='black', alpha=0.9, label="Actual demand after tech")]
scatter_elements = [Line2D([0], [0], marker='^', color='red', label='Tech', markersize=6, linestyle='')]
handles = region_elements + scatter_elements
axes[0].legend(handles=handles, fontsize=10, loc='upper right', title='Legend', title_fontsize=12, frameon=False, ncol=1)

plt.tight_layout()
plt.savefig(r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\fig and maps\ENERGY_CONSUMED_tech.png",
            dpi=600, bbox_inches="tight")
plt.show()
#%% mini fig
# 太痛苦了什么玩意儿
import pandas as pd
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Patch
from matplotlib.lines import Line2D

# ========== 读取数据 ========== 
df = pd.read_csv(r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0902\Elec_per_life_saved_2060.csv")

# 重置索引
df = df.reset_index(drop=True)

# 大区映射（英文）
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

# ========== 区域配色（英文） ========== 
PALETTE7 = [
    "#4eaa4d", "#8e6599", "#e4a68e", "#1a5289", "#a41a3b", "#1a94aa", "#d71a1a",  # Central (华中地区)
]
region_list = df["Region"].dropna().unique()
region_color = dict(zip(region_list, PALETTE7[:len(region_list)]))

plt.rcParams['font.family'] = 'Arial'
plt.rcParams['axes.linewidth'] = 1.2
plt.rcParams['axes.labelsize'] = 12
plt.rcParams['axes.titlesize'] = 14

# ========== 参数 ========== 
scenarios = ["SSP126", "SSP245", "SSP585"]
min_width_ratio = 0.01  # 柱子最小宽度比例

# 每个情景单独生成一个图形
for scenario in scenarios:
    fig, ax = plt.subplots(figsize=(18, 7))

    # 只取 tech 数据
    df_tech = df[df["Scenario"] == scenario + "_Tech"].copy()
    
    # 筛选 lives_saved 最少的8个省份
    df_tech_sorted = df_tech.sort_values("lives_saved", ascending=True).head(8)
    
    # 计算电量的宽度
    total_energy = df_tech_sorted["E_kWh100m"].sum()
    widths = df_tech_sorted["E_kWh100m"] / total_energy
    widths = widths.clip(lower=min_width_ratio)
    widths = widths / widths.sum() * total_energy
    
    # 转换为 NumPy 数组，确保使用正确的索引访问
    widths = widths.values
    
    # 右侧副轴
    ax2 = ax.twinx()
    ax2.set_ylabel("Energy per life saved (kWh/person)", fontsize=12)
    ax2.set_ylim(df["elec_per_life_saved"].min() * 0.9, df["elec_per_life_saved"].max() * 1.1)
    
    ymax = df_tech_sorted["lives_saved"].max() * 1.1
    
    # 绘制柱状图
    for i, row in df_tech_sorted.iterrows():
        left = i  # X轴从0开始，直接使用序号作为位置
        width = widths[i]
        region = row["Region"]
        
        ax.bar(left, row["lives_saved"], width=width,
               color=region_color[region], edgecolor="black", align='edge', alpha=0.9, zorder=2)
        center = left + width / 2
        ax2.scatter(center, row["elec_per_life_saved"], color='red', marker='^', s=60, zorder=5)
        
        # 在每个柱子的顶部显示省份名
        ax.text(center, row["lives_saved"] + ymax * 0.01, row["province_en"],
                ha='center', va='bottom', fontsize=10)
    
    ax.set_title(scenario, fontsize=14, loc="left")
    ax.set_ylim(0, ymax)
    
    # 设置 X 轴刻度从0开始，刻度为0到8（省份数）
    ax.set_xticks(np.arange(len(df_tech_sorted)))
    ax.set_xticklabels(df_tech_sorted["province_en"], rotation=90, fontsize=10)
    ax.set_xlabel("Provinces", fontsize=12)

    # ====== 图例 ====== 
    region_elements = [Patch(facecolor=region_color[r], edgecolor='black', label=r) for r in region_list]
    style_elements = [Patch(facecolor='gray', edgecolor='black', alpha=0.9, label="Actual demand after tech")]
    scatter_elements = [Line2D([0], [0], marker='^', color='red', label='Tech', markersize=6, linestyle='')]
    handles = region_elements + style_elements + scatter_elements
    ax.legend(handles=handles, fontsize=10, loc='upper left', title='Legend', title_fontsize=12, frameon=False, ncol=3)

    plt.tight_layout()
    # 保存每个情景图到不同的文件
    plt.savefig(f"D:/Research/CITYU/paper/on progress/马腾-空调暴露/fig and maps/ENERGY_CONSUMED_{scenario}_last8.png", dpi=600, bbox_inches="tight")
    plt.show()
