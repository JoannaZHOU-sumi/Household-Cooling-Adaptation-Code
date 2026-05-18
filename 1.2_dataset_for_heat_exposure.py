# -*- coding: utf-8 -*-
"""
Created on Mon Jun 16 12:09:55 2025

@author: zhouz
"""

#%% for martin's heat exposure 
#fr'D:\Research\LEEEP\PKU\PAPER\马腾-空调暴露\data\heatwave_SSP{SSP}_{percentile:.2f}_c{consecutive_days}_{year_target}.csv'
#year target are all 2065 but actually they refer to year 2060(2055-2065 average after bias)
# i have total number of days: Days Exceeding Threshold
# so without adapatation the population exposure should be: annual population * days of exposure
# with adaptation then :  annual population * days of exposure * (1-Pj)
# but martin says he has no Pj but delta Pj
#%% combine all climate model resultsimport os
import os
import pandas as pd

ssp = "126"
year = 2065
input_dir = r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0902\model_results"
output_dir = r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0902"
os.makedirs(output_dir, exist_ok=True)

all_files = [f for f in os.listdir(input_dir) if f.endswith(f"ssp{ssp}_{year}.csv")]
print(f"找到 {len(all_files)} 个模型文件 for SSP{ssp} {year}")

dfs = []
for file in all_files:
    model_name = file.split("_")[1]
    df = pd.read_csv(os.path.join(input_dir, file), usecols=["Longitude", "Latitude", "HighTempDays"])
    df = df.rename(columns={"HighTempDays": model_name})
    dfs.append(df)

# ⬇️ 直接 concat → 不会出现 Cartesian join
df_wide = pd.concat(dfs, axis=1)

# 去掉重复的经纬度列，只保留第一组
df_wide = df_wide.loc[:, ~df_wide.columns.duplicated()]

# 插入 SSP 列
df_wide.insert(2, "SSP", f"{ssp}")


output_file = os.path.join(output_dir, f"heatwave_SSP{ssp}_allmodels_wide.csv")
df_wide.to_csv(output_file, index=False)
print(f"✅ 保存完成: {output_file}, shape={df_wide.shape}")



#%% from tif tot csv data
#这个本质上其实是 2060年由于气候变化引起的CDD变化所导致的每百户空调拥有量的变化，原本的P0可见data下面的excel文档
import rasterio
import os
import numpy as np

# 设置文件夹路径
folder_path = r"D:\Research\LEEEP\PKU\PAPER\马腾-空调暴露\data"
file_names = ["SSP126_deltaP.tif", "SSP245_deltaP.tif", "SSP585_deltaP.tif"]
# 遍历处理每个文件
for file in file_names:
    file_path = os.path.join(folder_path, file)
    
    with rasterio.open(file_path) as src:
        data = src.read(1)  # 读取第一个波段
        transform = src.transform
        nodata = src.nodata
        
        # 获取行列数
        rows, cols = data.shape

        # 创建网格索引
        row_indices, col_indices = np.meshgrid(np.arange(rows), np.arange(cols), indexing='ij')

        # 计算经纬度坐标
        lon, lat = rasterio.transform.xy(transform, row_indices, col_indices)
        lon = np.array(lon)
        lat = np.array(lat)

        # 展开为一维
        flat_lon = lon.flatten()
        flat_lat = lat.flatten()
        flat_val = data.flatten()

        # 去除 nodata
        mask = ~np.isclose(flat_val, nodata) if nodata is not None else ~np.isnan(flat_val)

        df = pd.DataFrame({
            "lon": flat_lon[mask],
            "lat": flat_lat[mask],
            "value": flat_val[mask]
        })

        # 导出为 CSV（你也可以改成 .xlsx）
        output_csv = os.path.join(folder_path, file.replace(".tif", ".csv"))
        df.to_csv(output_csv, index=False)
        print(f"✅ 提取完成: {output_csv}, 共 {len(df)} 条记录")
    
#according to martin, equals to 1 means no change due to climate change, larger
#than 1 means cliame change lead to high AC penetration there, vice versa
#%%
# 现在这个算法有一点问题，待更新： 如果value=0.9那么其实计算出来的avoided exposure days也是正的。
#所以我用了value-1
# 这个代码是纯Meanmodel没有其他的
import pandas as pd
import numpy as np
from scipy.spatial import cKDTree
import os

# 设置路径
base_path = r'D:\Research\CITYU\paper\on progress\马腾-空调暴露\data'
SSPs = ['126', '245', '585']

