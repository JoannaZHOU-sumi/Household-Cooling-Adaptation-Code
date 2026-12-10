# -*- coding: utf-8 -*-
"""Figure 1. Graded heat-related mortality and AC protection above 26°C.

Run the file or individual #%% cells in Spyder.
The script exports the full figure, individual panels and plotting data.
"""

#%% configuration: for main results, heat mortality with different level risk
from pathlib import Path
import json
import os
import numpy as np
import pandas as pd
import geopandas as gpd
import matplotlib
if __name__ == '__main__':
    matplotlib.use('Agg')
import matplotlib.pyplot as plt
from shapely.geometry import LineString, Point
from matplotlib import colors, ticker
from matplotlib.patches import Patch
from matplotlib.lines import Line2D
from figure_map_palette_v4 import STRICT_COLORS,STRICT_CMAP,BENEFIT_BOUNDS,BENEFIT_NORM

HERE = Path(__file__).resolve().parent
BUNDLE = HERE.parent
PROJECT = BUNDLE
RESULTS = BUNDLE/'results'
INPUTS = BUNDLE/'inputs'
OUTPUT = BUNDLE/'figures/figure1'
OUTPUT.mkdir(parents=True, exist_ok=True)
(OUTPUT / 'panels').mkdir(exist_ok=True)
(OUTPUT / 'plot_data').mkdir(exist_ok=True)

# AC strictly when temp larger than 26 degree.
SSPS = (126, 245, 585)
GAMMAS = np.array([.35, .5, .65, .8, 1.])
# Four heat-risk grades, each with its own fill.
LEVEL_COLORS = ['#F7DED2', '#EDBAA5', '#D79179', '#B66C5D']
from heat_risk_labels import HEAT_RISK_LABELS
SSP_COLORS = {126: '#527F99', 245: '#668A6C', 585: '#BA8753'}
# Muted rose/sage bins, with finer percentage cuts from 60% to 100%.
MAP_ANCHORS = STRICT_COLORS
MAP_CMAP = STRICT_CMAP
MAP_NORM = BENEFIT_NORM  # 20-point bins below 60%; 10-point bins from 60% to 100%
# Province identity colors: reused in panel h and the corresponding province names.
# SSP colors identify the climate scenario.
HIGHLIGHT_COLORS = {'Yunnan':'#A75D4C', 'Guangxi':'#B08C47', 'Gansu':'#83719C', 'Guangdong':'#6F9872'}
HIGHLIGHT_MARKERS = {'Yunnan':'o', 'Gansu':'s', 'Guangxi':'D', 'Fujian':'^', 'Guangdong':'v'}
YUNNAN_COLOR = HIGHLIGHT_COLORS['Yunnan']
PROVINCE_NAMES = {
    'InnerMongolia': 'Inner Mongolia', 'Heilongjiang': 'Heilongjiang',
}
ABBREVIATIONS = dict(zip(
    ['Beijing','Tianjin','Hebei','Shanxi','InnerMongolia','Liaoning','Jilin',
     'Heilongjiang','Shanghai','Jiangsu','Zhejiang','Anhui','Fujian','Jiangxi',
     'Shandong','Henan','Hubei','Hunan','Guangdong','Guangxi','Chongqing',
     'Sichuan','Guizhou','Yunnan','Shaanxi','Gansu','Ningxia','Xinjiang'],
    ['BJ','TJ','HE','SX','NM','LN','JL','HL','SH','JS','ZJ','AH','FJ','JX',
     'SD','HA','HB','HN','GD','GX','CQ','SC','GZ','YN','SN','GS','NX','XJ']))

# Each row is ordered by its own mean residual deaths, descending.
# Set to 'SSP585' to use the same order in all three rows.
PROVINCE_ORDER = 'each_scenario'
SAVE_INDIVIDUAL_PANELS = True
DPI = 260
plt.rcParams.update({
    'font.family': 'Arial', 'font.size': 8, 'axes.titlesize': 9,
    'axes.labelsize': 8, 'xtick.labelsize': 6.6, 'ytick.labelsize': 7,
    'axes.linewidth': .65, 'svg.fonttype': 'none', 'savefig.facecolor': 'white',
    'hatch.linewidth': .55,
})


