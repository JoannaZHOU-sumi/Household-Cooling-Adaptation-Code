# -*- coding: utf-8 -*-
"""
Created on Mon Mar  2 16:08:02 2026

@author: zhouz
"""
#%% Data cleaning for provincial GDP dataset

import pandas as pd

# --------------------------------------------------
# 1. 定义省份中英文映射字典 (取中文前两个字)
# --------------------------------------------------
prov_map = {
    '安徽': 'Anhui', '北京': 'Beijing', '重庆': 'Chongqing', '福建': 'Fujian',
    '甘肃': 'Gansu', '广东': 'Guangdong', '广西': 'Guangxi', '贵州': 'Guizhou',
    '海南': 'Hainan', '河北': 'Hebei', '黑龙': 'Heilongjiang', '河南': 'Henan',
    '湖北': 'Hubei', '湖南': 'Hunan', '内蒙': 'InnerMongolia', '江苏': 'Jiangsu',
    '江西': 'Jiangxi', '吉林': 'Jilin', '辽宁': 'Liaoning', '宁夏': 'Ningxia',
    '青海': 'Qinghai', '陕西': 'Shaanxi', '山东': 'Shandong', '上海': 'Shanghai',
    '山西': 'Shanxi', '四川': 'Sichuan', '天津': 'Tianjin', '西藏': 'Tibet',
    '新疆': 'Xinjiang', '云南': 'Yunnan', '浙江': 'Zhejiang'
}

# --------------------------------------------------
# 2. 读取 2016 年基准 GDP 数据
# --------------------------------------------------
file_path_gdp = r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0107\SSPs_GDP_Prov_v2.xlsx"

# 读取 2016 sheet
df_2016 = pd.read_excel(file_path_gdp, sheet_name='2016')
# 假设列名分别为 'province' 和 'GDP_2016'，如果不是，可按位置读取 df_2016.iloc[:, [0, 1]]
df_2016.columns = ['province_cn', 'GDP_2016'] 

# 清洗省份名称：取前两个字，并映射为英文
df_2016['prov_2chars'] = df_2016['province_cn'].str[:2]
df_2016['province_en'] = df_2016['prov_2chars'].map(prov_map)

# 过滤掉无法匹配的行（比如全国汇总行），只保留需要的两列
df_2016_clean = df_2016.dropna(subset=['province_en'])[['province_en', 'GDP_2016']]

# --------------------------------------------------
# 3. 读取 SSP 2060 年 GDP 数据并转为长格式
# --------------------------------------------------
# 定义 SSP 工作表与你代码中情景的对应关系
ssp_mapping = {
    'SSP1': 'SSP126',
    'SSP2': 'SSP245',
    'SSP5': 'SSP585'
}

ssp_gdp_list = []

for sheet_name, scenario in ssp_mapping.items():
    df_ssp = pd.read_excel(file_path_gdp, sheet_name=sheet_name)
    
    # 获取省份列和 2060 年列 (如果 2060 是数字列名则直接填 2060，如果是字符串则填 '2060')
    # 这里我们兼容处理一下
    target_year_col = 2060 if 2060 in df_ssp.columns else '2060'
    
    df_ssp_temp = df_ssp.iloc[:, 0:1].copy() # 第一列是省份
    df_ssp_temp.columns = ['province_cn']
    df_ssp_temp['GDP_2060'] = df_ssp[target_year_col]
    
    # 清洗和映射
    df_ssp_temp['prov_2chars'] = df_ssp_temp['province_cn'].str[:2]
    df_ssp_temp['province_en'] = df_ssp_temp['prov_2chars'].map(prov_map)
    df_ssp_temp = df_ssp_temp.dropna(subset=['province_en'])
    
    # 增加情景列
    df_ssp_temp['SSP'] = scenario
    
    ssp_gdp_list.append(df_ssp_temp[['province_en', 'SSP', 'GDP_2060']])

# 合并所有 SSP 数据
df_ssp_all = pd.concat(ssp_gdp_list, ignore_index=True)

# --------------------------------------------------
# 4. 合并 2016 与 2060 形成最终的 GDP 矩阵
# --------------------------------------------------
# 将 2016 年基准数据 merge 进去
gdp_matrix = pd.merge(df_ssp_all, df_2016_clean, on='province_en', how='left')

# 检查一下前几行结果
print(gdp_matrix.head())


#%%
#transformation costs = annualized capital costs + energy costs 
#annulized capital costs = Sum of diff. types of AC (number of AC * price * types of AC)

