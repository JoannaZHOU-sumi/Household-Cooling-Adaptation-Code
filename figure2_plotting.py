# -*- coding: utf-8 -*-





from pathlib import Path
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
from matplotlib.lines import Line2D
from heat_risk_labels import HEAT_RISK_LABELS, HEAT_RISK_BAR_LABELS

B = Path(__file__).resolve().parent.parent
R = B / 'results'
OUT = B / 'figures/figure2'
STATES = ('reference', 'strict26', 'all_risk_days')
COLORS = {'reference': '#A56D68', 'strict26': '#4F7A72', 'all_risk_days': '#4B8097'}
LABELS = {'reference': 'No further AC penetration growth',
          'strict26': 'AC protection with a 26°C operating threshold',
          'all_risk_days': 'AC protection with no operating restriction'}
SHORT = {'reference': 'No further AC', 'strict26': '26°C threshold',
         'all_risk_days': 'No restriction'}
STYLES = {'reference': '-', 'strict26': '-', 'all_risk_days': (0, (5, 2.5))}
GRID = np.linspace(0, 1, 501)
plt.rcParams.update({'font.family': 'Arial', 'font.size': 8,
    'axes.labelsize': 8, 'axes.titlesize': 9, 'xtick.labelsize': 7,
    'ytick.labelsize': 7, 'axes.linewidth': .65, 'svg.fonttype': 'none',
    'savefig.facecolor': 'white'})


def curve(deaths, population):
    deaths = np.asarray(deaths, float)
    population = np.asarray(population, float)
    assert np.isfinite(deaths).all() and (deaths >= -1e-8).all()
    assert deaths.sum() > 0
    x = np.r_[0., population.cumsum() / population.sum()]
    y = np.r_[0., deaths.cumsum() / deaths.sum()]
    x[-1] = y[-1] = 1.
    signed = float(1 - 2 * np.trapezoid(y, x))
    return x, y, abs(signed), signed