#%% read existing county point estimates and protection-effectiveness sensitivity
county = pd.read_csv(RESULTS / 'M2/figure1_county.csv.gz')
county_main = county[county.gamma.eq(1) & county.level.eq(0)].copy()
province = pd.read_csv(RESULTS / 'M2/figure1_province.csv')
national = pd.read_csv(RESULTS / 'M2/figure1_national.csv')
prepared = pd.read_csv(RESULTS / 'inputs/prepared_counties.csv')
existing_models = pd.read_csv(RESULTS / 'M2/model_province.csv')
national_model=existing_models.groupby(['SSP','GCM'])[['D','A']].sum()
national_model['F_model']=national_model.A/national_model.D
national_model_SD_pp=national_model.F_model.groupby('SSP').std(ddof=1)*100
models = sorted(existing_models.GCM.unique())
assert len(models) == 21
assert not {'TaiESM1', 'multi-model-mean'}.intersection(models)
assert county_main.groupby('SSP').mcode.nunique().eq(2456).all()
assert county_main.groupby('SSP').province_en.nunique().eq(28).all()
assert not county_main.duplicated(['SSP', 'mcode']).any()
risks = pd.read_excel(INPUTS / 'Heat_Health_Warning.xlsx', sheet_name=1).iloc[0]
ER = np.array([risks[f'level{j}_pi'] / 100 for j in range(1, 5)])


#%% Sum county deaths within each GCM before calculating the SD
model_rows = []
for ssp in SSPS:
    base = prepared[prepared.SSP.eq(ssp)].set_index('mcode').sort_index()
    factor = (base.P_2060 - base.P_2014) / (1 - base.P_2014)
    for model in models:
        days = pd.read_csv(RESULTS / 'exposure' / f'SSP{ssp}_{model}.csv.gz')
        days = days[days.season.eq('JunSep')].set_index('mcode').reindex(base.index)
        assert days.index.is_unique and days.notna().all().all()
        for j in range(1, 5):
            d = base.daily_deaths * ER[j-1] * days[f'level{j}_days']
            a = base.daily_deaths * ER[j-1] * days[f'level{j}_hot_days'] * factor
            z = pd.DataFrame({'province_en': base.province_en,
                              'D': d, 'A': a, 'R': d-a})
            z = z.groupby('province_en', as_index=False)[['D', 'A', 'R']].sum()
            z['SSP'], z['GCM'], z['level'] = ssp, model, j
            model_rows.append(z)
model_grade = pd.concat(model_rows, ignore_index=True)
model_total = model_grade.groupby(['SSP', 'GCM', 'province_en'], as_index=False)[
    ['D', 'A', 'R']].sum()

# Sample SD of model-level estimates across the 21 GCMs (ddof=1).
def ensemble_summary(frame, group):
    return frame.groupby(group).agg(
        D_mean=('D', 'mean'), D_sd=('D', 'std'),
        A_mean=('A', 'mean'), A_sd=('A', 'std'),
        R_mean=('R', 'mean'), R_sd=('R', 'std'), n_GCM=('GCM', 'nunique')).reset_index()

grade_summary = ensemble_summary(model_grade, ['SSP', 'province_en', 'level'])
total_summary = ensemble_summary(model_total, ['SSP', 'province_en'])


reference = province[province.gamma.eq(1) & province.level.eq(0)]
validation = total_summary.merge(reference[['SSP','province_en','D','A','R']],
    on=['SSP','province_en'], validate='one_to_one')
for name in ['D', 'A', 'R']:
    np.testing.assert_allclose(validation[name+'_mean'], validation[name],
        rtol=1e-11, atol=1e-8)
reference_grade = province[province.gamma.eq(1) & province.level.gt(0)]
vg = grade_summary.merge(reference_grade[['SSP','province_en','level','D','A','R']],
    on=['SSP','province_en','level'], validate='one_to_one')