"""
Marginal transformation cost calculation:
ΔTSC = TSC_SSP - TSC_hist (2014 baseline)
All values expressed in constant 2020 USD
"""

import pandas as pd
import numpy as np

# --------------------------------------------------
# 1. Load AC quantity data (including hist scenario)
# --------------------------------------------------
file_path = r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0107\ac_quantity_province_with2014.xlsx"
data = pd.read_excel(file_path)

# --------------------------------------------------
# 2. Price conversion parameters
# --------------------------------------------------
cpi_2020 = 111.6
cpi_2025 = 118.5
exchange_rate_2020 = 6.9
alpha = 0.15
T = 10

# Capital recovery factor
crf = (alpha * (1 + alpha)**T) / ((1 + alpha)**T - 1)

# --------------------------------------------------
# 3. AC structures (2025 RMB prices)
# --------------------------------------------------

# Future SSP structure
ac_price_ssp_2025 = {
    'VSD 3P and above': 4700,
    'VSD 2P': 3100,
    'VSD 1P and 1.5P': 1850
}

ac_ratio_ssp = {
    'VSD 3P and above': 0.17,
    'VSD 2P': 0.15,
    'VSD 1P and 1.5P': 0.68
}

# Historical (2014) structure
ac_price_hist_2025 = {
    'FSD 3P and above': 3800,
    'FSD 2P': 2400,
    'FSD 1P and 1.5P': 1650,
    'VSD 3P and above': 4700,
    'VSD 2P': 3100,
    'VSD 1P and 1.5P': 1850
}

ac_ratio_hist = {
    'FSD 3P and above': 0.06,
    'FSD 2P': 0.10,
    'FSD 1P and 1.5P': 0.32,
    'VSD 3P and above': 0.05,
    'VSD 2P': 0.12,
    'VSD 1P and 1.5P': 0.35
}

# --------------------------------------------------
# 4. Convert 2025 RMB prices to annualized 2020 USD
# --------------------------------------------------

def convert_price_dict(price_dict):
    annual_cost = {}
    for k, price in price_dict.items():
        price_2020_rmb = price * (cpi_2020 / cpi_2025)
        price_2020_usd = price_2020_rmb / exchange_rate_2020
        annual_cost[k] = price_2020_usd * crf
    return annual_cost

annual_cost_ssp = convert_price_dict(ac_price_ssp_2025)
annual_cost_hist = convert_price_dict(ac_price_hist_2025)

# --------------------------------------------------
# 5. Calculate annualized capital cost by scenario
# --------------------------------------------------

def calculate_capital_cost(row):
    quantity = row['acq_prov_adjusted']
    
    if row['SSP'] == 'hist':
        ratios = ac_ratio_hist
        costs = annual_cost_hist
    else:
        ratios = ac_ratio_ssp
        costs = annual_cost_ssp
    
    total = 0
    for k in ratios:
        total += quantity * ratios[k] * costs[k]
    
    return total

data['capital_cost_USD'] = data.apply(calculate_capital_cost, axis=1)
data['capital_cost_milUSD'] = data['capital_cost_USD'] / 1e6

# --------------------------------------------------
# 6. Load energy and lives saved data
# --------------------------------------------------

energy_path = r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0902\lives_saved_per100k.xlsx"
energy_df = pd.read_excel(energy_path)

energy_df = energy_df[ energy_df['Scenario'].isin(['SSP585', 'SSP245', 'SSP126']) ]

energy_df = energy_df[ ['province_en', 'SSP', 'lives_saved', 'total_deaths', 'E_kWh100m', 'pop'] ]

# -------------------------
# Add historical (2014) scenario rows
# -------------------------

# Historical electricity consumption (unit: 100 million kWh)
hist_energy_dict = {
    'Anhui': 103.98, 'Beijing': 60.25, 'Chongqing': 70.89, 'Fujian': 125.03,
    'Gansu': 0.49, 'Guangdong': 437.03, 'Guangxi': 88.12, 'Guizhou': 1.91,
    'Hainan': 17.97, 'Hebei': 97.13, 'Heilongjiang': 1.24, 'Henan': 133.02,
    'Hubei': 111.81, 'Hunan': 116.28, 'InnerMongolia': 1.12, 'Jiangsu': 232.63,
    'Jiangxi': 73.27, 'Jilin': 0.92, 'Liaoning': 6.21, 'Ningxia': 0.34,
    'Qinghai': 0.01, 'Shaanxi': 34.34, 'Shandong': 122.73, 'Shanghai': 109.88,
    'Shanxi': 7.02, 'Sichuan': 77.89, 'Tianjin': 29.49, 'Tibet': 0.01,
    'Xinjiang': 1.47, 'Yunnan': 0.22, 'Zhejiang': 214.97
}

