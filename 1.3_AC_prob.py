# -*- coding: utf-8 -*-
"""
Created on Thu Sep  4 20:40:34 2025

@author: zhouz
"""
#let's calculate the probablity at least own ONE AC
#%%  dataloading
import pandas as pd
import numpy as np

# 1. 读取数据
df = pd.read_excel(r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0902\final_base_dataset.xlsx")

#%% final version, possion

def prob_at_least_one_ac_poisson(mean_ac):
    """
    假设家庭空调台数 ~ Poisson(mean_ac)，计算至少一台的概率。
    P(X≥1) = 1 - e^{-mean_ac}
    """
    if mean_ac <= 0:
        return 0.0
    return 1 - np.exp(-mean_ac)

# 计算2014年和2060年三情景
df["P_2014"] = df["AC_2014"].apply(prob_at_least_one_ac_poisson)
df["P_2060"] = df["AC_2060_adjusted"].apply(prob_at_least_one_ac_poisson)

# 保存结果
output_path = r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0902\AC_atleastone_poisson.csv"
df.to_csv(output_path, index=False,  encoding='utf-8-sig')
print(f"结果已保存到 {output_path}")

#%% possion fig
import numpy as np
import matplotlib.pyplot as plt

def prob_at_least_one_ac_poisson(mean_ac):
    """P(X≥1) = 1 - e^{-λ}"""
    return 1 - np.exp(-mean_ac)

# 生成 λ 值（从 0 到 3，步长 0.01）
lambda_values = np.linspace(0, 3, 301)
prob_values = prob_at_least_one_ac_poisson(lambda_values)

# 绘图
plt.figure(figsize=(6, 4), dpi=300)
plt.plot(lambda_values, prob_values, label=r'$P(X \geq 1) = 1 - e^{-\lambda}$', color="blue")

# 美化
plt.xlabel(r'Mean number of AC units $\lambda$', fontsize=12)
plt.ylabel(r'Probability of at least one unit $P(X \geq 1)$', fontsize=12)
plt.title(r'Relationship between $\lambda$ and $P(X \geq 1)$', fontsize=14)
plt.grid(alpha=0.3)
plt.ylim(0, 1.05)
plt.xlim(0, 3)
plt.legend()
plt.tight_layout()

# 保存图片
plt.savefig(rf"D:\Research\CITYU\paper\on progress\马腾-空调暴露\fig and maps\lambda_vs_prob.png", dpi=300)
plt.show()






#%% log normal
#但说实话这个有点子离谱，最好用另一个
#但说实话这个有点子离谱，最好用另一个
#但说实话这个有点子离谱，最好用另一个
#但说实话这个有点子离谱，最好用另一个
#但说实话这个有点子离谱，最好用另一个
#但说实话这个有点子离谱，最好用另一个
#为什么不用基尼系数修正：因为空调比起奢侈品更像是耐用品

import pandas as pd
import numpy as np
from scipy.stats import norm

# 1. 读取数据
df = pd.read_excel(r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0902\AC_distribution.xlsx")

# 2. 定义辅助函数
def gini_to_sigma(g):
    """
    根据给定的Gini系数g，推算对数正态分布的标准差sigma。
    公式来源：Lognormal分布的Gini系数与sigma的关系
        G = 2Φ(σ / √2) - 1
        → σ = √2 Φ⁻¹((G+1)/2)
    """
    return np.sqrt(2) * norm.ppf((g + 1) / 2)

def prob_at_least_one_ac(mean_ac, gini):
    """
    计算随机抽取一户家庭至少有一台空调的概率。
    假设家庭空调拥有量X ~ Lognormal(μ, σ²)，
    其中：
        E[X] = mean_ac
        σ = gini_to_sigma(gini)
        μ = ln(E[X]) - 0.5σ²
    P(X ≥ 1) = 1 - Φ((ln 1 - μ) / σ)
    """
    if mean_ac <= 0:
        return 0.0  # 没有空调
    sigma = gini_to_sigma(gini)
    mu = np.log(mean_ac) - 0.5 * sigma**2
    return 1 - norm.cdf((np.log(1) - mu) / sigma)

# 3. 计算2014年 P(≥1)
df["P_2014"] = df.apply(lambda row: prob_at_least_one_ac(row["AC_2014"],
                                                         row["gini_in_2014"]), axis=1)

# 4. 计算2060年三种情景下 P(≥1) 和变化量 ΔP
for scenario in ["ssp1", "ssp2", "ssp5"]:
    df[f"P_2060_{scenario}"] = df.apply(
        lambda row: prob_at_least_one_ac(row["ac_socio_2060"],
                                         row[f"gini_2060_{scenario}"]), axis=1
    )
    df[f"delta_P_{scenario}"] = df[f"P_2060_{scenario}"] - df["P_2014"]

# 5. 保存结果
output_path = r"D:\Research\CITYU\paper\on progress\马腾-空调暴露\data\update0902\AC_atleastone_lognormal.csv"
df.to_csv(output_path, index=False)
print(f"结果已保存到 {output_path}")




#%%

