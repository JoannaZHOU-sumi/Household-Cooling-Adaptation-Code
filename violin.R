# 加载必要的包
# 加载必要的包（都建议写出来）
library(readr)
library(dplyr)
library(tidyr)
library(stringr)
library(ggplot2)
library(RColorBrewer)
library(purrr)
library(patchwork)
# official final code


# 读取三个文件，添加SSP_code列（如果文件内已有此列，可以省略）
read_ssp <- function(code) {
  path <- paste0("D:/RESEARCH/PKU/PAPER/马腾-空调暴露/data/sub_df_", code, "_with_excess_deaths_and_days.csv")
  df <- read_csv(path)
  df$SSP_code <- code
  return(df)
}

# 合并所有情景
merged_df <- bind_rows(read_ssp("126"), read_ssp("245"), read_ssp("585"))

# 提取AEI列
aei_cols <- merged_df %>%
  select(starts_with("Avoided_Exposure_Index_")) %>%
  colnames()

# 保留省份、坐标、SSP和模型列
df_sub <- merged_df %>%
  select(province_en, Longitude, Latitude, SSP_code, all_of(aei_cols))

# 转为长格式
df_long <- df_sub %>%
  pivot_longer(
    cols = all_of(aei_cols),
    names_to = "model",
    values_to = "value"
  ) %>%
  mutate(
    model = str_replace(model, "Avoided_Exposure_Index_", "")
  ) %>%
  filter(!model %in% c("2065.csv", "multi-model-mean")) %>%
  drop_na()

# 计算每个点（省份+经纬度）所有模型的平均值
df_mean_point <- df_long %>%
  group_by(SSP_code, province_en, Longitude, Latitude) %>%
  summarise(mean_aei = mean(value, na.rm = TRUE), .groups = "drop")
# 标记海南 or 其他
df_mean_point <- df_mean_point %>%
  mutate(
    province_group = if_else(province_en == "Hainan", "Hainan", "Other"),
    province_group = factor(province_group, levels = c("Other", "Hainan"))  # 控制顺序：海南在右
  )

# 排序省份
province_order <- merged_df %>%
  #filter(province_en != "Hainan") %>%
  select(province_en, mcode_county) %>%
  filter(!is.na(mcode_county)) %>%
  group_by(province_en) %>%
  summarise(first_code = min(mcode_county), .groups = "drop") %>%
  mutate(prefix = as.numeric(str_sub(as.character(first_code), 1, 2))) %>%
  arrange(prefix) %>%
  pull(province_en)

# 添加海南
#province_order_full <- c(province_order, "Hainan")

# 颜色映射
province_colors <- colorRampPalette(brewer.pal(12, "Set3"))(length(province_order))
color_map <- data.frame(province_en = province_order, color = province_colors)
#color_map <- bind_rows(color_map, data.frame(province_en = "Hainan", color = "#66c2a5"))

# 合并颜色
df_mean_point <- df_mean_point %>%
  left_join(color_map, by = "province_en")

# 设置因子顺序
#df_mean_point$province_en <- factor(df_mean_point$province_en, levels = province_order_full)
df_mean_point$province_en <- factor(df_mean_point$province_en, levels = province_order)

# 获取 Y 轴范围
y_range_other <- df_mean_point %>%
  filter(province_en != "Hainan") %>%
  summarise(y_min = floor(min(mean_aei)), y_max = ceiling(max(mean_aei)))

y_range_hainan <- df_mean_point %>%
  filter(province_en == "Hainan") %>%
  summarise(y_min = floor(min(mean_aei)), y_max = ceiling(max(mean_aei)))