# Convert dictionary to DataFrame
hist_energy_df = pd.DataFrame({
    'province_en': list(hist_energy_dict.keys()),
    'SSP': 'hist',
    'lives_saved': pd.NA,
    'total_deaths': pd.NA,
    'E_kWh100m': list(hist_energy_dict.values()),
    'pop': pd.NA
})

# Append to original energy_df
energy_df = pd.concat([energy_df, hist_energy_df], ignore_index=True)

data = data.merge(
    energy_df,
    on=['province_en', 'SSP'],
    how='left'
)

# --------------------------------------------------
# 7. Energy cost calculation (2020 USD)
# --------------------------------------------------

unit_price_usd_per_kwh = 4367987.2 / 1e8

data['energy_cost_milUSD'] = (
    data['E_kWh100m'] * unit_price_usd_per_kwh * 100
)

# --------------------------------------------------
# 8. Total TSC per scenario
# --------------------------------------------------

data['TSC_milUSD'] = (
    data['capital_cost_milUSD'] +
    data['energy_cost_milUSD']
)

# --------------------------------------------------
# 9. Compute marginal ΔTSC relative to 2014 (hist)
# --------------------------------------------------

# Separate hist baseline
hist_df = data[data['SSP'] == 'hist'][
    ['province_en', 'TSC_milUSD']
].rename(columns={'TSC_milUSD': 'TSC_hist'})

# Merge baseline
data = data.merge(hist_df, on='province_en', how='left')

# Compute marginal cost
data['delta_TSC_milUSD'] = data['TSC_milUSD'] - data['TSC_hist']


# ==================================================
# 10. [NEW] Load GDP Data and Calculate Dynamic VSL
# ==================================================
file_path_gdp = r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0107\SSPs_GDP_Prov_v2.xlsx"

prov_map = {
    '安徽': 'Anhui', '北京': 'Beijing', '重庆': 'Chongqing', '福建': 'Fujian',
    '甘肃': 'Gansu', '广东': 'Guangdong', '广西': 'Guangxi', '贵州': 'Guizhou',
    '海南': 'Hainan', '河北': 'Hebei', '黑龙': 'Heilongjiang', '河南': 'Henan',
    '湖北': 'Hubei', '湖南': 'Hunan', '内蒙': 'InnerMongolia', '江苏': 'Jiangsu',
    '江西': 'Jiangxi', '吉林': 'Jilin', '辽宁': 'Liaoning', '宁夏': 'Ningxia',
    '青海': 'Qinghai', '陕西': 'Shaanxi', '山东': 'Shandong', '上海': 'Shanghai',
    '山西': 'Shanxi', '四川': 'Sichuan', '天津': 'Tianjin', '西藏': 'Tibet',
    '新疆': 'Xinjiang', '云南': 'Yunnan', '浙江': 'Zhejiang'
}

ssp_mapping = {'SSP1': 126, 'SSP2': 245, 'SSP5': 585}
ssp_gdp_list = []

# Read and process 2060 GDP scenarios
for sheet_name, scenario in ssp_mapping.items():
    df_ssp = pd.read_excel(file_path_gdp, sheet_name=sheet_name)
    target_year_col = 2060 if 2060 in df_ssp.columns else '2060'
    
    df_ssp_temp = df_ssp.iloc[:, 0:1].copy()
    df_ssp_temp.columns = ['province_cn']
    df_ssp_temp['GDP_2060_100mRMB'] = df_ssp[target_year_col]
    
    df_ssp_temp['prov_2chars'] = df_ssp_temp['province_cn'].str[:2]
    df_ssp_temp['province_en'] = df_ssp_temp['prov_2chars'].map(prov_map)
    df_ssp_temp = df_ssp_temp.dropna(subset=['province_en'])
    df_ssp_temp['SSP'] = scenario
    
    ssp_gdp_list.append(df_ssp_temp[['province_en', 'SSP', 'GDP_2060_100mRMB']])

df_ssp_all = pd.concat(ssp_gdp_list, ignore_index=True)