for SSP in SSPs:
    # 读取第一组数据
    file1 = os.path.join(base_path, f'SSP{SSP}_deltaP.csv')
    df1 = pd.read_csv(file1)
    df1.columns = [col.strip() for col in df1.columns]
    coords1 = df1[['lon', 'lat']].values

    # 读取第二组数据（新格式）
    file2 = os.path.join(base_path, f'heatwave_SSP{SSP}_allmodels_wide.csv')
    df2 = pd.read_csv(file2)
    df2.columns = [col.strip() for col in df2.columns]

    # 取出经纬度和SSP
    coords2 = df2[['Longitude', 'Latitude']].values

    # 找出所有模型列（除去经纬度和SSP）
    model_cols = [c for c in df2.columns if c not in ['Longitude', 'Latitude', 'SSP']]

    # 建立空间索引
    tree = cKDTree(coords2)
    distances, indices = tree.query(coords1, k=5, distance_upper_bound=np.inf)

    # 用字典存储所有模型匹配结果
    matched_results = {f'days_{model}': [] for model in model_cols}

    for i, inds in enumerate(indices):
        valid_inds = inds[np.isfinite(distances[i])]
        if len(valid_inds) == 0:
            for model in model_cols:
                matched_results[f'days_{model}'].append(np.nan)
        else:
            for model in model_cols:
                values = df2.iloc[valid_inds][model].values
                matched_results[f'days_{model}'].append(np.nanmax(values))  # 取最大值

    # 将匹配结果合并到 df1
    for col_name, values in matched_results.items():
        df1[col_name] = values

    # 添加 SSP 信息列
    df1['SSP'] = SSP

    # 保存
    out_path = os.path.join(r'D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0902', f'SSP{SSP}_deltaP_with_days_allmodels.csv')
    df1.to_csv(out_path, index=False)
    print(f"处理完成：{out_path}")


#目前还缺除以家庭规模和人口，具体原因见下

#%% 社会经济数据合并
#2060年由于气候变化所得到的每百户家庭的空调变化率delta P * HW days = 由于气候变化所导致的空调渗透率变化所带来的avoided exposure比例
#假设2060年每户空调拥有量计算普及率（比如1~3）所以是delta P/(1~3)以此来计算空调渗透率的变化，我就可以作出 在不同的每户空调的拥有量的假设下（1~3）的普及率的变化，然后就可以计算出P0对应的普及率，P1对应的普及率，从而计算出所规避了多少天，然后减少的天数就是超额死亡的健康结果。
#20250619 update: 然后这个deltaP=value=由于CDD变化所导致的每百户空调拥有量的变化比例（according to Martin，就是S1/S0)
#所以我如果想要知道普及率其实根据漫玉说的就是空调总量除以户均空调量/总户数？？
#然后这个上面的deltaP=户均空调量
#如果我有所放弃就是deltaP/家庭规模=2060年由于CDD变化引起的人均空调变化
#（deltaP-1）/家庭规模*EXPOSURE DAYS*POP = 规避的人·天暴露量
#然后再乘以对应地区的RR和daily deaths rate...就是规避的死亡了。probably

#首先，这个是我自己调整过之后的区县级日均死亡数据：
#是用CDC给的过去平均日均死亡&考虑了未来人口增速变化（省级姜彤老师）按照的结果

import pandas as pd
import numpy as np
import dask.dataframe as dd


# 用来补孔的数据
future_deaths = pd.read_excel(r'D:\Research\LEEEP\PKU\Doctoral Research\Final Thesis\data\future_deaths_updated0923.xlsx')
print(future_deaths.columns)
#原始数据不知道为什么宁夏被写成了内蒙古（英文和province_short)
#手动 改掉了 但注意啊！
# 将数据从宽格式转换为长格式
future_deaths_long = pd.melt(future_deaths, 
                              id_vars=['mcode_county', 'Province', 'province_en', 'City', 'District', 'province_cnshort', 'scenario'], 
                              var_name='Year', 
                              value_name='daily_deaths')

print(future_deaths_long.head)
# 确保 'year' 列的数据类型为字符串或整数
future_deaths_long['Year'] = future_deaths_long['Year'].astype(int)
# 将 Pandas DataFrame 转换为 Dask DataFrame
future_deaths_long = dd.from_pandas(future_deaths_long, npartitions=8)  # 1140960行数据
#只需要2060
future_deaths_long = future_deaths_long[future_deaths_long['Year'] == 2060]

#####################
### household size###
#####################

# 路径设置
fam_path = r'D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\【重要】空调制冷模块原始数据.xlsx'