def prepare_data():

    (B / 'audit').mkdir(exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'plot_data').mkdir(exist_ok=True)
    (OUT / 'panels').mkdir(exist_ok=True)
    prepared = pd.read_csv(R / 'inputs/prepared_counties.csv')
    tables = {v: pd.read_csv(R / v / 'figure1_county.csv.gz').query('gamma == 1')
              for v in ('M1', 'M2')}
    models = json.loads((B / 'inputs/daily_manifest.json').read_text(encoding='utf-8'))['models']
    erow = pd.read_csv(B / 'inputs/graded_ER_original.csv').iloc[0]
    er = np.array([erow[f'level{j}_pi'] / 100 for j in range(1, 5)])
    curves, bands, summary, samples, nodes, quantiles, source_rows = {}, {}, [], [], [], [], []
    for ssp in (126, 245, 585):
        q = prepared[prepared.SSP.eq(ssp)].copy()
        q['delta_P'] = q.P_2060 - q.P_2014
        q = q.sort_values(['delta_P', 'mcode'], kind='stable').reset_index(drop=True)
        assert len(q) == 2456
        factor = ((q.P_2060 - q.P_2014) / (1 - q.P_2014)).to_numpy()
        raw = {state: [] for state in STATES}
        for model in models:
            e = pd.read_csv(R / 'exposure' / f'SSP{ssp}_{model}.csv.gz')
            e = e[e.season.eq('JunSep')].set_index('mcode').loc[q.mcode]
            d = q.daily_deaths.to_numpy()[:, None] * er * e[[f'level{j}_days' for j in range(1, 5)]].to_numpy()
            hot = q.daily_deaths.to_numpy()[:, None] * er * e[[f'level{j}_hot_days' for j in range(1, 5)]].to_numpy()
            raw['reference'].append(d)
            raw['strict26'].append(d - hot * factor[:, None])
            raw['all_risk_days'].append(d * (1 - factor[:, None]))
        raw = {state: np.stack(values) for state, values in raw.items()}
        for level in range(5):
            a = tables['M1'].query('SSP == @ssp and level == @level').set_index('mcode').loc[q.mcode]
            b = tables['M2'].query('SSP == @ssp and level == @level').set_index('mcode').loc[q.mcode]
            np.testing.assert_allclose(a.D, b.D, atol=1e-8)
            assert (a.R <= b.R + 1e-8).all() and (b.R <= b.D + 1e-8).all()
            for state, deaths in [('reference', b.D.to_numpy()), ('strict26', b.R.to_numpy()),
                                  ('all_risk_days', a.R.to_numpy())]:
                x, y, index, signed = curve(deaths, q.population)
                key = (ssp, level, state)
                curves[key] = (x, y, index, signed)
                model_deaths = raw[state].sum(2) if level == 0 else raw[state][:, :, level - 1]
                np.testing.assert_allclose(model_deaths.mean(0), deaths, rtol=1e-11, atol=1e-8)
                model_curves = []
                for model, md in zip(models, model_deaths):
                    mx, my, mi, ms = curve(md, q.population)
                    model_curves.append(np.interp(GRID, mx, my))
                    samples.append(dict(SSP=ssp, level=level, state=state, GCM=model,
                        I=mi, signed_diagnostic=ms, deaths=float(md.sum())))
                lo, hi = np.quantile(model_curves, [.025, .975], axis=0)
                bands[key] = (lo, hi)
                quantiles.append(pd.DataFrame(dict(SSP=ssp, level=level, state=state,
                    cumulative_population=GRID, lower=lo, upper=hi)))
                summary.append(dict(SSP=ssp, level=level, state=state, deaths=float(deaths.sum()),
                    I=index, signed_diagnostic=signed, low20_death_share=float(np.interp(.2, x, y)),
                    high20_death_share=float(1 - np.interp(.8, x, y))))
                nodes.append(pd.DataFrame(dict(SSP=ssp, level=level, state=state,
                    cumulative_population=x, cumulative_deaths=y)))
                if level == 0:
                    source_rows.append(pd.DataFrame(dict(SSP=ssp, state=state, mcode=q.mcode,
                        province_en=q.province_en, population=q.population,
                        delta_P=q.delta_P, deaths=deaths)))
    summary = pd.DataFrame(summary)
    samples = pd.DataFrame(samples)
    assert len(summary) == 45 and not summary.duplicated(['SSP', 'level', 'state']).any()
    summary.to_csv(OUT / 'plot_data/indices_and_population_shares.csv', index=False, encoding='utf-8-sig')
    samples.to_csv(OUT / 'plot_data/GCM_indices.csv', index=False, encoding='utf-8-sig')
    pd.concat(nodes).to_csv(OUT / 'plot_data/concentration_curves.csv.gz', index=False, compression='gzip')
    pd.concat(quantiles).to_csv(OUT / 'plot_data/GCM_pointwise_ranges.csv.gz', index=False, compression='gzip')
    pd.concat(source_rows).to_csv(OUT / 'plot_data/ranked_county_totals.csv.gz', index=False, compression='gzip')
    paired = samples.query('level == 0').pivot(index=['SSP', 'GCM'], columns='state', values='I')
    counts = (paired.strict26 > paired.reference).groupby(level=0).sum().to_dict()
    report = dict(passed=True, original_ranking='delta_P ascending, then mcode; same order in all states',
        original_I='abs(1-2*integral(C(x) dx))', scenario_grade_state_combinations=len(summary),
        models=len(models), active_county_results_reproduced=True,
        county_deaths_M1_le_M2_le_reference=True, pointwise_GCM_percentiles=[2.5, 97.5],
        overall_models_with_M2_I_above_reference={str(k): int(v) for k, v in counts.items()},
        figure_inches=[8.6, 11])
    (B / 'audit/figure2_review_validation_20261112.json').write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    return curves, bands, summary, report


def handles():
    return [Line2D([0], [0], color=COLORS[s], ls=STYLES[s],
        lw=1.65 if s == 'strict26' else 1.35, label=LABELS[s]) for s in STATES]


def draw_curve(ax, ssp, level, letter, curves, bands, standalone=False):
    for state in STATES:
        x, y, index, _ = curves[ssp, level, state]
        lo, hi = bands[ssp, level, state]
        ax.fill_between(GRID, lo, hi, color=COLORS[state], alpha=.075, lw=0)
        ax.plot(x, y, color=COLORS[state], ls=STYLES[state],
            lw=1.65 if state == 'strict26' else 1.35, zorder=4)
    ax.plot([0, 1], [0, 1], color='#686868', lw=.65, ls=(0, (4, 3)), zorder=2)
    ax.set(xlim=(0, 1), ylim=(0, 1), xticks=np.linspace(0, 1, 6), yticks=np.linspace(0, 1, 6))
    ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.set_aspect('equal', adjustable='box')
    title = HEAT_RISK_LABELS[level]
    ax.set_title(f'{letter}  {title}', loc='left', fontweight='bold', pad=6)
    for j, state in enumerate(STATES):
        ax.text(.035, .955 - j * .068, f'{SHORT[state]}: I = {curves[ssp, level, state][2]:.3f}',
            transform=ax.transAxes, color=COLORS[state], fontsize=7.1, va='top')
    if standalone:
        ax.set_xlabel('Cumulative population, ranked by AC penetration increase (%)')
        ax.set_ylabel('Cumulative share of heat-related deaths (%)')