# Merge future GDP into main data
data = data.merge(df_ssp_all, on=['province_en', 'SSP'], how='left')

# Calculate Per Capita GDP for 2060
# Assumption: GDP is in 100 million RMB, pop is in absolute individuals.
# GDP_pc = (GDP_100mRMB * 10^8) / pop
data['GDP_pc_2060_RMB'] = (data['GDP_2060_100mRMB'] * 1e8) / data['pop']

# 2016 National Baseline Constants
national_gdp_pc_2016_RMB = 53980  # Baseline national per capita GDP in 2016 (NBS data)
vsl_base_china_milUSD = 1.70      # Jin et al., 2020 prices
vsl_base_global_milUSD = 2.64     # Carlson et al., 2020 prices
income_elasticity = 0.5

# Calculate Dynamic VSL (Formula 3)
data['VSL_dynamic_China_milUSD'] = vsl_base_china_milUSD * (data['GDP_pc_2060_RMB'] / national_gdp_pc_2016_RMB) ** income_elasticity
data['VSL_dynamic_Global_milUSD'] = vsl_base_global_milUSD * (data['GDP_pc_2060_RMB'] / national_gdp_pc_2016_RMB) ** income_elasticity

# For 'hist' scenario, populate with NA or base values to avoid math errors
data.loc[data['SSP'] == 'hist', ['VSL_dynamic_China_milUSD', 'VSL_dynamic_Global_milUSD']] = np.nan


# --------------------------------------------------
# 11. Compute benefits and BCR (Updated with Dynamic VSL)
# --------------------------------------------------

# Benefit using China Dynamic VSL
data['Benefit_milUSD'] = data['lives_saved'] * data['VSL_dynamic_China_milUSD']
data['BCR'] = data['Benefit_milUSD'] / data['delta_TSC_milUSD']

# Benefit using Global Dynamic VSL
data['Benefit_milUSD_global'] = data['lives_saved'] * data['VSL_dynamic_Global_milUSD']
data['BCR_global'] = data['Benefit_milUSD_global'] / data['delta_TSC_milUSD']


# --------------------------------------------------
# 12. Tech_Efficiency
# --------------------------------------------------
# (Reloading energy to get Tech scenarios, as in your original code)
energy_df_tech = pd.read_excel(energy_path)

energy_df_tech = energy_df_tech[ energy_df_tech['Scenario'].isin(['SSP585_Tech', 'SSP245_Tech', 'SSP126_Tech']) ]

# Rename Scenario to SSP format to match main dataframe logically (strip '_Tech')
energy_df_tech['SSP'] = energy_df_tech['Scenario'].astype(str).str.extract(r'(\d+)').astype(int)

energy_df_tech = energy_df_tech[ ['province_en', 'SSP', 'E_kWh100m'] ]

energy_df_tech['energy_cost_milUSD_tech'] = (
    energy_df_tech['E_kWh100m'] * unit_price_usd_per_kwh * 100
)

energy_df_tech = energy_df_tech.rename(
    columns={'E_kWh100m': 'E_kWh100m_tech'}
)

data = data.merge(
    energy_df_tech[['province_en', 'SSP', 'E_kWh100m_tech', 'energy_cost_milUSD_tech']],
    on=['province_en', 'SSP'],
    how='left'
)

data['TSC_milUSD_tech'] = (
    data['capital_cost_milUSD'] +
    data['energy_cost_milUSD_tech']
)

data['delta_TSC_milUSD_tech'] = data['TSC_milUSD_tech'] - data['TSC_hist']

# Use the newly calculated dynamic benefits for the Tech BCR calculations as well
data['BCR_tech'] = data['Benefit_milUSD'] / data['delta_TSC_milUSD_tech']
data['BCR_tech_global'] = data['Benefit_milUSD_global'] / data['delta_TSC_milUSD_tech']


# output
output_path = r'D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0107\full_results_BCR_dynamicVSL.xlsx'
data.to_excel(output_path, index=False)

#%% from mil to bil
import pandas as pd
# 读取数据
data = pd.read_excel(r'D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0107\full_results_BCR_dynamicVSL.xlsx')
# 定义要转换的列
cost_columns = ['delta_TSC_milUSD', 'delta_TSC_milUSD_tech']
benefit_columns = ['Benefit_milUSD', 'Benefit_milUSD_global']

all_mil_columns = cost_columns + benefit_columns

