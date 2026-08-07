# Calculate and plot mortality inequality with and without AC adaptation.

suppressPackageStartupMessages({
  library(readxl)
  library(dplyr)
  library(ggplot2)
  library(tidyr)
  library(RColorBrewer)
  library(scales)
  library(patchwork)
  library(grid)
})

args <- commandArgs(trailingOnly = TRUE)
input_file <- if (length(args) >= 1) {
  args[[1]]
} else {
  "outputs/data/lives_saved_per100k.xlsx"
}
output_file <- if (length(args) >= 2) {
  args[[2]]
} else {
  "outputs/figures/lorenz_all_ssp_without_yunnan.png"
}
dir.create(dirname(output_file), recursive = TRUE, showWarnings = FALSE)

calculate_gini <- function(cumulative_population, cumulative_outcome) {
  x <- c(0, cumulative_population)
  y <- c(0, cumulative_outcome)
  abs(1 - sum(diff(x) * (head(y, -1) + tail(y, -1))))
}

make_polygon_data <- function(data) {
  n <- nrow(data)
  data %>%
    mutate(
      x_1 = c(0, cumulative_x)[seq_len(n)], y_1 = 0,
      x_2 = cumulative_x, y_2 = 0,
      x_3 = cumulative_x, y_3 = cumulative_y,
      x_4 = c(0, cumulative_x)[seq_len(n)],
      y_4 = c(0, cumulative_y)[seq_len(n)]
    ) %>%
    pivot_longer(x_1:y_4, names_to = c(".value", "id"), names_sep = "_") %>%
    arrange(province_en, id) %>%
    group_by(province_en) %>%
    slice_head(n = 4) %>%
    ungroup()
}

build_panel <- function(data, color_map, title, line_color, gini, show_legend) {
  ggplot() +
    geom_polygon(
      data = make_polygon_data(data),
      aes(x = x, y = y, group = province_en, fill = color_group),
      alpha = 0.7,
      show.legend = show_legend
    ) +
    geom_line(
      data = data,
      aes(x = cumulative_x, y = cumulative_y),
      linewidth = 1.2,
      color = line_color
    ) +
    geom_abline(
      intercept = 0,
      slope = 1,
      linetype = "dashed",
      color = "black",
      linewidth = 0.8
    ) +
    scale_x_continuous(labels = percent_format(), expand = c(0, 0)) +
    scale_y_continuous(labels = percent_format(), expand = c(0, 0)) +
    scale_fill_manual(
      name = "2014 AC penetration group",
      values = color_map
    ) +
    annotate(
      "label",
      x = 0.05,
      y = 0.94,
      label = paste("Gini =", round(gini, 3)),
      hjust = 0,
      vjust = 1,
      fontface = "bold"
    ) +
    labs(
      title = title,
      x = "Cumulative population, ranked by 2014 AC penetration rate",
      y = "Cumulative excess deaths"
    ) +
    coord_fixed(ratio = 1, xlim = c(0, 1), ylim = c(0, 1)) +
    theme_minimal(base_size = 12) +
    theme(
      plot.title = element_text(face = "bold", hjust = 0.5),
      panel.grid = element_blank(),
      panel.border = element_rect(color = "black", fill = NA, linewidth = 1),
      legend.position = if (show_legend) "right" else "none",
      legend.key.height = unit(0.8, "cm")
    )
}

required_columns <- c(
  "province_en", "Scenario", "lives_saved", "total_deaths", "pop", "P_2014"
)
data <- read_excel(input_file)
missing_columns <- setdiff(required_columns, names(data))
if (length(missing_columns) > 0) {
  stop("Input is missing columns: ", paste(missing_columns, collapse = ", "))
}

excluded_provinces <- c("Qinghai", "Tibet", "Hainan", "Yunnan")
scenarios <- c("SSP126", "SSP245", "SSP585")
data <- data %>%
  mutate(
    lives_saved = as.numeric(lives_saved),
    total_deaths = as.numeric(total_deaths),
    pop = as.numeric(pop)
  ) %>%
  distinct(province_en, Scenario, .keep_all = TRUE) %>%
  filter(Scenario %in% scenarios, !province_en %in% excluded_provinces)

plot_list <- list()
panel_labels <- letters[1:6]
panel_index <- 1

for (scenario in scenarios) {
  scenario_data <- data %>%
    filter(Scenario == scenario) %>%
    arrange(P_2014) %>%
    mutate(
      color_group = factor(ntile(P_2014, 11)),
      cumulative_population = cumsum(pop) / sum(pop)
    )
  if (nrow(scenario_data) == 0) next

  deaths_without <- scenario_data$total_deaths
  deaths_with <- pmax(deaths_without - scenario_data$lives_saved, 0)
  if (sum(deaths_without) <= 0 || sum(deaths_with) <= 0) {
    stop("Mortality totals must be positive for ", scenario)
  }

  cumulative_without <- cumsum(deaths_without) / sum(deaths_without)
  cumulative_with <- cumsum(deaths_with) / sum(deaths_with)
  gini_without <- calculate_gini(
    scenario_data$cumulative_population, cumulative_without
  )
  gini_with <- calculate_gini(
    scenario_data$cumulative_population, cumulative_with
  )

  colors <- colorRampPalette(brewer.pal(11, "RdYlBu"))(11)
  color_map <- setNames(colors, levels(scenario_data$color_group))
  without_data <- scenario_data %>%
    mutate(
      cumulative_x = cumulative_population,
      cumulative_y = cumulative_without
    )
  with_data <- scenario_data %>%
    mutate(
      cumulative_x = cumulative_population,
      cumulative_y = cumulative_with
    )

  plot_list[[length(plot_list) + 1]] <- build_panel(
    without_data,
    color_map,
    paste0("(", panel_labels[[panel_index]], ") ", scenario, " (without adaptation)"),
    "red3",
    gini_without,
    FALSE
  )
  panel_index <- panel_index + 1
  show_legend <- panel_labels[[panel_index]] == "d"
  plot_list[[length(plot_list) + 1]] <- build_panel(
    with_data,
    color_map,
    paste0("(", panel_labels[[panel_index]], ") ", scenario, " (with AC adoption)"),
    "green4",
    gini_with,
    show_legend
  )
  panel_index <- panel_index + 1
}

final_figure <- wrap_plots(plot_list, ncol = 2, byrow = TRUE)
ggsave(output_file, final_figure, width = 16, height = 18, dpi = 600, bg = "white")