# 读取 sheet
fam_df = pd.read_excel(fam_path, sheet_name='人口及家庭规模_全')
fam_df.columns = fam_df.columns.map(str)

# 删除第35-36和69-70行（注意索引从0开始）
fam_df_clean = fam_df.drop(index=[0,32, 33,34, 66, 67,68])

# 仅保留需要的三列：SSPs、Prov、2060年家庭规模
fam_df_clean = fam_df_clean[['SSPs', 'Prov', '2060']].copy()
fam_df_clean.columns = ['SSP', 'province_en', 'household_size_2060']

# 将 SSP 和 scenario 都转换为统一的小写或大写（避免因大小写不一致匹配失败）
fam_df_clean['SSP'] = fam_df_clean['SSP'].str.upper()
future_deaths_long['scenario'] = future_deaths_long['scenario'].str.upper()

# 执行合并（左表是死亡数据，右表是家庭规模数据）
merged_df = future_deaths_long.merge(
    fam_df_clean,
    how='left',
    left_on=['scenario', 'province_en'],
    right_on=['SSP', 'province_en']
)

# 删除多余的合并键列（可选）
merged_df = merged_df.drop(columns=['SSP'])
# 筛选掉 scenario 为 SSP3 和 SSP4 的数据，只保留 SSP1、SSP2、SSP5
merged_df = merged_df[merged_df['scenario'].isin(['SSP1', 'SSP2', 'SSP5'])]
merged_df = merged_df.compute()

###到这里，就有了一个未来2060年的区县级别的日均死亡人数（POP*daily death rate)+该地区所在省份的家庭规模
#（deltaP-1）/家庭规模*EXPOSURE DAYS*POP = 规避的人·天暴露量
#然后再乘以对应地区的RR和daily deaths rate...就是规避的死亡了。probably
#pop和daily deaths rate合并 所以只缺这个地区的RR了。不需要额外考虑人口（已计算）除非想算人均
# CDC
rr_cdc_df = pd.read_csv(r'D:\Research\LEEEP\PKU\Doctoral Research\开题\数据\热浪超额死亡.csv', encoding = 'gbk')

# 创建一个包含每个省及其唯一暴反值的 DataFrame
rr_cdc = rr_cdc_df.groupby('省')['暴反'].first().reset_index()

# 重命名列以便于理解
rr_cdc.columns = ['Province', 'RR_CDC']

# 合并数据框
merged_df = merged_df.merge(rr_cdc, on='Province', how='left', suffixes=('', '_rr_cdc'))

# 保存合并后的数据
output_file = os.path.join(r'D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0902', f'provincial_socioecon_2060.csv')
merged_df.to_csv(output_file, index=False, encoding='utf-8-sig')
print(f"已保存合并后的文件: {output_file}")

#%%
import pandas as pd
import numpy as np
from scipy.spatial import cKDTree
import os

# -----------------------------
# 1. 读取 merged_df 和 坐标数据
# -----------------------------
# 假设你已经得到 merged_df（注意，这必须是 Pandas DataFrame 而不是 Dask）
# 读取坐标数据
coord_path = r"D:\Research\LEEEP\PKU\Doctoral Research\Final Thesis\data\coordinates.xlsx"
coord_df = pd.read_excel(coord_path)
merged_path = r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0902\provincial_socioecon_2060.csv"
merged_df = pd.read_csv(merged_path)
# 合并经纬度信息
merged_df = merged_df.merge(coord_df[['mcode_county', 'Longitude', 'Latitude']], on='mcode_county', how='left')
output_file = os.path.join(r'D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0902', f'county_socioecon_2060.csv')
merged_df.to_csv(output_file, index=False, encoding='utf-8-sig')
# -----------------------------
# 2. 为每种 SSP 找最近点匹配
# -----------------------------
base_path = r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0902"
ssp_map = {
    'SSP1': '126',
    'SSP2': '245',
    'SSP5': '585'
}
final_result_list = []
for ssp in ['SSP1', 'SSP2', 'SSP5']:  # 或 ['SSP1'] 先测试
    ssp_code = ssp_map[ssp]  # 正确对应文件编号，如 '126'
    
    # 读取对应的 deltaP 文件
    file_path = os.path.join(base_path, f'SSP{ssp_code}_deltaP_with_days_allmodels.csv')
    df_raster = pd.read_csv(file_path)
    
    coords_raster = df_raster[['lon', 'lat']].values
    tree = cKDTree(coords_raster)
    
    df_sub = merged_df[merged_df['scenario'].str.upper() == ssp].copy()
    if df_sub.empty:
        print(f"⚠️ merged_df 中未找到 {ssp} 的数据，跳过")
        continue
    
    coords_query = df_sub[['Longitude', 'Latitude']].values
    distances, indices = tree.query(coords_query, k=5, distance_upper_bound=np.inf)
    
    matched_rows = []
    for i, idx_list in enumerate(indices):
        valid_idx = idx_list[np.isfinite(distances[i])]
        if len(valid_idx) == 0:
            matched_rows.append(pd.Series(dtype='object'))
        else:
            # 在 5 个点里找 value 最大的索引
            candidate_rows = df_raster.iloc[valid_idx]
            best_idx = candidate_rows['value'].idxmax()  
            matched_rows.append(df_raster.loc[best_idx])
    
    # 循环结束后再拼接
    matched_df = pd.DataFrame(matched_rows).reset_index(drop=True)
    df_sub = pd.concat([df_sub.reset_index(drop=True), matched_df], axis=1)
    
    final_result_list.append(df_sub)