# 分别绘图
unique(df_mean_point$SSP_code) %>%
  walk(function(ssp_code) {
    plot_data <- df_mean_point %>% filter(SSP_code == ssp_code)
    
    # --------- 海南你不再特殊 boxplot -----------
    # 重新设置 province_en 为 factor，防止 X 轴顺序混乱,记得去前面把province_order中去掉海南的那个注释掉
    plot_data$province_en <- factor(plot_data$province_en, levels = province_order)
    
    # 使用箱型图替换小提琴图
    p_other <- ggplot(plot_data, aes(x = province_en, y = mean_aei)) +
      geom_boxplot(
        aes(fill = province_en),
        outlier.shape = 16,      # 显示离群点
        outlier.size = 1.5,      # 离群点大小
        width = 0.6,             # 箱体宽度
        alpha = 0.8,             # 填充透明度
        color = "black"          # 箱线边框颜色
      ) +
      scale_fill_manual(values = setNames(color_map$color, color_map$province_en)) +
      coord_cartesian(ylim = c(-5, 50)) +
      # 添加 Y=0 的参考线
      geom_hline(yintercept = 0, linetype = "solid", color = "black", size = 0.5) +
      theme_minimal(base_size = 14) +
      theme(
        axis.text.x = element_text(angle = 45, hjust = 1, size = 9),
        legend.position = "none",
        panel.grid.major.x = element_blank(),   # 移除垂直网格线
        panel.grid.major.y = element_line(color = "gray80", size = 0.3),   # 移除水平网格线
        panel.grid.minor.y = element_blank(),   # 移除细小水平线
        panel.border = element_rect(color = "black", fill = NA, size = 0.8),  # 添加黑色边框
        panel.background = element_blank()      # 背景透明（可选）
      ) +
      labs(
        x = "Province",
        y = "Avoided Exposure Index (Household-days)",
        title = paste("SSP", ssp_code)
      )
    
    # 保存图像
    ggsave(filename = paste0(save_dir, "/AEI_Boxplot_SSP", ssp_code, "_FULL_ORDER.pdf"),
           plot = p_other, width = 12, height = 6)
    ggsave(filename = paste0(save_dir, "/AEI_Boxplot_SSP", ssp_code, "_FULL_ORDER.png"),
           plot = p_other, width = 10, height = 6)
  })



#########-----------------------------all below are test, my tryings-------------------



# -------- 画其他省份+海南最后 --------
p_other <- ggplot(plot_data, aes(x = province_en, y = mean_aei)) +
  geom_violin(data = plot_data,
              aes(fill = province_en), alpha = 0.8, color = NA, scale = "width", trim = FALSE) +
  scale_fill_manual(values = setNames(color_map$color, color_map$province_en)) +
  coord_cartesian(ylim = c(-30, 80)) +
  theme_minimal(base_size = 14) +
  theme(
    axis.text.x = element_text(angle = 45, hjust = 1, size = 9),
    legend.position = "none",
    panel.grid.major.x = element_blank()
  ) +
  labs(
    x = "Province",
    y = "Mean Avoided Exposure Index",
    title = paste("SSP", ssp_code, "- Other Provinces")
  )

ggsave(filename = paste0(save_dir, "/ttAEI_Violin_SSP", ssp_code, "_FULL.pdf"),
       plot = p_other, width = 12, height = 6)

# -------- 画海南 --------
plot_data$province_en <- factor(plot_data$province_en, levels = province_order_full)

p_hainan <- ggplot(plot_data, aes(x = province_en, y = mean_aei)) +
  geom_violin(data = filter(plot_data, province_en != "Xinjiang"),
              aes(fill = province_en), alpha = 0.8, color = NA, scale = "width", trim = FALSE) +
  scale_fill_manual(values = c("Hainan" = "#66c2a5")) +
  coord_cartesian(ylim = c(-30, 80)) +
  theme_minimal(base_size = 14) +
  theme(
    axis.text.x = element_text(angle = 45, hjust = 1, size = 9),
    legend.position = "none",
    panel.grid.major.x = element_blank()
  ) +
  labs(
    x = "Province",
    y = "Mean Avoided Exposure Index",
    title = paste("SSP", ssp_code, "- Hainan")
  )


ggsave(filename = paste0(save_dir, "/ttAEI_Violin_SSP", ssp_code, "_hainan.pdf"),
       plot = p_hainan, width = 12, height = 6)













# 读取数据（调整为你的路径）
df <- read_csv("E:/马腾-空调暴露/data/sub_df_245_with_excess_deaths_and_days.csv")

# 过滤出我们需要的列：province_en 和 Avoided_Exposure_Index_{models}
aei_cols <- df %>%
  select(starts_with("Avoided_Exposure_Index_")) %>%
  colnames()

