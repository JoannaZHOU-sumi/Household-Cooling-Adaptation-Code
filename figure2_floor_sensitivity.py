# -*- coding: utf-8 -*-






from pathlib import Path
import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import figure2_plotting as f

B = Path(__file__).resolve().parent.parent
OUT = B / 'figures/figure2'
FLOORS = (21, 22, 23)


def prepare_floor_sensitivity():
    tables = {}
    for floor in FLOORS:
        root = B / 'results' if floor == 22 else B / 'results' / f'sensitivity_floor{floor}'
        for variant in ('M1', 'M2'):
            q = pd.read_csv(root / variant / 'figure1_county.csv.gz').query('gamma == 1').copy()
            q['delta_P'] = q.P_2060 - q.P_2014
            tables[floor, variant] = q
    align = ['SSP', 'level', 'mcode']
    main = tables[22, 'M2'].set_index(align).sort_index()
    for floor in (21, 23):
        alternate = tables[floor, 'M2'].set_index(align).sort_index()
        pd.testing.assert_index_equal(main.index, alternate.index)
        for col in ['A', 'population', 'P_2014', 'P_2060']:
            np.testing.assert_allclose(main[col], alternate[col], rtol=1e-12, atol=1e-8)
    low = tables[21, 'M2'].set_index(align).sort_index()
    high = tables[23, 'M2'].set_index(align).sort_index()
    assert (low.D >= main.D - 1e-8).all() and (main.D >= high.D - 1e-8).all()
    rows = []
    for floor in FLOORS:
        for ssp in (126, 245, 585):
            for level in range(5):
                for state, variant, col in [('reference', 'M2', 'D'),
                                            ('strict26', 'M2', 'R'),
                                            ('all_risk_days', 'M1', 'R')]:
                    q = tables[floor, variant]
                    q = q[q.SSP.eq(ssp) & q.level.eq(level)].sort_values(['delta_P', 'mcode'], kind='stable')
                    assert len(q) == 2456
                    x, y, index, signed = f.curve(q[col], q.population)
                    rows.append(dict(health_floor_C=floor, SSP=ssp, level=level, state=state,
                        I=index, signed_diagnostic=signed, deaths=float(q[col].sum()),
                        reference_deaths=float(q.D.sum()),
                        avoided_deaths=0. if state == 'reference' else float(q.A.sum()),
                        protection_fraction=0. if state == 'reference' else float(q.A.sum() / q.D.sum()),
                        high20_death_share=float(1 - np.interp(.8, x, y))))
    data = pd.DataFrame(rows)
    current = pd.read_csv(OUT / 'plot_data/indices_and_population_shares.csv')
    check = data.query('health_floor_C == 22').merge(current,
        on=['SSP', 'level', 'state'], suffixes=('', '_current'), validate='one_to_one')
    assert len(check) == 45
    for col in ['I', 'signed_diagnostic', 'deaths', 'high20_death_share']:
        np.testing.assert_allclose(check[col], check[col + '_current'], rtol=1e-11, atol=1e-8)
    data.to_csv(OUT / 'plot_data/health_floor21_22_23_indices.csv', index=False, encoding='utf-8-sig')
    ranges = data.groupby(['SSP', 'level', 'state']).I.agg(['min', 'max']).reset_index()
    ranges.to_csv(OUT / 'plot_data/health_floor21_23_ranges.csv', index=False, encoding='utf-8-sig')
    report = dict(passed=True, primary_health_floor_C=22, sensitivity_health_floors_C=[21, 23],
        AC_operation_threshold_C=26, fixed_county_ranking='delta_P ascending, then mcode',
        plotted_scenario_grade_floor_combinations=len(data),
        main_22C_indices_and_shares_reproduced=45,
        M2_avoided_deaths_unchanged_across_floors=True,
        M2_invariant_rows_per_floor=len(main),
        sensitivity_whiskers='min/max across the three floor settings 21,22,23 C',
        circle_marker='21 C health floor', diamond_marker='23 C health floor',
        concentration_curves_and_GCM_shading='22 C main floor, unchanged')
    return data, report


def add_floor_ranges(ax, ssp, data):
    q = data[data.SSP.eq(ssp)].set_index(['level', 'state', 'health_floor_C'])
    # Numeric labels retain the 22 C values and are placed above the whiskers.
    annotations = list(ax.texts)
    k = 0
    for j, state in enumerate(f.STATES):
        for level in range(5):
            x = level + (j - 1) * .255
            values = np.array([q.loc[(level, state, floor), 'I'] for floor in FLOORS])
            center = values[1]
            lower, upper = values.min(), values.max()
            # Draw the sensitivity range at the same x coordinate as the estimate.
            line = ax.plot([x, x], [lower, upper], color='#343434', lw=.7,
                solid_capstyle='butt', zorder=6)[0]
            circle = ax.plot(x, values[0], marker='o', ms=3.3, mfc='white',
                mec='#343434', mew=.65, ls='none', zorder=7)
            diamond = ax.plot(x, values[2], marker='D', ms=3.0, mfc='white',
                mec='#343434', mew=.65, ls='none', zorder=7)
            np.testing.assert_array_equal(line.get_xdata(), [x, x])
            np.testing.assert_array_equal(circle[0].get_xdata(), [x])
            np.testing.assert_array_equal(diamond[0].get_xdata(), [x])
            annotations[k].xy = (x, upper)
            annotations[k].set_position((0, 4))
            k += 1
    marker_handles = [Line2D([0], [0], ls='none', marker='o', mfc='white',
        mec='#343434', ms=3.7, label='21°C health floor'),
        Line2D([0], [0], ls='none', marker='D', mfc='white',
        mec='#343434', ms=3.5, label='23°C health floor')]
    legend = ax.legend(handles=marker_handles, loc='upper left', ncol=2,
        frameon=False, fontsize=7.0, columnspacing=.9, handletextpad=.35, borderaxespad=.15)
    return legend