# 拼接所有结果
final_df = pd.concat(final_result_list, ignore_index=True)

# 保存
output_file = os.path.join(
    r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0902",
    "county_socio_days.csv"
)
final_df.to_csv(output_file, index=False, encoding='utf-8-sig')


#%% 现在的value是只考虑气候变化下的结果。所以，匹配一下
import pandas as pd
import os

# 读入 df1
df1_path = r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0902\county_socio_days.csv"
df1 = pd.read_csv(df1_path, encoding="utf-8-sig")

# 读入 df2（从第3行开始）
df2_path = r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0902\社会经济发展驱动空调普及率的变化率.xlsx"
df2 = pd.read_excel(df2_path, header=2)  # 第3行是 header=2

df2['Prov'] = df2['Prov'].replace({'Inner Mongolia': 'InnerMongolia'})

# 检查省份是否完全匹配
prov1 = set(df1['province_en'].unique())
prov2 = set(df2['Prov'].unique())

missing_in_df2 = prov1 - prov2
missing_in_df1 = prov2 - prov1

if missing_in_df2:
    print("⚠️ 以下 df1 里的省份在 df2['Prov'] 中未找到：", missing_in_df2)
if missing_in_df1:
    print("⚠️ 以下 df2['Prov'] 里的省份在 df1['province_en'] 中未找到：", missing_in_df1)

if not missing_in_df2 and not missing_in_df1:
    print("✅ df1 和 df2 的省份完全匹配")

# 合并
#2014是2014年的平均每户空调的拥有量
df1 = df1.merge(
    df2[['Prov', 2014, 2060]],
    how="left",
    left_on="province_en",
    right_on="Prov"
)


# 删除多余的 Prov 列
df1 = df1.drop(columns=['Prov'])

# 计算新列
df1['AC_2060_adjusted'] = df1['value'] * df1[2060]

# 保存
output_file = os.path.join(
    r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0902",
    "county_socio_days_with_deltaP.csv"
)
df1.to_csv(output_file, index=False, encoding='utf-8-sig')

print("✅ 已完成合并并生成新列，输出文件：", output_file)

#%% Gini

import pandas as pd
import os

# step 1: 读取 df1
df1_file = r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0902\county_socio_days_with_deltaP.csv"
df1 = pd.read_csv(df1_file)

# step 2: 读取 df2
df2_file = r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0902\AC_distribution.xlsx"
df2 = pd.read_excel(df2_file, sheet_name="Sheet1")

# step 3: 保留需要的列
cols_needed = [
    'prov', 'gini_in_2014','gini_2060_ssp2','gini_2060_ssp1','gini_2060_ssp5',
    'hhs_2014','hhs_ssp1','hhs_ssp2','hhs_ssp5'
]
df2 = df2[cols_needed]

# step 4: 合并
df1 = df1.merge(df2, left_on="province_en", right_on="prov", how="left")

# step 5: 重命名列
df1 = df1.rename(columns={
    "2014": "AC_2014",
    "2060": "AC_2060"
})

# step 6: 检查未匹配省份
missing_in_df2 = set(df1["province_en"].unique()) - set(df2["prov"].unique())
if missing_in_df2:
    print("⚠️ 以下 df1['province_en'] 未能在 df2['prov'] 中找到：", missing_in_df2)
if not missing_in_df2 and not missing_in_df1:
    print("✅ df1 和 df2 的省份完全匹配")
    
# step 7: 保存
output_file = os.path.join(
    r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0902",
    "final_base_dataset.xlsx"
)
df1.to_excel(output_file, index=False, engine="openpyxl")

print("✅ 已完成 AC_distribution 合并与列重命名，输出文件：", output_file)