# 组合我们要的字段
df_sub <- df %>%
  select(province_en, all_of(aei_cols))

# 转为长格式（方便 ggplot 画图）
df_long <- df_sub %>%
  pivot_longer(
    cols = starts_with("Avoided_Exposure_Index_"),
    names_to = "model",
    values_to = "value"
  ) %>%
  mutate(
    model = str_replace(model, "Avoided_Exposure_Index_", "")
  ) %>%
  filter(!model %in% c("2065.csv", "multi-model-mean", "TaiESM1")) %>%
  drop_na()

#这个TaiESM1真该死啊

# 检查是否有缺失值，可以去掉 NA
df_long <- df_long %>% drop_na()

# 美观的颜色选择
library(RColorBrewer)
n_models <- length(unique(df_long$model))
model_colors <- colorRampPalette(brewer.pal(8, "Set2"))(n_models)

# 小提琴图（主图）
p <- ggplot(df_long, aes(x = model, y = value, fill = model)) +
  geom_violin(trim = FALSE, scale = "width", color = NA, alpha = 0.8) +
  stat_summary(fun = median, geom = "point", shape = 21, size = 2, color = "black", fill = "white") +
  facet_wrap(~province_en, scales = "free_y", ncol = 3) +
  scale_fill_manual(values = model_colors) +
  theme_minimal(base_size = 12) +
  theme(
    axis.text.x = element_text(angle = 45, hjust = 1, size = 7),
    legend.position = "none",
    strip.text = element_text(face = "bold", size = 10),
    panel.spacing = unit(1.2, "lines")
  ) +
  labs(
    x = "Model",
    y = "Avoided Exposure Index",
    title = "Distribution of Avoided Exposure Index across Models and Provinces"
  )

# 转为长格式，并去掉不要的模型
df_long <- df_sub %>%
  pivot_longer(
    cols = starts_with("Avoided_Exposure_Index_"),
    names_to = "model",
    values_to = "value"
  ) %>%
  mutate(
    model = str_replace(model, "Avoided_Exposure_Index_", "")
  ) %>%
  filter(!model %in% c("2065.csv", "multi-model-mean", "TaiESM1")) %>%
  drop_na()

# 纬度归一化或分箱（这里我们按原始纬度分10个bin）
df_long <- df_long %>%
  mutate(
    lat_bin = cut(lat, breaks = 10, labels = paste0("B", 1:10))
  )

# 设置颜色
n_bins <- length(unique(df_long$lat_bin))
lat_colors <- colorRampPalette(brewer.pal(9, "YlGnBu"))(n_bins)

# 绘图：以纬度为X轴，模型为分面
p <- ggplot(df_long, aes(x = lat_bin, y = value, fill = lat_bin)) +
  geom_violin(trim = FALSE, scale = "width", color = NA, alpha = 0.9) +
  stat_summary(fun = median, geom = "point", shape = 21, size = 2, color = "black", fill = "white") +
  facet_wrap(~model, scales = "free_y", ncol = 4) +
  scale_fill_manual(values = lat_colors) +
  theme_minimal(base_size = 12) +
  theme(
    axis.text.x = element_text(angle = 0, hjust = 0.5, size = 8),
    strip.text = element_text(face = "bold", size = 10),
    legend.position = "none",
    panel.spacing = unit(1.2, "lines")
  ) +
  labs(
    x = "Latitude Bins",
    y = "Avoided Exposure Index",
    title = "Distribution of AEI Across Latitude (North–South) by Model"
  )

# 显示图
print(p)

# 显示图
print(p)

# 可选：导出为PDF高分辨率
ggsave("E:/violin_plot_avoided_exposure_index.pdf", p, width = 12, height = 14, dpi = 300)


#---------- 纬度

# 读取数据
df <- read_csv("E:/马腾-空调暴露/data/sub_df_245_with_excess_deaths_and_days.csv")

# 选出 AEI 列
aei_cols <- df %>%
  select(starts_with("Avoided_Exposure_Index_")) %>%
  colnames()

# 保留省份、纬度和AEI
df_sub <- df %>%
  select(province_en, Longitude, all_of(aei_cols))

