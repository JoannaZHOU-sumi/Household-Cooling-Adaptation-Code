# -*- coding: utf-8 -*-
"""
Created on Tue Apr 21 15:51:48 2026

@author: zhouz
"""

#%% just try

import pandas as pd
import matplotlib.pyplot as plt

# 读取数据
data = pd.read_excel(
    r'D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0107\full_results_BCR_with_dynamicVSL_bilUSD.xlsx'
)

drop_prov = ["Tibet", "Qinghai", "Hainan"]
data = data[~data["province_en"].isin(drop_prov)]

# ========== 1️⃣ 计算 unit cost (tech) ==========
data["unit_cost_milUSD_tech"] = (
    data["delta_TSC_bilUSD_tech"] / data["lives_saved"]
) * 1000


# ========== 2️⃣ 构造三个 SSP 的宽表 & 提取动态 VSL ==========
# 提取 SSP245 情景下的动态 VSL (假设你现在的图主打 SSP245)
vsl_df = data[data["SSP"] == "SSP245"][
    ["province_en", "VSL_dynamic_China_milUSD", "VSL_dynamic_Global_milUSD"]
].drop_duplicates()

df_all = data[["province_en", "SSP", "unit_cost_milUSD_tech"]].copy()

df_pivot = df_all.pivot(
    index="province_en",
    columns="SSP",
    values="unit_cost_milUSD_tech"
)

# 某些版本如果没 hist 会报错，用 errors='ignore' 更安全
df_pivot = df_pivot.drop('hist', axis=1, errors='ignore') 
df_pivot.columns = ["SSP126", "SSP245", "SSP585"]
df_pivot = df_pivot.reset_index()

# 将动态 VSL 合并回宽表
df_pivot = pd.merge(df_pivot, vsl_df, on="province_en", how="left")

# 计算动态的 US VSL
df_pivot["VSL_dynamic_U.S._milUSD"] = 9.5 * (df_pivot["VSL_dynamic_China_milUSD"] / 1.7)


# ========== 3️⃣ 构造 scenario range ==========
df_pivot["min_cost"] = df_pivot[["SSP126", "SSP585"]].min(axis=1)
df_pivot["max_cost"] = df_pivot[["SSP126", "SSP585"]].max(axis=1)


# ========== 4️⃣ 省份顺序 ==========
province_to_index = {
    "Beijing": 0, "Tianjin": 1, "Hebei": 2, "Shanxi": 3,
    "InnerMongolia": 4, "Liaoning": 5, "Jilin": 6,
    "Heilongjiang": 7, "Shanghai": 8, "Jiangsu": 9,
    "Zhejiang": 10, "Anhui": 11, "Fujian": 12,
    "Jiangxi": 13, "Shandong": 14, "Henan": 15,
    "Hubei": 16, "Hunan": 17, "Guangdong": 18,
    "Guangxi": 19, "Chongqing": 21, "Sichuan": 22,
    "Guizhou": 23, "Yunnan": 24, "Shaanxi": 26,
    "Gansu": 27, "Ningxia": 29, "Xinjiang": 30
}

df_pivot["index"] = df_pivot["province_en"].map(province_to_index)
df_pivot = df_pivot.sort_values("index")


# ========== 5️⃣ 区域映射 ==========
province_to_region_mapping = {
    "Beijing": "North China", "Tianjin": "North China",
    "Hebei": "North China", "Shanxi": "North China",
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
    "Chongqing": "Southwest China",
    "Sichuan": "Southwest China",
    "Guizhou": "Southwest China",
    "Yunnan": "Southwest China",
    "Shaanxi": "Northwest China",
    "Gansu": "Northwest China",
    "Ningxia": "Northwest China",
    "Xinjiang": "Northwest China"
}

df_pivot["region"] = df_pivot["province_en"].map(province_to_region_mapping)

region_colors = {
    'Northeast China': '#1a94aa',
    'Northwest China': '#1a5289',
    'North China': '#8e6599',
    'East China': '#4eaa4d',
    'Central China': '#e4a68e',
    'Southwest China': '#d71a1a',
    'South China': '#a41a3b'
}


# ========== 6️⃣ Y轴上限设定 ==========
# 因为有了动态 US VSL，最高点可能变了，动态调整 Y 轴上限
ymax = max(df_pivot["max_cost"].max(), df_pivot["VSL_dynamic_U.S._milUSD"].max()) * 1.1


# ========== 7️⃣ 开始作图 (修复阴影版) ==========
# 使用数值位置作为 x 轴
x_pos = range(len(df_pivot))

# 开始作图
plt.figure(figsize=(18, 6))

# --- 绘制动态 VSL 折线与阴影（改用 x_pos）---
plt.fill_between(x_pos, 0, df_pivot["VSL_dynamic_China_milUSD"], 
                 color='lightgreen', alpha=0.15, zorder=1)
plt.plot(x_pos, df_pivot["VSL_dynamic_China_milUSD"], 
         color='#4CAF50', linestyle='--', linewidth=1.5)

plt.fill_between(x_pos, df_pivot["VSL_dynamic_China_milUSD"], df_pivot["VSL_dynamic_Global_milUSD"], 
                 color='mistyrose', alpha=0.3, zorder=1)
plt.plot(x_pos, df_pivot["VSL_dynamic_Global_milUSD"], 
         color='#FF9800', linestyle='--', linewidth=1.5)

plt.fill_between(x_pos, df_pivot["VSL_dynamic_Global_milUSD"], df_pivot["VSL_dynamic_U.S._milUSD"], 
                 color='mistyrose', alpha=0.3, zorder=1)
plt.plot(x_pos, df_pivot["VSL_dynamic_U.S._milUSD"], 
         color='#F44336', linestyle='--', linewidth=1.5)

plt.fill_between(x_pos, df_pivot["VSL_dynamic_U.S._milUSD"], ymax * 1.2, 
                 color='#ffe0b2', alpha=0.25, zorder=1)

# ✅ 情景范围（同样改用 x_pos）
plt.vlines(
    x=x_pos,
    ymin=df_pivot["min_cost"],
    ymax=df_pivot["max_cost"],
    color='gray',
    linewidth=1.2,
    alpha=0.6,
    zorder=2
)

# 主散点（同样改用 x_pos）
plt.scatter(
    x_pos,
    df_pivot["SSP245"],
    c=df_pivot["region"].map(region_colors),
    edgecolor='black',
    linewidth=0.5,
    s=220,
    alpha=0.9,
    zorder=3
)

# 设置刻度标签为省份名称
plt.xticks(ticks=x_pos, labels=df_pivot["province_en"], rotation=90, fontsize=16)
plt.ylabel("Unit cost (mil USD per life saved)", fontsize=16)
plt.title("SSP245 – Unit Cost with Technological Progress", fontsize=24)

plt.ylim(0, ymax)
plt.xlim(-0.5, len(df_pivot) - 0.5)
plt.tight_layout()

plt.show()
# 保存文件
#plt.savefig(rf'D:\Research\CITYU\paper\on progress\马腾-空调暴露\figures_BCR_dynamicVSL\SSP245_UNITCOSTVSL_dynamicLines.png', dpi=300)
#plt.close()