for name in ['D', 'A', 'R']:
    np.testing.assert_allclose(vg[name+'_mean'], vg[name], rtol=1e-11, atol=1e-8)
comparison = model_total.merge(existing_models[['SSP','GCM','province_en','D','A','R']]
    if 'province_en' in existing_models else existing_models.merge(
        prepared[['Province','province_en']].drop_duplicates(), on='Province')
        [['SSP','GCM','province_en','D','A','R']],
    on=['SSP','GCM','province_en'], suffixes=('_new','_existing'), validate='one_to_one')
for name in ['D','A','R']:
    np.testing.assert_allclose(comparison[name+'_new'], comparison[name+'_existing'],
        rtol=1e-11, atol=1e-8)

model_grade.to_csv(OUTPUT / 'plot_data/province_GCM_four_levels.csv', index=False,
                   encoding='utf-8-sig')
model_total.to_csv(OUTPUT / 'plot_data/province_GCM_totals.csv', index=False,
                   encoding='utf-8-sig')
grade_summary.to_csv(OUTPUT / 'plot_data/province_grade_mean_SD.csv', index=False,
                     encoding='utf-8-sig')
total_summary.to_csv(OUTPUT / 'plot_data/province_total_mean_SD.csv', index=False,
                     encoding='utf-8-sig')
county_main.to_csv(OUTPUT / 'plot_data/county_map_values.csv', index=False,
                    encoding='utf-8-sig')
national[national.level.eq(0)].to_csv(OUTPUT / 'plot_data/panel_g_sensitivity.csv',
                    index=False, encoding='utf-8-sig')
province[province.SSP.eq(585) & province.level.eq(0)].to_csv(
    OUTPUT / 'plot_data/panel_h_rank_sensitivity.csv', index=False, encoding='utf-8-sig')
pd.DataFrame([{'abbreviation': v, 'province_en': k,
               'label': PROVINCE_NAMES.get(k, k)} for k,v in ABBREVIATIONS.items()]
    ).to_csv(OUTPUT / 'plot_data/province_abbreviations.csv', index=False,
             encoding='utf-8-sig')



county_geo = gpd.read_file(PROJECT / 'maps/china_county/中国_县.geojson')
county_geo = county_geo[county_geo.gb.notna() & county_geo.geom_type.isin(['Polygon','MultiPolygon'])].copy()
county_geo['mcode'] = pd.to_numeric(county_geo.gb, errors='raise').astype(int)-156000000
assert county_geo.mcode.is_unique
province_geo = gpd.read_file(PROJECT / 'maps/中国_省.geojson')
projection = '+proj=lcc +lat_1=25 +lat_2=47 +lat_0=35 +lon_0=105 +datum=WGS84 +units=m +no_defs'
county_geo = county_geo.to_crs(projection)
province_poly = province_geo[province_geo.geom_type.isin(['Polygon','MultiPolygon'])]
province_lines = province_geo[province_geo.geom_type.isin(['LineString','MultiLineString'])]
province_projected = province_poly.to_crs(projection)
point_geo = gpd.GeoDataFrame(county_main.copy(),
    geometry=gpd.points_from_xy(county_main.longitude, county_main.latitude), crs=4326
    ).to_crs(projection)
# Plot nine counties as points using their county coordinates.

fallback = point_geo[~point_geo.mcode.isin(county_geo.mcode)].copy()
fallback.drop(columns='geometry').to_csv(OUTPUT/'plot_data/map_point_fallbacks.csv',
    index=False, encoding='utf-8-sig')
# Densify the map frame before projection to follow its curved southern edge.
west,east,south,north = 73.,136.,15.,55.
xs,ys=np.linspace(west,east,300),np.linspace(south,north,300)
frame=np.vstack([np.c_[xs,np.full_like(xs,south)],
                 np.c_[np.full_like(ys,east),ys],
                 np.c_[xs[::-1],np.full_like(xs,north)],
                 np.c_[np.full_like(ys,west),ys[::-1]]])
