# -------------------------------------------------
# Load required packages
# -------------------------------------------------
library(readxl)
library(dplyr)
library(ggplot2)
library(tidyr)
library(RColorBrewer)
library(scales)
library(patchwork)

# -------------------------------------------------
# Gini coefficient calculation function
# -------------------------------------------------
calculate_gini <- function(cum_H, cum_I) {
  cum_H <- c(0, cum_H)
  cum_I <- c(0, cum_I)
  gini <- 1 - sum((cum_H[2:length(cum_H)] - cum_H[1:(length(cum_H)-1)]) *
                    (cum_I[1:(length(cum_I)-1)] + cum_I[2:length(cum_I)]))
  return(gini)
}

# -------------------------------------------------
# Read and clean data
# -------------------------------------------------
file_path <- "D:/Research/CITYU/paper/on progress/马腾-空调暴露/data/update0902/lives_saved_per100k.xlsx"
df <- read_excel(file_path)

colnames(df) <- trimws(colnames(df))
df <- df %>%
  mutate(lives_saved = as.numeric(lives_saved),
         total_deaths = as.numeric(total_deaths),
         pop = as.numeric(pop)) %>%
  distinct(province_en, Scenario, .keep_all = TRUE)

scenarios <- c("SSP126", "SSP245", "SSP585")
df_filtered <- df %>% filter(Scenario %in% scenarios)

# -------------------------------------------------
# Storage for plots and panel labels
# -------------------------------------------------
plot_list <- list()
panel_label <- c("a", "b", "c", "d", "e", "f")
label_idx <- 1