def draw_bars(ax, ssp, letter, curves):
    positions = np.arange(5)
    for j, state in enumerate(STATES):
        values = [curves[ssp, level, state][2] for level in range(5)]
        xpos = positions + (j - 1) * .255
        ax.bar(xpos, values, width=.235, color=COLORS[state], edgecolor='white', linewidth=.35)
        for x, value in zip(xpos, values):
            ax.annotate(f'{value:.3f}', (x, value), xytext=(0, 3), textcoords='offset points',
                ha='center', va='bottom', rotation=90, fontsize=6.4, color=COLORS[state])
    ax.set(ylim=(0, .45), yticks=np.arange(0, .41, .1), xlim=(-.57, 4.57),
        xticks=positions, xticklabels=HEAT_RISK_BAR_LABELS)
    ax.set_ylabel('Inequality index, I', fontsize=8)
    ax.set_title(f'{letter}  Inequality across heat-risk levels', loc='left', fontweight='bold', pad=6)
    ax.grid(axis='y', color='#E7E7E7', lw=.45)
    ax.set_axisbelow(True)
    for edge in ['top', 'right']:
        ax.spines[edge].set_visible(False)
    ax.tick_params(axis='x', labelsize=6.8)


def assemble(ssp, curves, bands):
    fig = plt.figure(figsize=(8.6, 11))
    positions = [[.095, .716, .385, .261], [.575, .716, .385, .261],
                 [.095, .405, .385, .261], [.575, .405, .385, .261],
                 [.095, .094, .385, .261], [.575, .094, .385, .261]]
    axes = [fig.add_axes(p) for p in positions]
    draw_curve(axes[0], ssp, 0, 'a', curves, bands)
    draw_bars(axes[1], ssp, 'b', curves)
    for ax, level, letter in zip(axes[2:], range(1, 5), 'cdef'):
        draw_curve(ax, ssp, level, letter, curves, bands)
    fig.text(.018, .54, 'Cumulative share of heat-related deaths (%)',
        rotation=90, ha='center', va='center', fontsize=8.5)
    fig.text(.52, .055, 'Cumulative 2060 population, ranked by AC penetration increase (%)',
        ha='center', fontsize=8)
    legend = fig.legend(handles=handles(), loc='lower center', bbox_to_anchor=(.53, .002),
        frameon=False, ncol=1, fontsize=7.2, handlelength=2.8, labelspacing=.35)
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    labels = [t for ax in axes for t in [ax.title, *ax.texts, *ax.get_xticklabels(), *ax.get_yticklabels()]]
    labels += list(fig.texts) + list(legend.get_texts())
    for artist in labels:
        if not artist.get_text():
            continue
        box = artist.get_window_extent(renderer)
        assert box.x0 >= -1 and box.y0 >= -1 and box.x1 <= fig.bbox.width + 1 and box.y1 <= fig.bbox.height + 1, artist.get_text()
    return fig


def main():
    curves, bands, summary, report = prepare_data()
    for ssp in (245, 126, 585):
        fig = assemble(ssp, curves, bands)
        stem = f'Figure2_SSP{ssp}_22C_word_review'
        fig.savefig(OUT / f'{stem}.png', dpi=260)
        fig.savefig(OUT / f'{stem}.svg')
        plt.close(fig)
    for letter, level in zip('acdef', range(5)):
        fig = plt.figure(figsize=(4.3, 4.45))
        ax = fig.add_axes([.16, .25, .77, .70])
        draw_curve(ax, 245, level, letter, curves, bands, standalone=True)
        fig.legend(handles=handles(), loc='lower center', bbox_to_anchor=(.54, .005),
            frameon=False, fontsize=6.8, ncol=1)
        fig.savefig(OUT / f'panels/panel_{letter}_SSP245.png', dpi=260)
        fig.savefig(OUT / f'panels/panel_{letter}_SSP245.svg')
        plt.close(fig)
    fig = plt.figure(figsize=(4.3, 4.45)); ax = fig.add_axes([.16, .25, .79, .70])
    draw_bars(ax, 245, 'b', curves)
    fig.legend(handles=handles(), loc='lower center', bbox_to_anchor=(.54, .005), frameon=False, fontsize=6.8)
    fig.savefig(OUT / 'panels/panel_b_SSP245.png', dpi=260)
    fig.savefig(OUT / 'panels/panel_b_SSP245.svg')
    plt.close(fig)
    report['rendered_text_within_canvas'] = True
    (B / 'audit/figure2_review_validation_20261112.json').write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print(summary.query('SSP == 245 and level == 0').to_string(index=False))


if __name__ == '__main__':
    main()