def load_main_curves():
    summary = pd.read_csv(OUT / 'plot_data/indices_and_population_shares.csv').set_index(['SSP', 'level', 'state'])
    nodes = pd.read_csv(OUT / 'plot_data/concentration_curves.csv.gz')
    rawbands = pd.read_csv(OUT / 'plot_data/GCM_pointwise_ranges.csv.gz')
    curves, bands = {}, {}
    for key, q in nodes.groupby(['SSP', 'level', 'state'], sort=False):
        row = summary.loc[key]
        curves[key] = (q.cumulative_population.to_numpy(), q.cumulative_deaths.to_numpy(),
                       row.I, row.signed_diagnostic)
    for key, q in rawbands.groupby(['SSP', 'level', 'state'], sort=False):
        np.testing.assert_allclose(q.cumulative_population, f.GRID, atol=1e-12)
        bands[key] = (q.lower.to_numpy(), q.upper.to_numpy())
    return curves, bands


def verify_bounds(fig):
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    artists = list(fig.texts)
    for ax in fig.axes:
        artists.extend([ax.title, ax._left_title, ax.xaxis.label, ax.yaxis.label])
        artists.extend(list(ax.texts) + list(ax.get_xticklabels()) + list(ax.get_yticklabels()))
        if ax.get_legend() is not None:
            artists.extend(ax.get_legend().get_texts())
    for legend in fig.legends:
        artists.extend(legend.get_texts())
    for artist in artists:
        if not artist.get_visible() or not artist.get_text():
            continue
        box = artist.get_window_extent(renderer)
        assert box.x0 >= -1 and box.y0 >= -1 and box.x1 <= fig.bbox.width + 1 and box.y1 <= fig.bbox.height + 1, artist.get_text()


def assemble_word(ssp, curves, bands, data, explicit_scope=False):
    """Lay out the panels at manuscript width."""
    fig = plt.figure(figsize=(6.8, 8.8))
    positions = [[.095, .724, .385, .247], [.535, .724, .385, .247],
                 [.095, .422, .385, .247], [.535, .422, .385, .247],
                 [.095, .120, .385, .247], [.535, .120, .385, .247]]
    axes = [fig.add_axes(p) for p in positions]
    f.draw_curve(axes[0], ssp, 0, 'a', curves, bands)
    f.draw_bars(axes[1], ssp, 'b', curves)
    for ax, level, letter in zip(axes[2:], range(1, 5), 'cdef'):
        f.draw_curve(ax, ssp, level, letter, curves, bands)
    for i, ax in enumerate(axes):
        title = ax.get_title(loc='left')
        ax.set_title(title, loc='left', fontweight='bold', fontsize=9, pad=4.5)
        ax.tick_params(axis='both', labelsize=7.3, pad=3)
        for text in ax.texts:
            text.set_fontsize(7.0 if i == 1 else 7.6)
    axes[1].yaxis.label.set_fontsize(8)
    axes[1].yaxis.labelpad = 2
    add_floor_ranges(axes[1], ssp, data)
    suffix = ' [a, c–f]' if explicit_scope else ''
    ylabel = fig.text(.052, .55, 'Cumulative share of heat-related deaths (%)' + suffix,
        rotation=90, ha='center', va='center', fontsize=8.3)
    xlabel = fig.text(.515, .075,
        'Cumulative 2060 population, ranked by AC penetration increase (%)' + suffix,
        ha='center', va='center', fontsize=8)
    legend = fig.legend(handles=f.handles(), loc='upper center', bbox_to_anchor=(.515, .057),
        frameon=False, ncol=1, fontsize=7.6, handlelength=2.6,
        labelspacing=.22, borderaxespad=0, borderpad=.15)
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    # Place the shared y title six points outside the left-column tick labels.
    tick_left = min(t.get_window_extent(renderer).x0
        for ax in [axes[0], axes[2], axes[4]] for t in ax.get_yticklabels())
    ylabel_right = ylabel.get_window_extent(renderer).x1
    shift = (tick_left - 6 * fig.dpi / 72 - ylabel_right) / fig.bbox.width
    ylabel.set_x(ylabel.get_position()[0] + shift)
    verify_bounds(fig)
    renderer = fig.canvas.get_renderer()
    xlabel_box = xlabel.get_window_extent(renderer)
    legend_box = legend.get_window_extent(renderer)
    pixels_per_point = fig.dpi / 72
    legend_gap = (xlabel_box.y0 - legend_box.y1) / pixels_per_point
    assert 2 <= legend_gap <= 10, legend_gap
    bottom_tick_floor = min(t.get_window_extent(renderer).y0
        for ax in axes[-2:] for t in ax.get_xticklabels())
    xlabel_gap = (bottom_tick_floor - xlabel_box.y1) / pixels_per_point
    assert 2 <= xlabel_gap <= 15, xlabel_gap
    row_gaps = []
    for above, below in [(axes[0], axes[2]), (axes[1], axes[3]),
                         (axes[2], axes[4]), (axes[3], axes[5])]:
        tick_floor = min(t.get_window_extent(renderer).y0 for t in above.get_xticklabels())
        title_top = below._left_title.get_window_extent(renderer).y1
        gap = (tick_floor - title_top) / pixels_per_point
        assert gap >= 1, gap
        row_gaps.append(float(gap))
    floor_legend_box = axes[1].get_legend().get_window_extent(renderer)
    for label in axes[1].texts:
        assert not floor_legend_box.overlaps(label.get_window_extent(renderer)), label.get_text()
    layout = dict(SSP=ssp, figure_inches=[6.8, 8.8], insert_width_cm=17,
        insert_height_cm=22, legend_gap_below_x_label_pt=float(legend_gap),
        x_label_gap_below_tick_labels_pt=float(xlabel_gap),
        row_tick_to_next_title_gaps_pt=row_gaps,
        smallest_value_label_at_17cm_pt=float(7.0 * 17 / (6.8 * 2.54)),
        marker_legend_does_not_overlap_bar_numbers=True,
        shared_y_title_gap_from_tick_labels_pt=float(
            (tick_left - ylabel.get_window_extent(renderer).x1) / pixels_per_point),
        shared_axis_scope_shown=explicit_scope,
        curve_baseline_label='No further AC', first_bar_category='All')
    return fig, layout