# 方法1：最清晰、最推荐的方式（逐列创建新列）
for col in all_mil_columns:
    new_col_name = col.replace('_milUSD', '_bilUSD')
    data[new_col_name] = data[col] / 1000


# 检查一下新生成的列是否正确
print("新生成的 bilUSD 列：")
print(data[[c.replace('_milUSD', '_bilUSD') for c in all_mil_columns]].head())

data.to_excel(r'D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0107\full_results_BCR_with_dynamicVSL_bilUSD.xlsx', index=False)

#%% data loading and region colors

import pandas as pd
import matplotlib.pyplot as plt
import numpy as np
import os
from adjustText import adjust_text

# 读取数据
data = pd.read_excel(r'D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0107\full_results_BCR_with_dynamicVSL_bilUSD.xlsx')
drop_prov = ["Tibet", "Qinghai", "Hainan"]
data = data[~data["province_en"].isin(drop_prov)]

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

# 调整后 EN
region_colors = {'Northeast China': '#1a94aa',
 'Northwest China': '#1a5289',
 'North China': '#8e6599',
 'East China': '#4eaa4d',
 'Central China': '#e4a68e',
 'Southwest China': '#d71a1a',
 'South China': '#a41a3b'}

# 输出路径
output_dir = r'D:\Research\CITYU\paper\on progress\马腾-空调暴露\figures_BCR_dynamicVSL'
os.makedirs(output_dir, exist_ok=True)

# SSP 情景
ssp_list = [126, 245, 585]

# 两种成本口径
cost_columns = ['delta_TSC_bilUSD', 'delta_TSC_bilUSD_tech']

# 两种 benefit 口径
# no global!
benefit_columns = ['Benefit_bilUSD'] #, 'Benefit_bilUSD_global']

# 气泡缩放

for ssp in ssp_list:
    df_ssp = data[data['SSP'] == ssp].copy()
    
    x_max_all = df_ssp[cost_columns].max().max()
    y_max_all = df_ssp[benefit_columns].max().max()
    
    x_margin = x_max_all * 0.06   
    y_margin = y_max_all * 0.06
    xlim = (-x_margin, x_max_all * 1.08)
    ylim = (-y_margin, y_max_all * 1.12)
    
    for cost_col in cost_columns:
        for benefit_col in benefit_columns:
            
            plt.figure(figsize=(6, 6), dpi=100)
            ax = plt.gca()
            ax.yaxis.set_major_locator(plt.MaxNLocator(integer=True))

            plt.fill_between(
                x=[-x_margin, xlim[1]],
                y1=[-y_margin, xlim[1]],
                y2=ylim[1],
                color='lightgreen',
                alpha=0.12,
                zorder=1
            )

            plt.fill_between(
                x=[-x_margin, xlim[1]],
                y1=-y_margin,
                y2=[-y_margin, xlim[1]],
                color='mistyrose',
                alpha=0.18,
                zorder=1
            )

            # 1:1 
            plt.plot([-x_margin, xlim[1]], [-y_margin, xlim[1]],
                     color='gray', ls='--', lw=1.3,
                     zorder=3)
            
            point_colors = df_ssp['region'].map(region_colors)

            plt.scatter(
                df_ssp[cost_col],
                df_ssp[benefit_col],
                s=700,
                color=point_colors,
                edgecolor='white',
                linewidth=0.4,
                alpha=0.7,
                zorder=10
            )

            # 分别获取 Y 轴最高（最受益）和 X 轴最高（最贵）的各 3 个点
            top_benefit_list = df_ssp[benefit_col].nlargest(4).index.tolist()
            top_cost_list = df_ssp[cost_col].nlargest(3).index.tolist()
            
            # 取并集并确保云南在内（如果还没被包含的话）
            label_indices = list(set(top_benefit_list + top_cost_list))
            if 'Yunnan' in df_ssp.index and 'Yunnan' not in label_indices:
                label_indices.append('Yunnan')

            texts = []
            for idx in label_indices:
                row = df_ssp.loc[idx]
                # 再次确认 province_en 存在且不是空
                prov_name = row['province_en'] if 'province_en' in row else idx
                
                t = plt.text(
                    row[cost_col],
                    row[benefit_col],
                    prov_name,
                    fontsize=10,
#                    fontweight='bold',
                    ha='center',
                    va='top',
                    color='black',
                    zorder=15,
                    bbox=dict(facecolor='white', alpha=0.4, edgecolor='none', pad=1.2)
                )
                texts.append(t)

            # 使用 adjust_text 优化位置（如果不想要也可以删掉这部分手动偏置）