extent_geo = gpd.GeoSeries([LineString(frame)], crs=4326).to_crs(projection)
x0, y0, x1, y1 = extent_geo.total_bounds
hainan_main = gpd.GeoSeries([Point(109.7,19.1)],crs=4326).to_crs(projection).iloc[0]
assert x0 < hainan_main.x < x1 and y0 < hainan_main.y < y1
hainan_province = province_poly[province_poly.gb.astype(str).str.contains('460000')].geometry.iloc[0]
hainan_island = max(hainan_province.geoms, key=lambda p:p.area)
hainan_bounds = gpd.GeoSeries([hainan_island],crs=province_poly.crs).to_crs(projection).total_bounds
assert x0 <= hainan_bounds[0] < hainan_bounds[2] <= x1
assert y0 <= hainan_bounds[1] < hainan_bounds[3] <= y1


#%% drawing functions; called by the independent-panel cells and assembled figure
def style_axis(ax):
    ax.spines[['top','right']].set_visible(False)
    ax.spines[['left','bottom']].set_color('#666666')
    ax.tick_params(length=2.5, color='#777777', pad=2)


def label_panel(ax, letter, title):
    ax.text(0, 1.035, letter, transform=ax.transAxes, weight='bold',
            fontsize=11, va='bottom', ha='left')
    ax.text(.055, 1.04, title, transform=ax.transAxes, weight='bold',
            fontsize=8.7, va='bottom', ha='left', color='black')


def draw_county_map(fig, ax, ssp, letter, add_colorbar=False):
    data = county_main[county_main.SSP.eq(ssp)]
    g = county_geo.merge(data[['mcode','F']], on='mcode', how='left', validate='one_to_one')
    province_projected.plot(ax=ax, facecolor='#EAEAEA', edgecolor='none')
    g[g.F.notna()].plot(ax=ax, column='F', cmap=MAP_CMAP, norm=MAP_NORM,
        linewidth=0, edgecolor='none')
    province_projected.boundary.plot(ax=ax, linewidth=.35, color='#666666')
    f = fallback[fallback.SSP.eq(ssp) & fallback.F.notna()]
    if len(f):
        f.plot(ax=ax, column='F', cmap=MAP_CMAP, norm=MAP_NORM, markersize=3,
            marker='o', edgecolor='#454545', linewidth=.2)
    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)
    ax.set_aspect('equal')
    ax.set_axis_off()
    label_panel(ax, letter, f'SSP{ssp} | Heat-related mortality protection rate')
    nat = national[(national.SSP.eq(ssp)) & national.gamma.eq(1) & national.level.eq(0)].iloc[0]
    ax.text(.01, .05, f'National protection rate: {nat.F:.1%}', transform=ax.transAxes,
            fontsize=7.4, weight='bold')
    
    ax.text(.08,.93,'N',transform=ax.transAxes,ha='center',fontsize=7.5,weight='bold')
    ax.annotate('', xy=(.08,.92), xytext=(.08,.81), xycoords='axes fraction',
        textcoords='axes fraction', ha='center',
        arrowprops={'arrowstyle':'-|>','lw':1,'color':'#333333'})
    inset = ax.inset_axes([.79, .025, .18, .245])
    province_poly.plot(ax=inset, facecolor='#F5F5F5', edgecolor='#777777', linewidth=.25)
    province_lines.plot(ax=inset, color='#555555', linewidth=.5)
    inset.set(xlim=(105,125), ylim=(3,25), xticks=[], yticks=[])
    inset.set_aspect('equal')
    for sp in inset.spines.values():
        sp.set_linewidth(.5)
        sp.set_color('#555555')
    if add_colorbar:
        cax = ax.inset_axes([.055, -.09, .70, .045])
        cb = fig.colorbar(plt.cm.ScalarMappable(norm=MAP_NORM, cmap=MAP_CMAP),
            cax=cax, orientation='horizontal', ticks=BENEFIT_BOUNDS,spacing='uniform')
        cb.ax.xaxis.set_major_formatter(ticker.PercentFormatter(1, decimals=0))
        cb.ax.tick_params(labelsize=6.5, length=2, pad=1)
        cb.set_label('Heat-related mortality protection rate (%)', fontsize=7, labelpad=2)
        ax.text(.875, -.055, 'No estimate', transform=ax.transAxes, fontsize=6.4,
                color='#666666', va='top')
        ax.add_patch(plt.Rectangle((.835,-.085), .025, .032, color='#EAEAEA',
            transform=ax.transAxes, clip_on=False, linewidth=0))