# -------------------------------------------------
# Main loop over scenarios
# -------------------------------------------------
for (scenario in scenarios) {
  df_sc <- df_filtered %>% filter(Scenario == scenario)
  if (nrow(df_sc) == 0) next
  
  df_sc <- df_sc %>% 
    filter(!province_en %in% c("Qinghai", "Tibet", "Hainan")) %>%
    arrange(P_2014)
  
  total_pop <- sum(df_sc$pop)
  cum_H <- cumsum(df_sc$pop) / total_pop
  
  # Without AC
  deaths_without <- df_sc$total_deaths
  total_deaths_without <- sum(deaths_without)
  cum_I_without <- cumsum(deaths_without) / total_deaths_without
  if (total_deaths_without == 0) cum_I_without <- rep(0, length(cum_H))

  if (scenario == "SSP245") {
    lorenz_df <- data.frame(
      cum_pop   = cum_H,
      cum_death = cum_I_without
    )

    target_p <- c(0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9)
    
    for (p in target_p) {
      idx <- which.min(abs(lorenz_df$cum_pop - p))
      cat(
        "SSP585: cum_pop ≈", round(lorenz_df$cum_pop[idx] * 100, 1), "% ->",
        "cum_death ≈", round(lorenz_df$cum_death[idx] * 100, 1), "%\n"
      )
    }
  }
  

  # With AC
  deaths_with <- pmax(deaths_without - df_sc$lives_saved, 0)
  total_deaths_with <- sum(deaths_with)
  cum_I_with <- cumsum(deaths_with) / total_deaths_with
  if (total_deaths_with == 0) cum_I_with <- rep(0, length(cum_H))
  
  gini_without <- calculate_gini(cum_H, cum_I_without)
  gini_with    <- calculate_gini(cum_H, cum_I_with)
  
  # Color groups (11 quantiles)
  n_colors <- 11
  colors <- brewer.pal(n = n_colors, "RdYlBu")
  breaks <- quantile(df_sc$P_2014, probs = seq(0, 1, length.out = n_colors + 1))
  df_sc <- df_sc %>%
    mutate(color_group = cut(P_2014, breaks = breaks, labels = 1:n_colors, include.lowest = TRUE))
  
  df_without <- df_sc %>% mutate(cumulative_x = cum_H, cumulative_y = cum_I_without)
  df_with    <- df_sc %>% mutate(cumulative_x = cum_H, cumulative_y = cum_I_with)
  
  # Function to build polygon data
  make_poly <- function(df_cum) {
    n <- nrow(df_cum)
    df_cum %>%
      mutate(
        x_1 = c(0, cumulative_x)[1:n], y_1 = 0,
        x_2 = cumulative_x,           y_2 = 0,
        x_3 = cumulative_x,           y_3 = cumulative_y,
        x_4 = c(0, cumulative_x)[1:n], y_4 = c(0, cumulative_y)[1:n]
      ) %>%
      pivot_longer(x_1:y_4, names_to = c('.value', 'id'), names_sep="_") %>%
      arrange(province_en, id) %>%
      group_by(province_en) %>%
      slice(1, 2, 3, 4) %>% ungroup()
  }
  
  temp_without <- make_poly(df_without)
  temp_with    <- make_poly(df_with)
  
  p_labels <- sapply(1:n_colors, function(i) {
    sprintf("%.1f%% – %.1f%%", breaks[i]*100, breaks[i+1]*100)
  })
  
  # ------------------- Without adaptation (no legend) -------------------
  p_without <- ggplot() +
    geom_polygon(data = temp_without,
                 aes(x = x, y = y, group = province_en, fill = color_group),
                 alpha = 0.7, show.legend = FALSE) +
    geom_line(data = df_without, aes(x = cumulative_x, y = cumulative_y),
              size = 1.2, color = "red") +
    geom_abline(intercept = 0, slope = 1, linetype = "dashed", color = "black", size = 0.8) +
    scale_x_continuous(breaks = seq(0, 1, 0.2), labels = percent_format(), expand = c(0, 0)) +
    scale_y_continuous(labels = percent_format(), expand = c(0, 0)) +
    scale_fill_manual(values = setNames(colors, levels(df_sc$color_group))) +
    labs(title = paste0("(", panel_label[label_idx], ") ", scenario, " (Without adaptation)"),
         x = "Cumulative population (%), ranked by 2014 AC penetration rate",
         y = "Cumulative excess deaths (%)") +
    annotate("rect", xmin = 0.03, xmax = 0.43, ymin = 0.75, ymax = 0.97,
             color = "black", fill = "white", size = 0.6) +
    annotate("text", x = 0.05, y = 0.94,
             label = paste("Gini =", round(gini_without, 3)),
             hjust = 0, vjust = 1, size = 4, fontface = "bold") +
    annotate("segment", x = 0.05, xend = 0.18, y = 0.86, yend = 0.86, color = "red", size = 1.2) +
    annotate("text", x = 0.20, y = 0.86, label = "Lorenz curve", hjust = 0, size = 3.5) +
    annotate("segment", x = 0.05, xend = 0.18, y = 0.81, yend = 0.81,
             color = "black", linetype = "dashed", size = 0.8) +
    annotate("text", x = 0.20, y = 0.81, label = "Perfect equality", hjust = 0, size = 3.5) +
    theme_minimal(base_size = 12) +
    coord_fixed(ratio = 1, xlim = c(0,1), ylim = c(0,1)) +
    theme(
      plot.title = element_text(face = "bold", hjust = 0.5, margin = margin(b = 4)),
      panel.grid = element_blank(),
      panel.border = element_rect(color = "black", fill = NA, size = 1),
      axis.line = element_blank(),
      plot.margin = margin(10, 10, 5, 5)
    )
  
  label_idx <- label_idx + 1
  
  # ------------------- With AC adoption -------------------
  # Only panel (d) = SSP245 With AC shows the legend, others hide it
  show_legend <- (panel_label[label_idx] == "d")
  
  p_with <- ggplot() +
    geom_polygon(data = temp_with,
                 aes(x = x, y = y, group = province_en, fill = color_group),
                 alpha = 0.7) +
    geom_line(data = df_with, aes(x = cumulative_x, y = cumulative_y),
              size = 1.2, color = "green4") +
    geom_abline(intercept = 0, slope = 1, linetype = "dashed", color = "black", size = 0.8) +
    scale_x_continuous(breaks = seq(0, 1, 0.2), labels = percent_format(), expand = c(0, 0)) +
    scale_y_continuous(labels = percent_format(), expand = c(0, 0)) +
    scale_fill_manual(
      name = "AC penetration rate\n(2014, %)",
      values = setNames(colors, levels(df_sc$color_group)),
      labels = p_labels,
      guide = guide_legend(override.aes = list(alpha = 0.7))
    ) +
    labs(title = paste0("(", panel_label[label_idx], ") ", scenario, " (With AC adoption)"),
         x = "Cumulative population (%), ranked by 2014 AC penetration rate",
         y = "Cumulative excess deaths (%)") +
    annotate("rect", xmin = 0.03, xmax = 0.43, ymin = 0.75, ymax = 0.97,
             color = "black", fill = "white", size = 0.6) +
    annotate("text", x = 0.05, y = 0.94,
             label = paste("Gini =", round(gini_with, 3)),
             hjust = 0, vjust = 1, size = 4, fontface = "bold") +
    annotate("segment", x = 0.05, xend = 0.18, y = 0.86, yend = 0.86, color = "green4", size = 1.2) +
    annotate("text", x = 0.20, y = 0.86, label = "Lorenz curve", hjust = 0, size = 3.5) +
    annotate("segment", x = 0.05, xend = 0.18, y = 0.81, yend = 0.81,
             color = "black", linetype = "dashed", size = 0.8) +
    annotate("text", x = 0.20, y = 0.81, label = "Perfect equality", hjust = 0, size = 3.5) +
    theme_minimal(base_size = 12) +
    coord_fixed(ratio = 1, xlim = c(0,1), ylim = c(0,1)) +
    theme(
      plot.title = element_text(face = "bold", hjust = 0.5, margin = margin(b = 4)),
      panel.grid = element_blank(),
      panel.border = element_rect(color = "black", fill = NA, size = 1),
      axis.line = element_blank(),
      plot.margin = margin(10, 10, 5, 5),
      
      # Only panel (d) shows the big beautiful legend
      legend.position = ifelse(show_legend, "right", "none"),
      legend.title = element_text(size = 14, face = "bold"),
      legend.text  = element_text(size = 12.5),
      legend.key.height = unit(1.4, "cm"),
      legend.key.width  = unit(1.4, "cm"),
      legend.background = element_blank()
    )
  
  label_idx <- label_idx + 1
  
  # Store plots
  plot_list[[length(plot_list) + 1]] <- p_without
  plot_list[[length(plot_list) + 1]] <- p_with
}

# -------------------------------------------------
# Combine all 6 panels (legend automatically appears only next to panel d)
# -------------------------------------------------
final_figure <- wrap_plots(plot_list, ncol = 2, byrow = TRUE)

# -------------------------------------------------
# Display and save
# -------------------------------------------------
print(final_figure)

ggsave("Lorenz_ALL_SSP_3x2_OneBigLegend_RightOf_D_1125update.png",
       final_figure, width = 16, height = 18, dpi = 600, bg = "white")
