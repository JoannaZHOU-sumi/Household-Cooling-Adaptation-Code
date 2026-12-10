# -*- coding: utf-8 -*-

#%% imports and paths
from pathlib import Path
import argparse
import hashlib
import json
import os
import sys

import numpy as np
import pandas as pd

SSPS = [126, 245, 585]
FOCUS = {'Yunnan', 'Guangdong', 'Shandong'}
FIGSIZE = (8.6, 8.8)
POINT_AREA = 110
D_BUBBLE_AREA_SCALE = 2.6
NAMES = {'InnerMongolia': 'Inner Mongolia'}


def size(delta):
    return D_BUBBLE_AREA_SCALE * (32 + 145 * np.clip(np.asarray(delta) / .8, 0, 1))


def main(root=None, output=None):
    root = Path(root) if root is not None else Path(__file__).resolve().parent.parent
    out = Path(output) if output is not None else root / 'figures/figure5'
    out.mkdir(parents=True, exist_ok=True)
    (out / 'panels').mkdir(exist_ok=True)
    (out / 'plot_data').mkdir(exist_ok=True)
    os.environ.setdefault('MPLCONFIGDIR', str(out / '.mpl_cache'))
    sys.path.insert(0, str(root / 'code'))
    sys.path.insert(0, str(root / 'code/vendor'))
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.ticker import FuncFormatter, PercentFormatter
    from figure4_original_plotting import REGION_COLORS, REGION_MAP

    source = root / 'results/M2/figure5_economics.csv'
    fit_source = root / 'results/M2/figure5_U_fit.csv'
    hashes = {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
              for p in [source, fit_source]}
    q = pd.read_csv(source).query('gamma == 1 and level == 0').copy().sort_values(['SSP', 'province_en'])
    assert len(q) == 84 and q.groupby('SSP').province_en.nunique().eq(28).all()
    assert q.variant.eq('M2').all()
    np.testing.assert_allclose(q.benefit_milUSD, q.A * q.VSL_dynamic_China_milUSD)
    np.testing.assert_allclose(q.COR, q.benefit_milUSD / q.delta_TSC_milUSD)
    np.testing.assert_allclose(q.COR_tech, q.benefit_milUSD / q.delta_TSC_milUSD_tech)
    assert q[['benefit_milUSD', 'delta_TSC_milUSD', 'delta_TSC_milUSD_tech']].gt(0).all().all()
    q['cost_bil'] = q.delta_TSC_milUSD / 1000
    q['tech_cost_bil'] = q.delta_TSC_milUSD_tech / 1000
    q['benefit_bil'] = q.benefit_milUSD / 1000
    t = q[q.SSP.eq(245)].copy()
    coeff = np.polyfit(t.P_2060_prov, np.log10(t.COR_tech), 2)
    oldfit = pd.read_csv(fit_source).query('gamma == 1').iloc[0]
    np.testing.assert_allclose(coeff, [oldfit.a, oldfit.b, oldfit.c], rtol=1e-10, atol=1e-8)

    plt.rcdefaults()
    plt.rcParams.update({
        'font.family': 'Arial', 'font.size': 11.5, 'axes.labelsize': 12,
        'axes.titlesize': 13, 'axes.linewidth': .8,
        'xtick.labelsize': 11, 'ytick.labelsize': 11,
        'svg.fonttype': 'none', 'axes.spines.top': False,
        'axes.spines.right': False, 'savefig.facecolor': 'white',
    })
    fig = plt.figure(figsize=FIGSIZE)
    left, right, gap = .10, .975, .035
    width = (right - left - 2 * gap) / 3
    axes, label_sets, scatters, summaries, bubble_boxes = [], [], [], [], []
    fmt = FuncFormatter(lambda value, _: f'{value:g}')

    def color(row):
        return REGION_COLORS[REGION_MAP[row.region]]

    def style(ax):
        ax.set_axisbelow(True)
        ax.grid(color='#DADDE0', lw=.55, ls=(0, (3, 3)), alpha=.8)
        ax.tick_params(length=3.2, width=.75)
        ax.minorticks_off()

    def make_labels(ax, data, xcol, ycol, all_names=False):
        texts = []
        anchors = {
            'Yunnan': (.740, 2.65), 'InnerMongolia': (.780, 3.15),
            'Heilongjiang': (.787, .88), 'Jilin': (.809, 1.62),
            'Gansu': (.814, .245), 'Guizhou': (.845, 2.65),
            'Ningxia': (.850, .60), 'Shanxi': (.861, 3.05),
            'Xinjiang': (.875, 1.13), 'Liaoning': (.881, 6.25),
            'Hebei': (.922, 6.2), 'Henan': (.897, 4.8),
            'Shaanxi': (.896, 3.55), 'Tianjin': (.902, 7.4),
            'Beijing': (.905, 11.3), 'Jiangsu': (.918, 12.2),
            'Shanghai': (.913, 26.4), 'Shandong': (.916, 14.0),
            'Anhui': (.912, 6.15), 'Sichuan': (.906, 3.75),
            'Hubei': (.923, 4.55), 'Hunan': (.926, 3.0),
            'Jiangxi': (.934, 4.15), 'Guangdong': (.940, 10.8),
            'Zhejiang': (.926, 7.5), 'Fujian': (.940, 8.0),
            'Guangxi': (.939, 2.5), 'Chongqing': (.914, 2.35),
        }
        for r in data.itertuples():
            if all_names or r.province_en in FOCUS or r.COR_tech < 1:
                target = (getattr(r, xcol), getattr(r, ycol))
                position = anchors[r.province_en] if all_names else target
                label = ax.text(
                    *position, NAMES.get(r.province_en, r.province_en),
                    fontsize=(12.2 if r.province_en in FOCUS else 11.5) if all_names else
                             (11 if r.province_en in FOCUS else 10.5),
                    fontweight='bold' if r.province_en in FOCUS else 'normal',
                    color='#303235', ha='center', va='center', zorder=8,
                )
                label._ncc_target = target
                texts.append(label)
        return texts

    def repel(ax, texts, x, y, iterations=1200, areas=POINT_AREA):
        # Position the labels using the outer edges of the markers.
        
        centers = ax.transData.transform(np.column_stack([x, y]))
        radii = np.sqrt(np.broadcast_to(areas, len(centers))) * fig.dpi / 144 + 1.5
        bubble_boxes.append([{'center_px': c.tolist(), 'radius_px': float(r)}
                             for c, r in zip(centers, radii)])
        targets = np.asarray([label._ncc_target for label in texts])
        target_px = ax.transData.transform(targets)
        renderer = fig.canvas.get_renderer()
        dims = np.array([[v.get_window_extent(renderer).width,
                          v.get_window_extent(renderer).height] for v in texts])
        preferred = ax.transData.transform(np.array([v.get_position() for v in texts]))
        bounds = ax.get_window_extent(renderer)
        gx, gy = np.meshgrid(np.linspace(bounds.x0 + 12, bounds.x1 - 12, 24),
                             np.linspace(bounds.y0 + 12, bounds.y1 - 12, 22))
        grid = np.column_stack([gx.ravel(), gy.ravel()])
        angles = np.linspace(0, 2 * np.pi, 24, endpoint=False)
        rings = np.concatenate([np.column_stack([np.cos(angles), np.sin(angles)]) * radius
                                for radius in [15, 23, 33, 45, 60, 80, 105, 135]])
        candidates, boxes, scores = [], [], []
        for i, label in enumerate(texts):
            positions = np.vstack([preferred[i], target_px[i] + rings, grid])
            half = dims[i] / 2 + 2
            bbox = np.column_stack([positions - half, positions + half])
            valid = ((bbox[:, 0] >= bounds.x0 + 1) & (bbox[:, 1] >= bounds.y0 + 1) &
                     (bbox[:, 2] <= bounds.x1 - 1) & (bbox[:, 3] <= bounds.y1 - 1))
            dx = np.maximum(np.maximum(bbox[:, None, 0] - centers[None, :, 0],
                                       centers[None, :, 0] - bbox[:, None, 2]), 0)
            dy = np.maximum(np.maximum(bbox[:, None, 1] - centers[None, :, 1],
                                       centers[None, :, 1] - bbox[:, None, 3]), 0)
            valid &= ((dx * dx + dy * dy) >= (radii[None, :] + 1) ** 2).all(axis=1)
            if ax is axes[-1] and len(texts) == 28:
                # Keep the scenario label and bubble legend clear.
                reserved = [bounds.x0, bounds.y1 - .32 * bounds.height,
                            bounds.x0 + .46 * bounds.width, bounds.y1]
                valid &= ~((bbox[:, 0] < reserved[2]) & (bbox[:, 2] > reserved[0]) &
                           (bbox[:, 1] < reserved[3]) & (bbox[:, 3] > reserved[1]))
            positions, bbox = positions[valid], bbox[valid]
            assert len(positions), label.get_text()
            cost = ((positions - target_px[i]) ** 2).sum(axis=1)
            is_focus = label.get_fontweight() == 'bold'
            cost += (.35 if is_focus else .12) * ((positions - preferred[i]) ** 2).sum(axis=1)
            if is_focus:
                cost *= 4
            candidates.append(positions); boxes.append(bbox); scores.append(cost)
        best = None
        rng = np.random.RandomState(20261123)
        focus_order = [i for name in ['Guangdong', 'Shandong', 'Yunnan']
                       for i, label in enumerate(texts) if label.get_text() == name]
        rest = [i for i in range(len(texts)) if i not in focus_order]
        for trial in range(16):
            if trial == 0:
                order = focus_order + sorted(rest, key=lambda i: len(candidates[i]))
            else:
                order = focus_order + list(rng.permutation(rest))
            chosen, occupied, score = {}, [], 0.
            for i in order:
                valid = np.ones(len(candidates[i]), dtype=bool)
                if occupied:
                    other = np.array(occupied)
                    b = boxes[i]
                    overlap = ((b[:, None, 0] < other[None, :, 2]) &
                               (b[:, None, 2] > other[None, :, 0]) &
                               (b[:, None, 1] < other[None, :, 3]) &
                               (b[:, None, 3] > other[None, :, 1]))
                    valid &= ~overlap.any(axis=1)
                if not valid.any():
                    break
                allowed = np.flatnonzero(valid)
                k = allowed[np.argmin(scores[i][allowed])]
                chosen[i] = k; occupied.append(boxes[i][k]); score += scores[i][k]
            if len(chosen) == len(texts) and (best is None or score < best[0]):
                best = (score, chosen)
        assert best is not None, 'Unable to place all province labels without overlaps'
        for i, label in enumerate(texts):
            k = best[1][i]
            position, box = candidates[i][k], boxes[i][k]
            label.set_position(ax.transData.inverted().transform(position))
            target = target_px[i]
            start = np.clip(target, box[:2], box[2:])
            vec = start - target
            distance = np.linalg.norm(vec)
            if distance > 4:
                own = np.argmin(np.linalg.norm(centers - target, axis=1))
                end = target + vec * min((radii[own] + .5) / distance, 1)
                if np.linalg.norm(end - start) > 2:
                    data_line = ax.transData.inverted().transform([start, end])
                    ax.plot(data_line[:, 0], data_line[:, 1], color='#8B9196',
                            lw=.45, alpha=.8, zorder=3)

    #%% a-c: same scenario coordinates, tightened common cost limits
    for j, s in enumerate(SSPS):
        ax = fig.add_axes([left + j * (width + gap), .645, width, .278])
        axes.append(ax)
        z = q[q.SSP.eq(s)].copy()
        ax.set_xscale('log'); ax.set_yscale('log')
        ax.set(xlim=(.2, 20), ylim=(.1, 200))
        xx = np.geomspace(.2, 20, 300)
        ax.fill_between(xx, xx, 200, color='#A7C9B5', alpha=.14, zorder=0)
        ax.fill_between(xx, .1, xx, color='#E4B8C2', alpha=.14, zorder=0)
        ax.plot(xx, xx, color='#6C7772', ls=(0, (4, 3)), lw=.95, zorder=1)
        for r in z.itertuples():
            point = ax.scatter(r.tech_cost_bil, r.benefit_bil, s=POINT_AREA, color=color(r),
                               edgecolor='white', linewidth=.65, zorder=4)
            scatters.append(point)
        assert len(ax.collections) == 2 + len(z)  # Two background fills and one point per province.
        ax.set_title(f'({chr(97+j)}) SSP{s}', loc='left', fontweight='bold', pad=9)
        ax.set_xticks([.2, 1, 5, 20]); ax.set_yticks([.1, 1, 10, 100])
        ax.xaxis.set_major_formatter(fmt); ax.yaxis.set_major_formatter(fmt)
        if j:
            ax.tick_params(axis='y', labelleft=False)
        style(ax)
        texts = make_labels(ax, z, 'tech_cost_bil', 'benefit_bil')
        fig.canvas.draw()
        repel(ax, texts, z.tech_cost_bil, z.benefit_bil)
        label_sets.append(texts)
        summaries.append(dict(SSP=s, n_provinces=28, COR_above1=int(z.COR.gt(1).sum()),
                              COR_tech_above1=int(z.COR_tech.gt(1).sum()),
                              sum_avoided_deaths=float(z.A.sum()),
                              sum_benefit_billionUSD=float(z.benefit_bil.sum())))

    fig.text(.023, .784, 'Avoided-mortality benefit (billion 2020 USD)', rotation=90,
             ha='center', va='center', fontsize=12)
    fig.text((left + right) / 2, .594, 'Additional direct cost (billion 2020 USD)',
             ha='center', va='center', fontsize=12)

    
    ax = fig.add_axes([left, .12, right - left, .355])
    axes.append(ax)
    ax.set_yscale('log'); ax.set(xlim=(.72, .955), ylim=(.18, 33))
    ax.axhline(1, color='#7D8783', ls=(0, (3, 3)), lw=1)
    for region in REGION_MAP:
        z = t[t.region.eq(region)]
        sc = ax.scatter(z.P_2060_prov, z.COR_tech, s=size(z.P_diff),
                        c=REGION_COLORS[REGION_MAP[region]], edgecolors='white', linewidths=.8, zorder=4)
        scatters.append(sc)
    xp = np.linspace(t.P_2060_prov.min(), t.P_2060_prov.max(), 200)
    curve = 10 ** np.polyval(coeff, xp)
    ax.plot(xp, curve, color='#7A7F84', ls=(0, (4, 3)), lw=1.15, zorder=2)
    ax.text(.7215, 1.10, 'COR = 1', fontsize=10.5, color='#6B7470')
    ax.set_xticks([.75, .80, .85, .90, .95])
    ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.set_yticks([.2, 1, 5, 20]); ax.yaxis.set_major_formatter(fmt)
    ax.set_xlabel('Projected AC penetration in 2060', labelpad=8)
    ax.set_ylabel('Cost-offset ratio', labelpad=7)
    ax.set_title('(d) AC coverage and cost offset', loc='left', fontweight='bold', pad=13)
    ax.text(.012, .965, 'SSP245 with improved efficiency', transform=ax.transAxes,
            va='top', fontsize=10.5, color='#606B72')
    style(ax)
    texts = make_labels(ax, t, 'P_2060_prov', 'COR_tech', all_names=True)
    fig.canvas.draw()
    repel(ax, texts, t.P_2060_prov, t.COR_tech, iterations=1800, areas=size(t.P_diff))
    label_sets.append(texts)

    #%% compact legends use the blank upper-left part of d and horizontal bands
    size_handles = [Line2D([], [], marker='o', ls='', color='#73838D', alpha=.7,
                           markersize=np.sqrt(size(delta)), label=f'{delta*100:.0f} pp')
                    for delta in [.2, .5, .8]]
    ax.legend(handles=size_handles, title='AC penetration growth', loc='upper left',
              bbox_to_anchor=(.004, .875), ncol=3, frameon=False, fontsize=10,
              title_fontsize=10.5, handletextpad=.5, columnspacing=1.15,
              borderpad=.2, labelspacing=.8)
    region_handles = [Line2D([], [], marker='o', ls='', markersize=8.5, color=c,
                             label=name.replace(' China', ''))
                      for name, c in REGION_COLORS.items()]
    fig.legend(handles=region_handles, loc='upper center', bbox_to_anchor=(.535, .997),
               ncol=7, frameon=False, fontsize=10.5, handlelength=.8,
               handletextpad=.4, columnspacing=.9, borderpad=.1)
    parity = Line2D([], [], ls=(0, (4, 3)), color='#6C7772', lw=.95, label='Benefit = cost')
    fig.legend(handles=[parity], loc='center', bbox_to_anchor=(.535, .548),
               frameon=False, fontsize=10.5)
    
    for basename in ['Figure5_M2_current', 'Figure5_M2_Word_compact']:
        for ext in ['png', 'svg']:
            fig.savefig(out / f'{basename}.{ext}', dpi=400)
    from PIL import Image
    with Image.open(out / 'Figure5_M2_current.png') as full:
        word_width_inches = (11906 - 1800 - 1800) / 1440
        preview_width = round(word_width_inches * 150)
        preview = full.resize((preview_width, round(full.height * preview_width / full.width)), Image.Resampling.LANCZOS)
        preview.save(out / 'Word_width_preview.png', dpi=(150, 150))
    fig.canvas.draw(); renderer = fig.canvas.get_renderer()
    label_boxes = []
    for j, group in enumerate(label_sets):
        for label in group:
            box = label.get_window_extent(renderer)
            label_boxes.append({'panel': chr(97+j), 'label': label.get_text(),
                                'font_pt': label.get_fontsize(),
                                'bbox_px': list(box.extents)})
    canvas_box = fig.bbox
    clipped = [item for item in label_boxes if
               item['bbox_px'][0] < canvas_box.x0 or item['bbox_px'][1] < canvas_box.y0 or
               item['bbox_px'][2] > canvas_box.x1 or item['bbox_px'][3] > canvas_box.y1]
    assert not clipped, clipped
    for j, axis in enumerate(axes):
        box = axis.get_tightbbox(renderer).transformed(fig.dpi_scale_trans.inverted()).expanded(1.025, 1.04)
        for ext in ['png', 'svg']:
            fig.savefig(out / 'panels' / f'panel_{chr(97+j)}.{ext}', dpi=400, bbox_inches=box)
    q.to_csv(out / 'plot_data/Figure5_current_M2_provinces.csv', index=False, encoding='utf-8-sig')
    t.to_csv(out / 'plot_data/Figure5_d_coverage_COR.csv', index=False, encoding='utf-8-sig')
    pd.DataFrame(summaries).to_csv(out / 'plot_data/Figure5_COR_counts.csv', index=False)
    pd.DataFrame({'P_2060': xp, 'COR_fitted': curve}).to_csv(out / 'plot_data/Figure5_d_fitted_curve.csv', index=False)
    assert hashes == {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                       for p in [source, fit_source]}
    report = dict(passed=True, date='2026-11-29', equipment_efficiency='improved', filled_points_per_upper_panel=28, variant='M2', gamma=1,
                  n_provinces=28, n_source_rows=84, n_panels=4, source_sha256=hashes,
                  inputs_unchanged=True, coefficients_reproduced=coeff.tolist(), counts=summaries,
                  figure_size_inches=list(FIGSIZE), old_figure_size_inches=[16.6, 10.8],
                  upper_panel_point_area_pt2=POINT_AREA, old_point_area_pt2=86,
                  d_bubble_area_scale=D_BUBBLE_AREA_SCALE, old_d_bubble_area_scale=1.8,
                  uses_improved_costs_and_original_region_colors=True,
                  all_28_provinces_labelled_in_d=True, labels_clipped=[], label_boxes=label_boxes,
                  bubble_boxes=bubble_boxes, word_text_width_inches=word_width_inches,
                  upper_cost_axis_limits_billion_USD=[.2, 20],
                  top_panels_common_axis_titles=True, right_legend_column_removed=True,
                  d_size_legend_matches_plot=True, main_png_dpi=400,
                  cost_definition='Delta TSC=(annualized capital + electricity expenditure)2060-(annualized capital + electricity expenditure)2014')
    (out / 'verification_improved_efficiency.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    plt.close(fig)
    print(json.dumps({'passed': True, 'output': str(out), 'figsize': FIGSIZE, 'counts': summaries}, ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, default=None)
    parser.add_argument('--output', type=Path, default=None)
    args = parser.parse_args()
    main(args.root, args.output)