def province_order(ssp):
    target = ssp if PROVINCE_ORDER == 'each_scenario' else 585
    return total_summary[total_summary.SSP.eq(target)].sort_values(
        ['R_mean','province_en'], ascending=[False,True]).province_en.tolist()


def total_error_limits():
    return (float((total_summary.R_mean+total_summary.R_sd).max())/1000*1.14,
            float((total_summary.A_mean+total_summary.A_sd).max())/1000*1.10)


def draw_province_bars(ax, ssp, letter, full_names=True, orientation='diverging'):
    order = province_order(ssp)
    g = grade_summary[grade_summary.SSP.eq(ssp)]
    t = total_summary[total_summary.SSP.eq(ssp)].set_index('province_en').loc[order]
    x = np.arange(len(order))
    residual_base = np.zeros(len(order))
    avoided_base = np.zeros(len(order))
    if orientation == 'positive':
        
        for j, color in enumerate(LEVEL_COLORS, 1):
            v = g[g.level.eq(j)].set_index('province_en').loc[order]
            ax.bar(x, v.A_mean/1000, bottom=avoided_base, color=color, width=.76,
                edgecolor='#555555', linewidth=.20, hatch='////', zorder=2)
            avoided_base += v.A_mean.to_numpy()/1000
        residual_base = avoided_base.copy()
        for j, color in enumerate(LEVEL_COLORS, 1):
            v = g[g.level.eq(j)].set_index('province_en').loc[order]
            ax.bar(x, v.R_mean/1000, bottom=residual_base, color=color, width=.76,
                edgecolor='white', linewidth=.22, zorder=2)
            residual_base += v.R_mean.to_numpy()/1000
        # The upper error bar shows the SD of reference deaths (D).
        ax.errorbar(x, t.D_mean/1000, yerr=t.D_sd/1000, fmt='none',
            ecolor='#252525', elinewidth=.65, capsize=1.3, capthick=.65, zorder=5)
        ax.plot(x, t.A_mean/1000, 'o', color='#333333', ms=1.5, zorder=6)
        ax.set_ylim(0, float((total_summary.D_mean+total_summary.D_sd).max())/1000*1.10)
        ax.text(.99,.96,'Top whisker: total reference deaths, mean ± SD',
            transform=ax.transAxes, va='top', ha='right', fontsize=6.6, color='#555555')
        ax.set_ylabel('Deaths (thousands)')
    else:
        # Both components have the same zero baseline, making two SDs interpretable.
        for j, color in enumerate(LEVEL_COLORS, 1):
            v = g[g.level.eq(j)].set_index('province_en').loc[order]
            ax.bar(x, v.R_mean/1000, bottom=residual_base, color=color, width=.76,
                edgecolor='white', linewidth=.22, zorder=2)
            ax.bar(x, -v.A_mean/1000, bottom=-avoided_base, color=color, width=.76,
                edgecolor='#555555', linewidth=.20, hatch='////', zorder=2)
            residual_base += v.R_mean.to_numpy()/1000
            avoided_base += v.A_mean.to_numpy()/1000
        # Offset the two series slightly: an SD may cross zero for low-burden provinces.
        ax.errorbar(x-.055, t.R_mean/1000, yerr=t.R_sd/1000, fmt='none',
            ecolor='#202020', elinewidth=.65, capsize=1.15, capthick=.65, zorder=5)
        ax.errorbar(x+.055, -t.A_mean/1000, yerr=t.A_sd/1000, fmt='none',
            ecolor='#202020', elinewidth=.65, capsize=1.15, capthick=.65, zorder=5)
        positive, negative = total_error_limits()
        ax.set_ylim(-negative, positive)
        ax.yaxis.set_major_formatter(ticker.FuncFormatter(lambda v,p: f'{abs(v):g}'))
        ax.text(.99,.97,'Remaining', transform=ax.transAxes, ha='right', va='top',
            fontsize=7, color='#444444', bbox={'facecolor':'white','alpha':.85,'edgecolor':'none','pad':1})
        ax.text(.99,.03,'Avoided', transform=ax.transAxes, ha='right', va='bottom',
            fontsize=7, color='#444444', bbox={'facecolor':'white','alpha':.85,'edgecolor':'none','pad':1})
        ax.set_ylabel('Deaths (thousands)')
    ax.axhline(0, color='#444444', linewidth=.7, zorder=4)
    ax.set_xlim(-.65, len(order)-.35)
    labels = [PROVINCE_NAMES.get(p,p) if full_names else ABBREVIATIONS[p] for p in order]
    ax.set_xticks(x, labels, rotation=90,
        ha='center', va='top', rotation_mode='default')
    for p, label in zip(order, ax.get_xticklabels()):
        if p in HIGHLIGHT_COLORS:
            label.set_color(HIGHLIGHT_COLORS[p])
            label.set_fontweight('bold')
    ax.tick_params(axis='x', length=0, labelsize=7.4)
    ax.set_axisbelow(True)
    ax.yaxis.grid(True, color='#E8E8E8', linewidth=.45)
    style_axis(ax)
    label_panel(ax, letter, f'SSP{ssp} | Provincial mortality by heat level')