# 转为长格式
df_long <- df_sub %>%
  pivot_longer(
    cols = starts_with("Avoided_Exposure_Index_"),
    names_to = "model",
    values_to = "value"
  ) %>%
  mutate(
    model = str_replace(model, "Avoided_Exposure_Index_", "")
  ) %>%
  filter(!model %in% c("2065.csv", "multi-model-mean", "TaiESM1")) %>%
  drop_na()

# 对每个省进行纬度归一化
df_long <- df_long %>%
  group_by(province_en) %>%
  mutate(
    norm_lat = (Longitude - min(Longitude)) / (max(Longitude) - min(Longitude))
  ) %>%
  ungroup()

# 设置颜色（可选，用于分层）
n_models <- length(unique(df_long$model))
model_colors <- colorRampPalette(brewer.pal(8, "Set2"))(n_models)

# 绘图：每个省一个分面，X轴为归一化纬度
p <- ggplot(df_long, aes(x = norm_lat, y = value)) +
  geom_violin(aes(group = cut(norm_lat, breaks = 20)), 
              fill = "#66c2a5", color = NA, scale = "width", alpha = 0.8, trim = FALSE) +
  stat_summary(fun = median, geom = "point", shape = 21, size = 1.5, color = "black", fill = "white") +
  facet_wrap(~province_en, scales = "free_y", ncol = 3) +
  theme_minimal(base_size = 12) +
  theme(
    axis.text.x = element_text(angle = 0, size = 7),
    legend.position = "none",
    strip.text = element_text(face = "bold", size = 10),
    panel.spacing = unit(1.2, "lines")
  ) +
  labs(
    x = "Normalized Latitude (0–1 within each province)",
    y = "Avoided Exposure Index",
    title = "Distribution of AEI Along North–South Gradient (Normalized Latitude) per Province"
  )

# 显示图
print(p)


#中位/平均---------------------------------

# 读取数据
df <- read_csv("E:/马腾-空调暴露/data/sub_df_245_with_excess_deaths_and_days.csv")

# 选出模型列
aei_cols <- df %>%
  select(starts_with("Avoided_Exposure_Index_")) %>%
  colnames()

# 保留省份、坐标和模型列
df_sub <- df %>%
  select(province_en, Longitude, Latitude, all_of(aei_cols))

# 先转为长格式，方便计算每个坐标的模型中位数/平均数
df_long <- df_sub %>%
  pivot_longer(
    cols = all_of(aei_cols),
    names_to = "model",
    values_to = "value"
  ) %>%
  mutate(
    model = str_replace(model, "Avoided_Exposure_Index_", "")
  ) %>%
  filter(!model %in% c("2065.csv", "multi-model-mean")) %>%
  drop_na()

# 计算每个坐标（省+经纬度）所有模型的中位数
df_median_point <- df_long %>%
  group_by(province_en, Longitude, Latitude) %>%
  summarise(
    median_aei = median(value, na.rm = TRUE),
    .groups = "drop"
  )

# 计算每个坐标（省+经纬度）所有模型的平均值
df_mean_point <- df_long %>%
  group_by(province_en, Longitude, Latitude) %>%
  summarise(
    mean_aei = mean(value, na.rm = TRUE),
    .groups = "drop"
  )


# 取出海南数据
df_median_hainan <- df_median_point %>% filter(province_en == "Hainan")
df_mean_hainan <- df_mean_point %>% filter(province_en == "Hainan")


# 从中位数数据中去掉海南
df_median_point <- df_median_point %>%
  filter(province_en != "Hainan")

# 从平均值数据中去掉海南
df_mean_point <- df_mean_point %>%
  filter(province_en != "Hainan")

# 给省份生成颜色（比如用 Set3 调色板）
provinces <- unique(df_median_point$province_en)
n_provinces <- length(provinces)
province_colors <- colorRampPalette(brewer.pal(12, "Set3"))(n_provinces)

# 把颜色和省份对应
color_map <- data.frame(province_en = provinces, color = province_colors)

# 合并颜色
df_median_point <- df_median_point %>%
  left_join(color_map, by = "province_en")


df_mean_point <- df_mean_point %>%
  left_join(color_map, by = "province_en")


