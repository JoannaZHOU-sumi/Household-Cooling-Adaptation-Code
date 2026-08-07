# Summarize avoided-exposure-index variation across climate models.

suppressPackageStartupMessages({
  library(readr)
  library(dplyr)
  library(tidyr)
  library(stringr)
  library(ggplot2)
  library(RColorBrewer)
  library(purrr)
})

args <- commandArgs(trailingOnly = TRUE)
input_dir <- if (length(args) >= 1) args[[1]] else "outputs/data"
output_dir <- if (length(args) >= 2) args[[2]] else "outputs/figures"
dir.create(output_dir, recursive = TRUE, showWarnings = FALSE)

read_ssp <- function(code) {
  path <- file.path(
    input_dir,
    paste0("sub_df_", code, "_with_excess_deaths_and_days.csv")
  )
  if (!file.exists(path)) {
    stop("Required input is missing: ", path)
  }
  read_csv(path, show_col_types = FALSE) %>% mutate(SSP_code = code)
}

merged_df <- bind_rows(read_ssp("126"), read_ssp("245"), read_ssp("585"))

aei_cols <- merged_df %>%
  select(starts_with("Avoided_Exposure_Index_")) %>%
  colnames()

if (length(aei_cols) == 0) {
  stop("No Avoided_Exposure_Index_* columns were found in the input files.")
}

df_long <- merged_df %>%
  select(province_en, Longitude, Latitude, SSP_code, all_of(aei_cols)) %>%
  pivot_longer(
    cols = all_of(aei_cols),
    names_to = "model",
    values_to = "value"
  ) %>%
  mutate(model = str_remove(model, "^Avoided_Exposure_Index_")) %>%
  filter(!model %in% c("2065.csv", "multi-model-mean")) %>%
  drop_na()

df_mean_point <- df_long %>%
  group_by(SSP_code, province_en, Longitude, Latitude) %>%
  summarise(mean_aei = mean(value, na.rm = TRUE), .groups = "drop")

province_order <- merged_df %>%
  select(province_en, mcode_county) %>%
  filter(!is.na(mcode_county)) %>%
  group_by(province_en) %>%
  summarise(first_code = min(mcode_county), .groups = "drop") %>%
  mutate(prefix = as.numeric(str_sub(as.character(first_code), 1, 2))) %>%
  arrange(prefix) %>%
  pull(province_en)

province_colors <- colorRampPalette(brewer.pal(12, "Set3"))(
  length(province_order)
)
color_map <- setNames(province_colors, province_order)
df_mean_point$province_en <- factor(
  df_mean_point$province_en,
  levels = province_order
)

walk(unique(df_mean_point$SSP_code), function(ssp_code) {
  plot_data <- df_mean_point %>% filter(SSP_code == ssp_code)
  figure <- ggplot(plot_data, aes(x = province_en, y = mean_aei)) +
    geom_boxplot(
      aes(fill = province_en),
      outlier.shape = 16,
      outlier.size = 1.5,
      width = 0.6,
      alpha = 0.8,
      color = "black"
    ) +
    geom_hline(yintercept = 0, color = "black", linewidth = 0.5) +
    scale_fill_manual(values = color_map) +
    coord_cartesian(ylim = c(-5, 50)) +
    labs(
      x = "Province",
      y = "Avoided exposure index (household-days)",
      title = paste0("SSP", ssp_code)
    ) +
    theme_minimal(base_size = 14) +
    theme(
      axis.text.x = element_text(angle = 45, hjust = 1, size = 9),
      legend.position = "none",
      panel.grid.major.x = element_blank(),
      panel.grid.major.y = element_line(color = "grey80", linewidth = 0.3),
      panel.grid.minor.y = element_blank(),
      panel.border = element_rect(color = "black", fill = NA, linewidth = 0.8)
    )

  ggsave(
    file.path(output_dir, paste0("AEI_boxplot_SSP", ssp_code, ".pdf")),
    plot = figure,
    width = 12,
    height = 6
  )
  ggsave(
    file.path(output_dir, paste0("AEI_boxplot_SSP", ssp_code, ".png")),
    plot = figure,
    width = 12,
    height = 6,
    dpi = 300
  )
})