def add_bar_legend(fig, y=.958):
    handles = [Patch(facecolor=c, edgecolor='none', label=HEAT_RISK_LABELS[j])
               for j,c in enumerate(LEVEL_COLORS,1)]
    other = [Patch(facecolor='white', edgecolor='#555555', hatch='////',
                       linewidth=.4, label='Avoided deaths'),
                Line2D([0],[0], color='#222222', marker='|', markersize=7,
                       linewidth=.7, label='Mean ± 1 SD (21 GCMs)')]
    fig.legend(handles=handles, loc='center', bbox_to_anchor=(.760,y+.007),
               ncol=4, frameon=False, fontsize=7.0, handlelength=1.3,
               columnspacing=1.2, labelspacing=.45)
    fig.legend(handles=other, loc='center', bbox_to_anchor=(.760,y-.007),
               ncol=2, frameon=False, fontsize=7.0, handlelength=1.3,
               columnspacing=1.2, labelspacing=.45)


def draw_sensitivity(ax, letter='g'):
    ax.axvspan(35,80, facecolor='#F0F1F2', zorder=0)
    for ssp in SSPS:
        q = national[national.SSP.eq(ssp) & national.level.eq(0)].sort_values('gamma')
        x, y = q.gamma.to_numpy()*100, q.F.to_numpy()*100
        color = SSP_COLORS[ssp]
        ax.plot(x[:-1],y[:-1],'-o',color=color,lw=1.25,ms=3,label=f'SSP{ssp}')
        ax.plot(x[-2:],y[-2:],'--',color=color,lw=1.1)
        ax.plot(x[-1],y[-1],'o',mec=color,mfc='white',ms=3.8,mew=1)
    ax.set(xlim=(32,103), ylim=(0,80), xticks=GAMMAS*100,
           xlabel='Assumed AC protection effectiveness (%)', ylabel='Heat-related mortality\nprotection rate (%)')
    ax.text(.32,.04,'35–80% effectiveness sensitivity',transform=ax.transAxes,
            ha='center',fontsize=6.7,color='#666666')
    ax.legend(frameon=False,fontsize=7,loc='upper left',handlelength=2,
              labelspacing=.4)
    ax.grid(axis='y',color='#E8E8E8',linewidth=.45)
    ax.set_axisbelow(True)
    style_axis(ax)
    label_panel(ax,letter,'Sensitivity to AC protection effectiveness')