# 取每个省对应的最小（或第一个）mcode_county，提取前两位作为排序依据
province_order <- df %>%
  select(province_en, mcode_county) %>%
  filter(!is.na(mcode_county)) %>%
  group_by(province_en) %>%
  summarise(
    first_code = min(mcode_county),   # 或者 max，或其他规则
    .groups = "drop"
  ) %>%
  mutate(
    prefix = as.numeric(str_sub(as.character(first_code), 1, 2))
  ) %>%
  arrange(prefix) %>%
  pull(province_en)

# 把province_en设置成因子，按排序顺序
df_median_point$province_en <- factor(df_median_point$province_en, levels = province_order)
df_mean_point$province_en <- factor(df_mean_point$province_en, levels = province_order)


# 画小提琴图：X轴为省，Y轴为每个点的中位AEI，颜色区分省份
p_median <- ggplot(df_median_point, aes(x = province_en, y = median_aei, fill = province_en)) +
  geom_violin(alpha = 0.8, color = NA, scale = "width", trim = FALSE) +
  scale_fill_manual(values = province_colors) +
  theme_minimal(base_size = 14) +
  theme(
    axis.text.x = element_text(angle = 45, hjust = 1, size = 9),
    legend.position = "none",
    panel.grid.major.x = element_blank()
  ) +
  labs(
    x = "Province",
    y = "Median Avoided Exposure Index (per coordinate across models)",
    title = "Distribution of Median AEI Across Coordinates within Provinces"
  )

print(p_median)

#平均值：
p_mean <- ggplot(df_mean_point, aes(x = province_en, y = mean_aei, fill = province_en)) +
  geom_violin(alpha = 0.8, color = NA, scale = "width", trim = FALSE) +
  scale_fill_manual(values = province_colors) +
  theme_minimal(base_size = 14) +
  theme(
    axis.text.x = element_text(angle = 45, hjust = 1, size = 9),
    legend.position = "none",
    panel.grid.major.x = element_blank()
  ) +
  labs(
    x = "Province",
    y = "Mean Avoided Exposure Index (per coordinate across models)",
    title = "Distribution of Mean AEI Across Coordinates within Provinces"
  )

print(p_mean)



# 画海南中位数图（因为只有一个省份，X轴只有“Hainan”）
p_hainan_median <- ggplot(df_median_hainan, aes(x = province_en, y = median_aei, fill = province_en)) +
  geom_violin(alpha = 0.8, color = NA, scale = "width", trim = FALSE) +
  scale_fill_manual(values = c("Hainan" = "#66c2a5")) + # 这里给海南自定义一个颜色，或者用color_map
  theme_minimal(base_size = 14) +
  theme(
    axis.text.x = element_text(angle = 0, hjust = 0.5, size = 12),
    legend.position = "none",
    panel.grid.major.x = element_blank()
  ) +
  labs(
    x = NULL,
    y = "Median Avoided Exposure Index",
    title = "Hainan Province"
  )
print(p_hainan_median)

# 画海南平均值图
p_hainan_mean <- ggplot(df_mean_hainan, aes(x = province_en, y = mean_aei, fill = province_en)) +
  geom_violin(alpha = 0.8, color = NA, scale = "width", trim = FALSE) +
  scale_fill_manual(values = c("Hainan" = "#66c2a5")) +
  theme_minimal(base_size = 14) +
  theme(
    axis.text.x = element_text(angle = 0, hjust = 0.5, size = 12),
    legend.position = "none",
    panel.grid.major.x = element_blank()
  ) +
  labs(
    x = NULL,
    y = "Mean Avoided Exposure Index",
    title = "Hainan Province"
  )
print(p_hainan_mean)


# 保存PDF，注意宽高统一，方便拼图
ggsave("E:/plot_median_others_245.pdf", p_median, width = 12, height = 8, dpi = 300)
ggsave("E:/plot_mean_others_245.pdf", p_mean, width = 12, height = 8, dpi = 300)
ggsave("E:/plot_median_hainan_245.pdf", p_hainan_median, width = 4, height = 8, dpi = 300)
ggsave("E:/plot_mean_hainan_245.pdf", p_hainan_mean, width = 4, height = 8, dpi = 300)
