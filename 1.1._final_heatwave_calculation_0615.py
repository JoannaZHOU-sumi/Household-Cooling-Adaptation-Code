# -*- coding: utf-8 -*-
"""
Created on Wed Sep 11 11:44:05 2024

@author: zhouz
"""


#%% 高温热浪统计（按 model 遍历文件）for Martin's paper 0515(future)
#%% 高温热浪统计（按 model 遍历文件，使用阈值表格）
import os
import pandas as pd
import numpy as np
import xarray as xr
import logging
import gc

# -------------------------
# 配置参数
# -------------------------
SSP = '126'
start_year = 2060
end_year = 2066
consecutive_days = 2
percentile = 0.99  # 用于阈值表命名

lon_min, lon_max = 73.5, 135.0
lat_min, lat_max = 18.0, 53.5

base_path = fr'F:\Future_Tmax_afterbias_from_HAO\Future_SSP{SSP}_afterbias\Future_SSP{SSP}_afterbias'
output_dir = r'D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0902\model_results'
os.makedirs(output_dir, exist_ok=True)

logging.basicConfig(filename='processing.log', level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# -------------------------
# 读取阈值表格
# -------------------------
thresholds_file = fr'D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\threshold_SSPhist_2000_2014_{percentile:.2f}.xlsx'
thresholds = pd.read_excel(thresholds_file)

# 建立一个快速索引（四舍五入到1位小数，保证和nc文件坐标匹配）
thresholds['Latitude'] = thresholds['Latitude'].round(1)
thresholds['Longitude'] = thresholds['Longitude'].round(1)
threshold_dict = {(row['Latitude'], row['Longitude']): row['Percentile Temperature'] 
                  for _, row in thresholds.iterrows()}

# -------------------------
# 定义函数
# -------------------------
def filter_by_lat_lon(ds, lat_min, lat_max, lon_min, lon_max):
    return ds.sel(lat=slice(lat_min, lat_max), lon=slice(lon_min, lon_max))

def read_nc_file(file_path):
    try:
        return xr.open_dataset(file_path, engine='netcdf4')
    except Exception as e:
        logging.error(f"读取文件 {file_path} 时出错: {e}")
        return None

def count_consecutive_days_events(temperature, threshold, min_days=2):
    """返回连续高温天数总和 + 事件次数"""
    exceed = temperature >= threshold
    total_days = 0
    event_count = 0
    i = 0
    while i < len(exceed):
        if exceed[i]:
            streak_len = 1
            while i + streak_len < len(exceed) and exceed[i + streak_len]:
                streak_len += 1
            if streak_len >= min_days:
                total_days += streak_len
                event_count += 1
            i += streak_len
        else:
            i += 1
    return total_days, event_count

# -------------------------
# 遍历文件并计算
# -------------------------
for year_target in range(start_year, end_year + 1):
    print(f"Processing year: {year_target}")
    
    for filename in os.listdir(base_path):
        if filename.endswith(f'_2055_{year_target}mean.nc') and f'ssp{SSP}' in filename:
            model_name = filename.split('_')[5]  # 从文件名提取 model
            file_path = os.path.join(base_path, filename)
            
            print(f"  Processing model: {model_name}")
            ds = read_nc_file(file_path)
            if ds is None:
                continue
            ds.load()
            ds_filtered = filter_by_lat_lon(ds, lat_min, lat_max, lon_min, lon_max)
            
            results = []
            for lat in ds_filtered.lat.values:
                for lon in ds_filtered.lon.values:
                    lat_r = round(float(lat), 1)
                    lon_r = round(float(lon), 1)
                    
                    threshold = threshold_dict.get((lat_r, lon_r), np.nan)
                    if np.isnan(threshold):
                        continue  # 没有阈值，跳过
                    
                    temp_data = ds_filtered['Tmax_daily'].sel(lat=lat, lon=lon).values
                    days, events = count_consecutive_days_events(temp_data, threshold, consecutive_days)
                    
                    results.append({
                        'Longitude': lon_r,
                        'Latitude': lat_r,
                        'Year': year_target,
                        'Model': model_name,
                        'Threshold': threshold,
                        'HighTempDays': days,
                        'HeatwaveEvents': events
                    })
            
            output_file = os.path.join(output_dir, f'heatwave_{model_name}_ssp{SSP}_{year_target}.csv')
            pd.DataFrame(results).to_csv(output_file, index=False)
            logging.info(f"Saved results for {model_name}, year {year_target}")
            
            del ds, ds_filtered, results
            gc.collect()


#%% 计算百分比阈值，需要有threshold文件
#this is for my phd thesis
import time
import os
import logging
import pandas as pd
import numpy as np
import xarray as xr
import gc
import dask.dataframe as dd

# 设置基础路径、年份范围、SSP、percentile、连续几天
SSP = '126'  # SSP情景
years_percentile = range(2015, 2021)  # 百分位数年份范围
percentile = 0.99  # 百分位数
consecutive_days = 2  # 连续天数

start_year = 2060
end_year = 2060

# 定义经纬度范围
lon_min, lon_max = 73.5, 135.0
lat_min, lat_max = 18.0, 53.5

#base_path = fr'F:\Changjiang Climate Data\climate data\BCC_SSP{SSP}'
base_path = fr'C:\Users\zhouz\Desktop'

# 配置日志记录
logging.basicConfig(filename='processing.log', level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# 定义函数
def filter_by_lat_lon(ds, lat_min, lat_max, lon_min, lon_max):
    return ds.sel(lat=slice(lat_min, lat_max), lon=slice(lon_min, lon_max))

def read_nc_file(file_path):
    try:
        return xr.open_dataset(file_path, engine='netcdf4')
    except Exception as e:
        print(f"读取文件 {file_path} 时出错: {e}")
        return None

def count_consecutive_days(temperature, threshold, n=2):
    exceedance = temperature >= threshold
    streaks = np.convolve(exceedance.astype(int), np.ones(n, dtype=int), mode='valid')
    periods = np.sum(streaks >= n)
    days = np.sum(streaks[streaks >= n])
    return periods, days

def load_thresholds():
    thresholds_file = fr'D:\Research\LEEEP\PKU\Doctoral Research\Final Thesis\data\heatwave_days_threshold\threshold_SSP{SSP}_{years_percentile.start}_{years_percentile.stop - 1}_{percentile:.2f}.xlsx'
    return pd.read_excel(thresholds_file)

def save_results_to_csv(results, file_path):
    df = pd.DataFrame(results)
    df.to_csv(file_path, index=False)

# 读取阈值
thresholds = load_thresholds()
print(thresholds)

def process_coordinate(row, ds_time_filtered):
    lat_value = row['Latitude']
    lon_value = row['Longitude']
    threshold = row['Percentile Temperature']
    if not np.isnan(threshold):
        try:
            temp_data = ds_time_filtered['tasmax'].sel(lat=lat_value, lon=lon_value)
            temp_data_np = temp_data.values
            # 处理数据
            periods, days = count_consecutive_days(temp_data_np, threshold, consecutive_days)
            return {
                'Longitude': lon_value,
                'Latitude': lat_value,
                'Year': year_target,
                'Periods Exceeding Threshold': periods,
                'Days Exceeding Threshold': days
            }
        except Exception as e:
            logging.error(f"处理经纬度 ({lat_value}, {lon_value}) 时出错: {e}")
            return None
    return None

for year_target in range(start_year, end_year + 1):
    print(f"Processing year: {year_target}")

    # 读取target year年的数据
    file_path = os.path.join(base_path, f'tasmax_day_BCC-CSM2-MR_ssp{SSP}_r1i1p1f1_gn_{year_target}.nc')
    ds = read_nc_file(file_path)
    
    if ds is not None:
        ds.load()
        # Step 1: 筛选指定经纬度范围的数据
        start_time = time.time()
        filtered_ds = filter_by_lat_lon(ds, lat_min, lat_max, lon_min, lon_max)
        print(f"{year_target} - step 1 took", time.time() - start_time, "to run")

        # Step 2: 选择目标年份的7月到11月的数据
        start_time = time.time()
        ds_time_filtered = filtered_ds.sel(time=slice(f'{year_target}-07-01', f'{year_target}-11-01'))
        print(f"{year_target} - step 2 took", time.time() - start_time, "to run")

        # Step 3: 处理经纬度坐标
        thresholds_dd = dd.from_pandas(thresholds, npartitions=10)  # 将 thresholds 转换为 Dask DataFrame

        # Define meta DataFrame to guide Dask
        meta = pd.DataFrame(columns=['Longitude', 'Latitude', 'Year', 'Days Exceeding Threshold'])
        
        def dask_process_coordinate(df):
            results = []
            for _, row in df.iterrows():
                result = process_coordinate(row, ds_time_filtered)
                if result:
                    results.append(result)
            return results
        
        start_time = time.time()
        print(f"{year_target} - step 3.1 took", time.time() - start_time, "to run")
        start_time = time.time()

        # Use map_partitions with meta to provide output structure
        results = thresholds_dd.map_partitions(dask_process_coordinate, meta=meta).compute()
        
        # 展平结果列表
        results = [res for sublist in results for res in sublist if res is not None]
        
        print(f"{year_target} - step 3.2 took", time.time() - start_time, "to run")
        
        # Step 4: 保存结果
        results_output_file = fr'D:\Research\LEEEP\PKU\Doctoral Research\Final Thesis\draft box\heatwave_SSP{SSP}_{percentile:.2f}_c{consecutive_days}_{year_target}.csv'
        save_results_to_csv(results, results_output_file)
        logging.info(f"{year_target}年数据高温热浪统计完成。结果已保存。")

        # 清理内存
        gc.collect()
    else:
        logging.error(f"跳过文件: {file_path}")

#%% 只计算高于某个固定温度值比如35度 32度
import time
import os
import logging
import pandas as pd
import numpy as np
import xarray as xr
import gc

# 设置基础路径、年份范围、SSP、连续几天
SSP = '126'
consecutive_days = 3  # 连续天数阈值
start_year = 2021
end_year = 2061

# 经纬度范围
lon_min, lon_max = 73.5, 135.0
lat_min, lat_max = 18.0, 53.5

base_path = fr'F:'
logging.basicConfig(filename='processing.log', level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

def filter_by_lat_lon(ds, lat_min, lat_max, lon_min, lon_max):
    return ds.sel(lat=slice(lat_min, lat_max), lon=slice(lon_min, lon_max))

def read_nc_file(file_path):
    try:
        return xr.open_dataset(file_path, engine='netcdf4')
    except Exception as e:
        print(f"读取文件 {file_path} 时出错: {e}")
        return None

def count_consecutive_days(temperature, threshold=35, n=2):
    exceedance = temperature >= threshold
    streak = 0
    periods = 0
    total_days = 0
    for flag in exceedance:
        if flag:
            streak += 1
            if streak == n:
                periods += 1
                total_days += n
            elif streak > n:
                total_days += 1
        else:
            streak = 0
    return periods, total_days

def process_grid_point(lat_value, lon_value, ds_time_filtered):
    try:
        temp_data = ds_time_filtered['tasmax'].sel(lat=lat_value, lon=lon_value).values - 273.15  # 转为摄氏度
        periods, days = count_consecutive_days(temp_data, threshold=35, n=consecutive_days)
        return {
            'Longitude': lon_value,
            'Latitude': lat_value,
            'Year': year_target,
            'Periods >35C': periods,
            'Days >35C': days
        }
    except Exception as e:
        logging.error(f"处理经纬度 ({lat_value}, {lon_value}) 时出错: {e}")
        return None

for year_target in range(start_year, end_year + 1):
    print(f"Processing year: {year_target}")
    file_path = os.path.join(base_path, f'tasmax_day_BCC-CSM2-MR_ssp{SSP}_r1i1p1f1_gn_{year_target}.nc')
    ds = read_nc_file(file_path)

    if ds is not None:
        ds.load()
        filtered_ds = filter_by_lat_lon(ds, lat_min, lat_max, lon_min, lon_max)
        ds_time_filtered = filtered_ds.sel(time=slice(f'{year_target}-07-01', f'{year_target}-11-01'))

        results = []
        for lat in ds_time_filtered.lat.values:
            for lon in ds_time_filtered.lon.values:
                result = process_grid_point(lat, lon, ds_time_filtered)
                if result:
                    results.append(result)

        results_output_file = fr'D:\Research\LEEEP\PKU\Doctoral Research\Final Thesis\draft box\heatwave_SSP{SSP}_gt35C_c{consecutive_days}_{year_target}.csv'
        pd.DataFrame(results).to_csv(results_output_file, index=False)
        logging.info(f"{year_target}年高温热浪统计完成，结果已保存。")
        gc.collect()
    else:
        logging.error(f"跳过文件: {file_path}")