#            adjust_text(texts, arrowprops=dict(arrowstyle='->', color='gray', lw=0.5))

            plt.xlim(xlim)
            plt.ylim(ylim)

            # --- 修改 1 & 2: 英语标签与动态标题 ---
            plt.xlabel('Transformation Costs (Billion USD)', fontsize=16, fontweight='bold')
            plt.ylabel('Monetized Benefit (Billion USD)', fontsize=16, fontweight='bold')
            
            # 根据列名后缀判断是 tech 还是 global
            suffix = "tech" if "tech" in cost_col else "global" if "global" in benefit_col else ""
            title_str = f"SSP{ssp}_{suffix}" if suffix else f"SSP{ssp}"
            plt.title(title_str, fontsize=15, fontweight='bold')

            plt.grid(True, ls=':', alpha=0.35, zorder=0)
            
            # --- 修改 3: 移除 Legend，优化保存 ---
            plt.tight_layout()

            # 保存
            filename = f'{title_str}_{cost_col}_{benefit_col}.png'
            # 增加 bbox_inches='tight' 确保没有白边
            plt.savefig(os.path.join(output_dir, filename), dpi=600, bbox_inches='tight')
            plt.close()
            

#%% how is your vsl going babe
#yeah old staff 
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


# ========== 2️⃣ 构造三个 SSP 的宽表 ==========
df_all = data[["province_en", "SSP", "unit_cost_milUSD_tech"]].copy()

df_pivot = df_all.pivot(
    index="province_en",
    columns="SSP",
    values="unit_cost_milUSD_tech"
)

df_pivot = df_pivot.drop('hist', axis=1)
df_pivot.columns = ["SSP126", "SSP245", "SSP585"]
df_pivot = df_pivot.reset_index()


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


# ========== 6️⃣ VSL 阈值 ==========
vsl_cn = 1.7
vsl_global = 2.6
vsl_us = 9.5

ymax = df_pivot["max_cost"].max() * 1.1


# ========== 7️⃣ 开始作图 ==========
plt.figure(figsize=(18 , 6))

# 背景区
plt.axhspan(0, vsl_cn, color='lightgreen', alpha=0.12)
plt.axhspan(vsl_cn, vsl_global, color='mistyrose', alpha=0.18)
plt.axhspan(vsl_global, vsl_us, color='mistyrose', alpha=0.18)
plt.axhspan(vsl_us, ymax*1.2, color='#ffe0b2', alpha=0.25)

# 阈值线
plt.axhline(vsl_cn, linestyle='--', linewidth=1.2)
plt.axhline(vsl_global, linestyle='--', linewidth=1.2)
plt.axhline(vsl_us, linestyle='--', linewidth=1.2)

# ✅ 情景范围（126–585）
plt.vlines(
    x=df_pivot["province_en"],
    ymin=df_pivot["min_cost"],
    ymax=df_pivot["max_cost"],
    color='gray',
    linewidth=1,
    alpha=0.6,
    zorder=2
)

# 主散点（SSP245）
plt.scatter(
    df_pivot["province_en"],
    df_pivot["SSP245"],
    c=df_pivot["region"].map(region_colors),
    edgecolor='black',
    linewidth=0.4,
    s=220,
    alpha=0.85,
    zorder=3
)

plt.xticks(rotation=90, fontsize=16)
plt.ylabel("Unit cost (mil USD per life saved)", fontsize =16)
plt.title("SSP245 – Unit Cost with Technological Progress", fontsize=24)

plt.ylim(0, ymax*1.2)
plt.tight_layout()
# 保存文件

plt.savefig(rf'D:\Research\CITYU\paper\on progress\马腾-空调暴露\figures_BCR_dynamicVSL\SSP245_UNITCOSTVSL.png', dpi=300)
plt.close()

#plt.show()

#%% we now have penetration rate vs BCR
import pandas as pd
import numpy as np

# 1. Load Datasets
ac_path = r'D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0902\AC_atleastone_poisson.csv'
pop_path = r"D:\Research\LEEEP\PKU\Doctoral Research\Final Thesis\data\pop_in_the_year.xlsx"
bcr_path = r'D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0107\full_results_BCR_with_dynamicVSL_bilUSD.xlsx'

df_ac = pd.read_csv(ac_path)
df_pop = pd.read_excel(pop_path)
df_bcr = pd.read_excel(bcr_path)

