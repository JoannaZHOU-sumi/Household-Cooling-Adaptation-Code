# -*- coding: utf-8 -*-






from pathlib import Path
import hashlib
import json
import os
import sys

CODE = Path(__file__).resolve().parent
ROOT = CODE.parent
OUT = ROOT / 'figures/figure4'
os.environ.setdefault('MPLCONFIGDIR', str(ROOT / 'audit/mpl_cache'))
sys.path.insert(0, str(CODE / 'vendor'))
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Ellipse
import seaborn as sns
from scipy.stats import linregress
from adjustText import adjust_text

SOURCE = ROOT / 'results/M2/figure4_electricity_health.csv'
REGION_COLORS = {
    'Northeast China': '#1a94aa', 'Northwest China': '#1a5289',
    'North China': '#8e6599', 'East China': '#4eaa4d',
    'Central China': '#e4a68e', 'Southwest China': '#d71a1a',
    'South China': '#a41a3b',
}
REGION_MAP = {'东北': 'Northeast China', '西北': 'Northwest China',
              '华北': 'North China', '华东': 'East China',
              '华中': 'Central China', '西南': 'Southwest China',
              '华南': 'South China'}
SCENARIOS = ['SSP126', 'SSP245', 'SSP585',
             'SSP126_Tech', 'SSP245_Tech', 'SSP585_Tech']


def export_panels(fig, axes, folder):
    folder.mkdir(parents=True, exist_ok=True)
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    for i, ax in enumerate(axes):
        box = ax.get_tightbbox(renderer).transformed(
            fig.dpi_scale_trans.inverted()).expanded(1.035, 1.05)
        for ext in ['png', 'svg']:
            fig.savefig(folder / f'panel_{chr(97+i)}.{ext}',
                        dpi=300, bbox_inches=box)


def load_data():
    q = pd.read_csv(SOURCE).query('gamma == 1 and level == 0').copy()
    assert set(q.variant) == {'M2'}
    assert len(q) == 84 and q.groupby('SSP').province_en.nunique().eq(28).all()
    assert not q[['SSP', 'province_en']].duplicated().any()
    assert q.region.isin(REGION_MAP).all()
    assert q[['A_per100k', 'E_percapita_kWh', 'E_tech_percapita_kWh',
              'P_diff']].notna().all().all()
    np.testing.assert_allclose(q.A_per100k, q.A / q.population * 1e5)
    np.testing.assert_allclose(q.E_percapita_kWh, q.E_kWh / q.population)
    np.testing.assert_allclose(q.E_tech_percapita_kWh, q.E_tech_kWh / q.population)
    np.testing.assert_allclose(q.P_diff, q.P_2060_prov - q.P_2014_prov)
    parts = []
    for s in [126, 245, 585]:
        for tech in [False, True]:
            z = q[q.SSP == s].copy()
            z['Scenario'] = f'SSP{s}' + ('_Tech' if tech else '')
            
            
            z['elec_per_capita_kWh'] = z[
                'E_tech_percapita_kWh' if tech else 'E_percapita_kWh'] / 1000
            z['lives_saved_per_100k'] = z.A_per100k
            z['region'] = z.region.map(REGION_MAP)
            parts.append(z)
    return q, pd.concat(parts, ignore_index=True)



