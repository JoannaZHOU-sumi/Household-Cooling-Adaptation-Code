# -*- coding: utf-8 -*-
"""
Created on Thu Jan  8 13:34:49 2026

@author: zhouz
"""
import pandas as pd

# =========================
# 1. 读入数据
# =========================

pop_path = r"D:\Research\LEEEP\PKU\Doctoral Research\Final Thesis\data\pop_in_the_year.xlsx"
base_path = r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0902\final_base_dataset.xlsx"

pop_df = pd.read_excel(pop_path)
base_df = pd.read_excel(base_path)

# =========================
# 2. 列名统一，便于 merge
# =========================

pop_df = pop_df.rename(columns={
    "year": "Year",
    "Nearest_District": "District"
})

# =========================
# 3. （强烈建议）统一类型 & 清洗字符串
# =========================

for col in ["Year", "SSP"]:
    pop_df[col] = pop_df[col].astype(str)
    base_df[col] = base_df[col].astype(str)

for col in ["province_en", "District"]:
    pop_df[col] = pop_df[col].str.strip()
    base_df[col] = base_df[col].str.strip()

# =========================
# 4. 只保留需要的人口列
# =========================

pop_df = pop_df[
    ["Year", "province_en", "District", "SSP", "pop_in_2019", "pop_in_year"]
]

# =========================
# 5. 四键 left join
# =========================

final_df = base_df.merge(
    pop_df,
    on=["Year", "province_en", "District", "SSP"],
    how="left"
)

# =========================
# 6. 输出结果
# =========================

output_path = r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0107\final_socioecon_dataset.xlsx"
final_df.to_excel(output_path, index=False)

print("✅ 匹配完成，文件已输出：")
print(output_path)
#%%
import pandas as pd

# =========================
# 1. 读取已经清理好的表格
# =========================

input_path = r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0107\final_socioecon_dataset.xlsx"
df = pd.read_excel(input_path)

# =========================
# 2. 按 SSP × province_en 聚合人口
# =========================

# 计算每个省每个 SSP 的总人口
pop_agg = (
    df.groupby(["SSP", "province_en"], as_index=False)["pop_in_year"]
    .sum()
    .rename(columns={"pop_in_year": "pop_p_in_year"})
)

# =========================
# 3. 将省级总人口合并回原表
# =========================

df = df.merge(
    pop_agg,
    on=["SSP", "province_en"],
    how="left"
)

# =========================
# 4. 输出到新文件
# =========================

output_path = r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0107\ac_quantity.xlsx"
df.to_excel(output_path, index=False)

print("✅ 省级人口加权完成，文件已输出：")
print(output_path)

#%%

import pandas as pd

# =========================
# 1. 读取之前处理好的表格
# =========================
ac_quantity_path = r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0107\ac_quantity.xlsx"
df = pd.read_excel(ac_quantity_path)

# =========================
# 2. 读取原始江的数据
# =========================
jiang_path = r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0107\ac_quantity_originalfromJiang.xlsx"
jiang_df = pd.read_excel(jiang_path)

# =========================
# 3. 只保留需要的列
#    假设原数据中列名为 2060
# =========================
jiang_df = jiang_df[["scenario", "province_en", 2060]]  # 2060列名就是整数2060
jiang_df = jiang_df.rename(columns={2060: "acq_prov"})

# =========================
# 4. 按 scenario + province_en merge
# =========================
df = df.merge(
    jiang_df,
    on=["scenario", "province_en"],
    how="left"
)

# =========================
# 5. 计算权重 w = pop_in_year / pop_p_in_year
# =========================
df["w"] = df["pop_in_year"] / df["pop_p_in_year"]

# =========================
# 6. 计算县级空调数量 acq_county = w * acq_prov
# =========================
df["acq_county"] = df["w"] * df["acq_prov"]

# =========================
# 7. 计算气候变化影响下的县级空调数量 acq_county_adjusted = acq_county * value
# =========================
df["acq_county_adjusted"] = df["acq_county"] * df["value"]

# =========================
# 8. 输出结果
# =========================
output_path = r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0107\ac_quantity_with_county.xlsx"
df.to_excel(output_path, index=False)

print("✅ acq_county 计算完成，文件已输出：")
print(output_path)

#%% province level

import pandas as pd

# =========================
# 1. 读取刚刚生成的县级表格
# =========================
county_path = r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0107\ac_quantity_with_county.xlsx"
df = pd.read_excel(county_path)

# =========================
# 2. 按 province_en + SSP 聚合 acq_county_adjusted
# =========================
province_df = (
    df.groupby(["SSP", "province_en"], as_index=False)["acq_county_adjusted"]
    .sum()
    .rename(columns={"acq_county_adjusted": "acq_prov_adjusted"})
)

# =========================
# 3. 输出结果
# =========================
output_path = r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0107\ac_quantity_province.xlsx"
province_df.to_excel(output_path, index=False)

print("✅ 省级空调数量计算完成，文件已输出：")
print(output_path)