# ==================================================
# 2. Pre-processing: Scenario Alignment
# ==================================================
# Map SSP1/2/5 from AC data to 126/245/585 in BCR data
scenario_map = {'SSP1': 126, 'SSP2': 245, 'SSP5': 585}
df_ac['SSP'] = df_ac['scenario'].map(scenario_map)

# Extract integer SSP values from population data for matching
df_pop['SSP_num'] = df_pop['SSP'].astype(str).str.extract(r'(\d+)').astype(int)
df_pop = df_pop[df_pop["year"].astype(str) == "2060"]
# ==================================================
# 3. Merge AC and Population Data (Triple-Lock for Accuracy)
# ==================================================
# We use 'province_en', 'SSP/SSP_num', and 'District' to avoid 
# duplicate county names across different provinces.

join_keys_left = ['province_en', 'SSP', 'District']
join_keys_right = ['province_en', 'SSP_num', 'Nearest_District']

for col in join_keys_left:
    df_ac[col] = df_ac[col].astype(str).str.strip()

for col in join_keys_right:
    df_pop[col] = df_pop[col].astype(str).str.strip()

df_merged = pd.merge(
    df_ac, 
    df_pop[['province_en', 'Nearest_District', 'SSP_num', 'pop_in_2019', 'pop_in_year']], 
    left_on=join_keys_left, 
    right_on=join_keys_right, 
    how='inner'
)

# ==================================================
# 4. Calculate Province-level Weighted Penetration
# ==================================================
def weighted_avg_dynamic(group):
    """
    Apply population-weighted averaging to aggregate county data to provincial level.
    P_2014 is weighted by 2019 population (as a proxy for baseline distribution).
    P_2060 is weighted by 2060 projected population.
    """
    d = {}
    
    # 2014 Weighted Average (Baseline)
    pop_2019_total = group['pop_in_2019'].sum()
    if pop_2019_total > 0:
        d['P_2014_prov'] = (group['P_2014'] * group['pop_in_2019']).sum() / pop_2019_total
    else:
        d['P_2014_prov'] = np.nan
        
    # 2060 Weighted Average (Future projection)
    pop_2060_total = group['pop_in_year'].sum()
    if pop_2060_total > 0:
        d['P_2060_prov'] = (group['P_2060'] * group['pop_in_year']).sum() / pop_2060_total
    else:
        d['P_2060_prov'] = np.nan
        
    return pd.Series(d)

# Execute the grouping and weighted average calculation
df_prov_ac = df_merged.groupby(['province_en', 'SSP']).apply(weighted_avg_dynamic).reset_index()

# ==================================================
# 5. Merge with BCR Results
# ==================================================
# Ensure SSP columns are consistently typed for merging
df_prov_ac['SSP'] = df_prov_ac['SSP'].astype(str).str.strip().astype(int)
df_bcr['SSP'] = pd.to_numeric(df_bcr['SSP'], errors='coerce')
df_bcr = df_bcr.dropna(subset=['SSP']) 
df_bcr['SSP'] = df_bcr['SSP'].astype(int)

final_df = pd.merge(
    df_prov_ac, 
    df_bcr, 
    on=['province_en', 'SSP'], 
    how='inner'
)
# Export the refined dataset for Figure 5g plotting
output_path = r'D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0107\penetration_vs_BCR.xlsx'
final_df.to_excel(output_path, index=False)

#%% continue
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
from matplotlib.ticker import ScalarFormatter

# 过滤掉不需要的省份
drop_prov = ["Tibet", "Qinghai", "Hainan"]
final_df = final_df[~final_df["province_en"].isin(drop_prov)]

# 提取 SSP245 主数据
df_245 = final_df[final_df['SSP'] == 245].set_index('province_en')

# 计算所有情景的 min/max
bcr_min = final_df.groupby('province_en')['BCR_tech'].min()
bcr_max = final_df.groupby('province_en')['BCR_tech'].max()

# 合并绘图数据
plot_df = pd.DataFrame({
    'P_2060': df_245['P_2060_prov'],
    'BCR_245': df_245['BCR_tech'],
    'BCR_min': bcr_min,
    'BCR_max': bcr_max
}).dropna()

# ==========================================
# 开始画图
# ==========================================
plt.style.use('seaborn-v0_8-whitegrid')
fig, ax = plt.subplots(figsize=(12, 4))

# 1. 关键修改：设置 Y 轴为对数刻度，彻底解决“云南冲天”导致的留白
ax.set_yscale('log')