def main():
    for p in [OUT, OUT / 'plot_data']:
        p.mkdir(parents=True, exist_ok=True)
    before_hash = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    q, data = load_data()
    q.to_csv(OUT / 'plot_data/M2_matched_28_provinces.csv',
             index=False, encoding='utf-8-sig')
    data.to_csv(OUT / 'plot_data/Figure4_original_column_adapter.csv',
                index=False, encoding='utf-8-sig')
    plt.rcdefaults()
    plt.rcParams['svg.fonttype'] = 'none'
    fig, axes = plt.subplots(2, 3, figsize=(16, 12))
    axes = axes.flatten()
    regression = []
    for i, scenario in enumerate(SCENARIOS):
        ax = axes[i]
        t = data[data.Scenario == scenario].sort_values('P_diff', ascending=False)
        ax.scatter(x=t.elec_per_capita_kWh, y=t.lives_saved_per_100k,
                   s=t.P_diff * 1000, c=t.region.map(REGION_COLORS),
                   alpha=.7, edgecolors='none', zorder=2)
        sns.regplot(x='elec_per_capita_kWh', y='lives_saved_per_100k', data=t,
                    scatter=False, line_kws={'color': 'red', 'lw': 2},
                    ax=ax, ci=None)
        for r in t.itertuples():
            ax.text(r.elec_per_capita_kWh, r.lives_saved_per_100k + .3,
                    r.province_en, fontsize=8, ha='center', va='bottom',
                    color='black', zorder=3)
        ax.set_title(f'({chr(97+i)}) {scenario}', fontsize=13)
        ax.set_xlabel('Electricity Consumption per Capita (MWh)', fontsize=11)
        ax.set_ylabel('Lives Saved per 100,000 People', fontsize=11)
        ax.set_xlim(-.1, 2.0)
        ax.set_ylim(-.1, 26)
        ax.grid(True, linestyle='--', alpha=.3)
        fit = linregress(t.elec_per_capita_kWh, t.lives_saved_per_100k)
        regression.append(dict(Scenario=scenario, n=len(t), slope=fit.slope,
                               intercept=fit.intercept, r=fit.rvalue,
                               r_squared=fit.rvalue**2, p_value=fit.pvalue))
    handles = [Line2D([], [], marker='o', color='w', label=r,
                      markerfacecolor=c, markersize=12)
               for r, c in REGION_COLORS.items()]
    fit_legend = fig.legend(handles=[Line2D([], [], color='red', lw=2,
                                           label='Linear fit (OLS)')],
                            bbox_to_anchor=(1.015, .58), loc='upper left',
                            frameon=False, fontsize=10)
    region_legend = fig.legend(handles=handles, title='Region', bbox_to_anchor=(1.015, .78),
               loc='upper left', frameon=False)
    size_handles = [Line2D([], [], marker='o', ls='', color='#555555', alpha=.7,
                           markersize=np.sqrt(p * 1000), label=f'{p*100:.0f} pp')
                    for p in [.2, .5, .8]]
    size_legend = fig.legend(handles=size_handles,
               title='AC Penetration\nRate Growth\n(P2060 − P2014)',
               bbox_to_anchor=(1.015, .49), loc='upper left', frameon=False,
               labelspacing=2.7, handletextpad=1.3)
    fig.tight_layout()
    fig.canvas.draw()
    for i, scenario in enumerate(SCENARIOS):
        ax = axes[i]
        t = data[data.Scenario == scenario].sort_values('P_diff', ascending=False)
        np.random.seed(20261108)
        adjust_text(list(ax.texts), x=t.elec_per_capita_kWh.to_numpy(),
                    y=t.lives_saved_per_100k.to_numpy(), ax=ax, iter_lim=250,
                    expand=(1.03, 1.08), force_text=(.08, .15),
                    force_static=(.03, .06), force_pull=(.02, .02),
                    ensure_inside_axes=True, prevent_crossings=True,
                    arrowprops=dict(arrowstyle='-', color='#777777', lw=.3),
                    min_arrow_len=8)
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    marker_boxes = [h.get_window_extent(renderer) for h in size_legend.legend_handles]
    marker_gaps_pt = [(marker_boxes[i].y0-marker_boxes[i+1].y1)/fig.dpi*72
                      for i in range(2)]
    assert min(marker_gaps_pt) > 4, marker_gaps_pt
    legend_boxes = [l.get_window_extent(renderer)
                    for l in [fit_legend, region_legend, size_legend]]
    assert not any(legend_boxes[i].overlaps(legend_boxes[j])
                   for i in range(3) for j in range(i+1, 3))
    for ext in ['png', 'svg']:
        fig.savefig(OUT / f'Figure4_M2_original_code.{ext}',
                    dpi=300, bbox_inches='tight')
    export_panels(fig, axes, OUT / 'panels_clean')

    # Shade the illustrative regions at fixed axes coordinates.
    ellipses = []
    for ax in axes:
        ellipses.append(ax.add_patch(Ellipse((.16, .43), .30, .86, transform=ax.transAxes,
                            facecolor='#80AAFF', edgecolor='none', alpha=.16,
                            zorder=.1)))
        ellipses.append(ax.add_patch(Ellipse((.56, .26), .86, .55, transform=ax.transAxes,
                            facecolor='#F2A6B5', edgecolor='none', alpha=.16,
                            zorder=.1)))
    for ext in ['png', 'svg']:
        fig.savefig(OUT / f'Figure4_M2_original_code_with_shading.{ext}',
                    dpi=300, bbox_inches='tight')
    export_panels(fig, axes, OUT / 'panels_with_shading')
    # Share one pair of axis labels across the six panels.
    for patch in ellipses:
        patch.remove()
    for ax in axes:
        ax.set_xlabel('')
        ax.set_ylabel('')
    fig.subplots_adjust(left=.068, bottom=.065, wspace=.15, hspace=.16)
    fig.supxlabel('Electricity Consumption per Capita (MWh)',
                   x=.51, y=.012, fontsize=13)
    fig.supylabel('Lives Saved per 100,000 People',
                   x=.012, y=.51, fontsize=13)
    for ext in ['png', 'svg']:
        fig.savefig(OUT / f'Figure4_M2_shared_axes.{ext}',
                    dpi=300, bbox_inches='tight')
    plt.close(fig)
    pd.DataFrame(regression).to_csv(OUT / 'plot_data/Figure4_OLS_coefficients.csv',
                                   index=False)

    
    assert data.groupby('Scenario').province_en.nunique().reindex(SCENARIOS).eq(28).all()
    national = []
    for s, t in q.groupby('SSP'):
        national.append(dict(SSP=int(s), n_provinces=len(t),
                             E_kWh=t.E_kWh.sum(), E_tech_kWh=t.E_tech_kWh.sum(),
                             A=t.A.sum(), E_per_avoided_death=t.E_kWh.sum()/t.A.sum(),
                             E_tech_per_avoided_death=t.E_tech_kWh.sum()/t.A.sum()))
    pd.DataFrame(national).to_csv(OUT / 'plot_data/national_E_per_A_matched28.csv',
                                 index=False)
    report = dict(passed=True, variant='M2', gamma=1,
                  health_floor_C=22, operating_threshold_C=26,
                  n_provinces=28, n_source_rows=84, n_plotted_points=168,
                  input=str(SOURCE.relative_to(ROOT)), input_sha256=before_hash,
                  input_unchanged=before_hash == hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
                  legend_linear_fit_label='Linear fit (OLS)',
                  legend_order_top_to_bottom=['Region', 'Linear fit (OLS)', 'AC penetration growth'],
                  legend_marker_clear_gaps_pt=marker_gaps_pt,
                  legend_blocks_do_not_overlap=True,
                  shared_axes_version=dict(file='Figure4_M2_shared_axes',
                                           xlabel_count=1, ylabel_count=1),
                  style=dict(figsize_inches=[16, 12], region_colors=REGION_COLORS,
                             bubble_area='P_diff * 1000', alpha=.7,
                             fit='seaborn OLS, red, linewidth 2, no CI',
                             axes_xlim=[-.1, 2], axes_ylim=[-.1, 26],
                             labels='original +0.3 offset, then adjustText 1.4.0',
                             svg_text_editable=True, optional_ellipses='illustrative regions in axes coordinates'),
                  figure3_full_energy_provinces=31,
                  figure4_energy_health_comparison_provinces=28,
                  national_ratios=national, regressions=regression)
    assert report['input_unchanged']
    (OUT / 'verification_20261114.json').write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(dict(passed=True, output=str(OUT), points=len(data),
                          ratios_million_kWh=[r['E_per_avoided_death']/1e6 for r in national]),
                     ensure_ascii=False))


if __name__ == '__main__':
    main()