def main():
    data, report = prepare_floor_sensitivity()
    curves, bands = load_main_curves()
    layouts = []
    for ssp in (245, 126, 585):
        fig, layout = assemble_word(ssp, curves, bands, data)
        layouts.append(layout)
        stem = f'Figure2_SSP{ssp}_22C_word_floor21_23_review'
        fig.savefig(OUT / f'{stem}.png', dpi=300)
        fig.savefig(OUT / f'{stem}.svg')
        if ssp == 245:
            fig.savefig(OUT / 'Figure2_SSP245_DOCX.png', dpi=300)
            fig.savefig(OUT / 'Figure2_SSP245_DOCX.svg')
        plt.close(fig)
    # Shared axis labels for the five concentration curves.
    fig, scope_layout = assemble_word(245, curves, bands, data, explicit_scope=True)
    fig.savefig(OUT / 'Figure2_SSP245_DOCX_axes_scope.png', dpi=300)
    fig.savefig(OUT / 'Figure2_SSP245_DOCX_axes_scope.svg')
    plt.close(fig)
    # Export the individual curve panels.
    for letter, level in zip('acdef', range(5)):
        fig = plt.figure(figsize=(4.3, 4.45))
        ax = fig.add_axes([.16, .25, .77, .70])
        f.draw_curve(ax, 245, level, letter, curves, bands, standalone=True)
        fig.legend(handles=f.handles(), loc='lower center', bbox_to_anchor=(.54, .005),
            frameon=False, fontsize=6.8, ncol=1)
        fig.savefig(OUT / f'panels/panel_{letter}_SSP245.png', dpi=260)
        fig.savefig(OUT / f'panels/panel_{letter}_SSP245.svg')
        plt.close(fig)
    fig = plt.figure(figsize=(4.7, 4.65))
    ax = fig.add_axes([.16, .25, .80, .70])
    f.draw_bars(ax, 245, 'b', curves)
    add_floor_ranges(ax, 245, data)
    fig.legend(handles=f.handles(), loc='lower center', bbox_to_anchor=(.55, .005),
        frameon=False, fontsize=7.0, ncol=1)
    verify_bounds(fig)
    stem = OUT / 'panels/panel_b_SSP245_floor21_23'
    fig.savefig(str(stem) + '.png', dpi=260)
    fig.savefig(str(stem) + '.svg')
    plt.close(fig)
    report['rendered_text_within_canvas'] = True
    report['range_segment_and_markers_share_same_x'] = True
    report['range_segment_has_no_horizontal_caps'] = True
    report['DOCX_layouts'] = layouts
    report['shared_axis_scope_option_layout'] = scope_layout
    (B / 'audit/figure2_floor_sensitivity_validation_20261113.json').write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print(data.query('SSP == 245 and level == 0').to_string(index=False))


if __name__ == '__main__':
    main()