# 2. 优化误差线：将 vlines 换成有 cap 的 errorbar，更有学术感
y_err = [plot_df['BCR_245'] - plot_df['BCR_min'], 
         plot_df['BCR_max'] - plot_df['BCR_245']]

ax.errorbar(
    x=plot_df['P_2060'], 
    y=plot_df['BCR_245'], 
    yerr=y_err, 
    fmt='none', 
    ecolor='gray', 
    elinewidth=1.5, 
    capsize=4, 
    alpha=0.4, 
    zorder=1,
    label='Climate Scenarios Range (SSP126-585)'
)

# 3. 画主散点 (修正颜色：低普及红 -> 高普及蓝)
scatter = ax.scatter(
    plot_df['P_2060'], 
    plot_df['BCR_245'], 
    c=plot_df['P_2060'], 
    cmap='RdYlBu', # 低普及红，高普及蓝
    s=220, 
    edgecolors='black', 
    linewidth=0.8,
    alpha=0.9,
    zorder=3 # 确保点在误差线上面
)

# 4. 对数尺度下的拟合逻辑
# 在对数坐标下，我们拟合 log10(BCR)，这样曲线才符合视觉逻辑
x_fit = np.linspace(plot_df['P_2060'].min(), plot_df['P_2060'].max(), 100)
# 拟合 log 后的数据
poly_coeffs = np.polyfit(plot_df['P_2060'], np.log10(plot_df['BCR_245']), 2)
poly_eqn = np.poly1d(poly_coeffs)

ax.plot(
    x_fit, 
    10**poly_eqn(x_fit), # 还原回原始尺度
    color='darkred', 
    linestyle='--', 
    linewidth=2, 
    alpha=0.8, 
    zorder=2,
    label='Polynomial Fit (Log-scale)'
)

# 5. 画 BCR=1 的基准线
ax.axhline(y=1, color='black', linestyle=':', linewidth=1.5, label='Break-even (BCR=1)')

# 6. 自动标注关键省份
top_bcr_provs = plot_df['BCR_245'].nlargest(5).index.tolist()
low_p_provs = plot_df['P_2060'].nsmallest(1).index.tolist()
label_provs = list(set(top_bcr_provs + low_p_provs))

for prov in label_provs:
    ax.annotate(
        prov,
        (plot_df.loc[prov, 'P_2060'], plot_df.loc[prov, 'BCR_245']),
        xytext=(8, 8), textcoords='offset points',
        fontsize=10, fontweight='bold', 
        bbox=dict(facecolor='white', alpha=0.5, edgecolor='none', pad=1) # 加个白色微底色防止被线干扰
    )

# ==========================================
# 装饰与美化
# ==========================================
# 强制让 Y 轴显示正常数字而不是科学计数法
ax.yaxis.set_major_formatter(ScalarFormatter())
# 手动设置一些有意义的刻度
#ax.set_yticks([0.5, 1, 2, 5, 10, 20, 50, 100])
ax.set_yticks([0.5, 1, 2, 5, 10])

cbar = plt.colorbar(scatter, ax=ax)
#cbar.set_label('Projected AC Penetration in 2060', fontsize=11)
tick_locator = mtick.MaxNLocator(nbins=5) # 自动寻找合适的刻度数量
cbar.locator = tick_locator
cbar.formatter = mtick.PercentFormatter(1.0) # 将 0.925 转为 92.5%
cbar.update_ticks()


ax.set_xlabel('Projected AC Penetration in 2060', fontsize=13, fontweight='bold')
ax.set_ylabel('Benefit-Cost Ratio', fontsize=13, fontweight='bold')
ax.set_title('Economic returns on AC adoption in 2060', fontsize=15, fontweight='bold', pad=15)
ax.xaxis.set_major_formatter(mtick.PercentFormatter(1.0))
ax.legend(loc='upper right', frameon=True)
# 在左上角（空白处）增加一个文本说明
#ax.text(0.05, 0.95, "Cognitive Trap Zone:\nHigh BCR, Low Baseline", 
#        transform=ax.transAxes, verticalalignment='top', 
#        bbox=dict(boxstyle='round,pad=0.5', facecolor='yellow', alpha=0.1))


plt.tight_layout()
plt.savefig(rf'D:\Research\CITYU\paper\on progress\马腾-空调暴露\figures_BCR_dynamicVSL\SSP245_BCR.png', dpi=300)
#plt.show()
plt.close()