def draw_ranks(ax, letter='h', highlight_colors=None):
    p = province[province.SSP.eq(585) & province.level.eq(0)].copy()
    
    p['computed_rank'] = p.groupby('gamma').R_per100k.rank(ascending=False,method='min')
    np.testing.assert_allclose(p.computed_rank, p.R_per100k_rank)
    highlights = HIGHLIGHT_COLORS if highlight_colors is None else highlight_colors
    for name in p.province_en.unique():
        v = p[p.province_en.eq(name)].sort_values('gamma')
        special = name in highlights
        ax.plot(v.gamma*100,v.computed_rank,linestyle='-',
            marker=HIGHLIGHT_MARKERS.get(name,'o'),color=highlights.get(name,'#AAAAAA'),
            alpha=1 if special else .42,lw=1.35 if special else .55,
            ms=2.6 if special else 1.5,zorder=4 if special else 2)
    # Adjust endpoint labels vertically.
    ys = {name:float(p[p.province_en.eq(name)&p.gamma.eq(1)].computed_rank.iloc[0])
          for name in highlights}
    targets = {}
    last = -100
    for name in sorted(ys,key=ys.get):
        targets[name] = max(ys[name],last+1.6)
        last=targets[name]
    for name,color in highlights.items():
        ax.text(98,targets[name],PROVINCE_NAMES.get(name,name),fontsize=7.0,
            color=color,weight='bold' if name=='Yunnan' else 'normal',
            va='center',ha='right',zorder=6,
            bbox={'facecolor':'white','edgecolor':'none','alpha':.86,'pad':.5})
    ax.set(xlim=(32,101.5),ylim=(28.7,.2),xticks=GAMMAS*100,
           yticks=[1,5,10,15,20,25,28],
           xlabel='Assumed AC protection effectiveness (%)',
           ylabel='Rank in residual deaths\nper 100,000')
    ax.grid(axis='y',color='#E8E8E8',linewidth=.45)
    style_axis(ax)
    label_panel(ax,letter,'SSP585 | Sensitivity of residual-mortality ranking')



def assemble_figure(save=True):
    fig = plt.figure(figsize=(8.6,11.0),facecolor='white')
    
    map_positions = [[.015,.713,.490,.215],[.015,.471,.490,.215],[.015,.229,.490,.215]]
    bar_positions = [[.545,.783,.430,.145],[.545,.541,.430,.145],[.545,.299,.430,.145]]
    fig.text(.025,.993,'Heat-related mortality and protection through AC adoption in 2060',
             fontsize=13,weight='bold',ha='left',va='top')
    add_bar_legend(fig,y=.960)
    for i,ssp in enumerate(SSPS):
        ma = fig.add_axes(map_positions[i])
        draw_county_map(fig,ma,ssp,'ace'[i],add_colorbar=i==2)
        ba = fig.add_axes(bar_positions[i])
        draw_province_bars(ba,ssp,'bdf'[i])
    ga=fig.add_axes([.082,.035,.405,.125])
    ha=fig.add_axes([.565,.035,.410,.125])
    draw_sensitivity(ga)
    draw_ranks(ha)
    if save:
        fig.savefig(OUTPUT/'Figure1_M2_22C_revised.png',dpi=DPI)
        fig.savefig(OUTPUT/'Figure1_M2_22C_revised.svg')
        plt.close(fig)
    return fig



def save_map_panel(ssp,letter):
    fig=plt.figure(figsize=(5.8,4.9))
    ax=fig.add_axes([.025,.18,.95,.71])
    draw_county_map(fig,ax,ssp,letter,add_colorbar=True)
    fig.savefig(OUTPUT/f'panels/panel_{letter}_SSP{ssp}_protection_map.png',dpi=DPI)
    fig.savefig(OUTPUT/f'panels/panel_{letter}_SSP{ssp}_protection_map.svg')
    plt.close(fig)


#%% independent panels b/d/f: graded residual/avoided deaths, mean ± model SD
def save_bar_panel(ssp,letter,orientation='diverging'):
    fig=plt.figure(figsize=(6.0,3.8))
    ax=fig.add_axes([.10,.25,.870,.53])
    draw_province_bars(ax,ssp,letter,full_names=True,orientation=orientation)
    handles=[Patch(facecolor=c,edgecolor='none',label=HEAT_RISK_LABELS[j])
             for j,c in enumerate(LEVEL_COLORS,1)]
    handles += [Patch(facecolor='white',edgecolor='#555555',hatch='////',label='Avoided'),
        Line2D([0],[0],color='#222222',lw=.7,label='Mean ± SD (21 GCMs)')]
    fig.legend(handles=handles,loc='upper center',bbox_to_anchor=(.53,.98),
        ncol=3,frameon=False,fontsize=8,handlelength=1.4,columnspacing=1.2)
    suffix='' if orientation=='diverging' else '_positive_stacks_alternative'
    fig.savefig(OUTPUT/f'panels/panel_{letter}_SSP{ssp}_deaths{suffix}.png',dpi=DPI)
    fig.savefig(OUTPUT/f'panels/panel_{letter}_SSP{ssp}_deaths{suffix}.svg')
    plt.close(fig)



def save_sensitivity_panels():
    for letter,draw in [('g',draw_sensitivity),('h',draw_ranks)]:
        fig=plt.figure(figsize=(3.9,3.2))
        ax=fig.add_axes([.17,.20,.80,.68])
        draw(ax)
        fig.savefig(OUTPUT/f'panels/panel_{letter}_sensitivity.png',dpi=DPI)
        fig.savefig(OUTPUT/f'panels/panel_{letter}_sensitivity.svg')
        plt.close(fig)



#%% Export the full figure and individual panels
if __name__ == '__main__':
    assemble_figure()
    if SAVE_INDIVIDUAL_PANELS:
        for ssp,letter in zip(SSPS,'ace'):
            save_map_panel(ssp,letter)
        for ssp,letter in zip(SSPS,'bdf'):
            save_bar_panel(ssp,letter)
        save_sensitivity_panels()
    meta={
        'method':'M2', 'season':'June-September', 'temperature_switch':'Tmean > 26 C',
        'figure_size_inches':[8.6,11.0], 'province_label_rotation':90,
        'h_inline_labels':True, 'h_xlim':[32,101.5],
        'health_floor_C':22.0, 'rate_definition':'A/D', 'national_fraction_SD_in_main_map':False,
        'sample_counties_per_SSP':2456, 'provinces':28, 'GCMs':models,
        'n_GCM':len(models),'excluded':['TaiESM1','multi-model-mean'],
        'point_estimate':'mean of deaths calculated separately in each GCM',
        'error_bars':'sample SD across GCM deaths after summing counties and levels; ddof=1',
        'map_fraction':'ensemble_mean(avoided deaths) / ensemble_mean(reference deaths)',
        'gamma_in_a_to_f':1,'map_geometry_match':2447,'map_point_fallback':9,
        'province_order':PROVINCE_ORDER,
        'max_point_estimate_difference':float(max(
            (validation[n+'_mean']-validation[n]).abs().max() for n in ['D','A','R'])),
        'SD_crosses_zero_R':int((total_summary.R_sd>total_summary.R_mean).sum()),
        'SD_crosses_zero_A':int((total_summary.A_sd>total_summary.A_mean).sum()),
        'negative_direction':'avoided deaths below zero are a visual convention; counts are positive',
        'style_revision':'8.6 x 11 inches, vertical province names and inline labels in panel h',
        'map_color_anchors':MAP_ANCHORS, 'level_discrete_colors':LEVEL_COLORS,
        'heat_risk_display_labels':HEAT_RISK_LABELS,
        'province_highlight_colors':HIGHLIGHT_COLORS,
        'highlight_provenance':'Yunnan: core trap case and relative burden rising; Guangxi: strong rate reduction and rank falling; Gansu: small rate reduction and rank rising; Guangdong: largest absolute avoided deaths',
        'main_map_extent_lonlat':[west,east,south,north],
        'Hainan_main_island_fully_inside_main_map':True,
    }
    (OUTPUT/'figure1_metadata.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2),
        encoding='utf-8')
    print(json.dumps(meta,ensure_ascii=True,indent=2))
    print('Saved:',OUTPUT)
