# -*- coding: utf-8 -*-
"""Paired maps of reference deaths and mortality protection across three SSPs."""

from pathlib import Path
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import colors,ticker
import geopandas as gpd
import figure1_plotting as m
from figure_map_palette_v4 import ALLRISK_CMAP,BENEFIT_NORM,BENEFIT_BOUNDS
OUT=m.BUNDLE/'figures/figure1_sensitivity';OUT.mkdir(parents=True,exist_ok=True)
(OUT/'panels').mkdir(exist_ok=True)
allrisk=pd.read_csv(m.RESULTS/'M1/figure1_county.csv.gz').query('gamma==1 and level==0')
baseline=m.county_main.copy()
bound=[0,1,5,10,25,50,100,250,500,1000]
if baseline.D.max()>bound[-1]:bound.append(float(np.ceil(baseline.D.max()/1000)*1000))
death_cmap=plt.get_cmap('YlOrRd',len(bound)-1);death_norm=colors.BoundaryNorm(bound,death_cmap.N)

#%% Map panels and legends
def draw(ax,ssp,kind,letter):
    q=(baseline if kind=='reference' else allrisk).query('SSP==@ssp')
    metric='D' if kind=='reference' else 'F'
    cmap,norm=(death_cmap,death_norm) if kind=='reference' else (ALLRISK_CMAP,BENEFIT_NORM)
    g=m.county_geo.merge(q[['mcode',metric]],on='mcode',how='left',validate='one_to_one')
    m.province_projected.plot(ax=ax,facecolor='#EAEAEA',edgecolor='none')
    g[g[metric].notna()].plot(ax=ax,column=metric,cmap=cmap,norm=norm,linewidth=0,edgecolor='none')
    m.province_projected.boundary.plot(ax=ax,color='#666666',linewidth=.35)
    f=q[~q.mcode.isin(m.county_geo.mcode)&q[metric].notna()]
    if len(f):
        points=gpd.GeoDataFrame(f.copy(),geometry=gpd.points_from_xy(f.longitude,f.latitude),crs=4326).to_crs(m.projection)
        points.plot(ax=ax,column=metric,cmap=cmap,norm=norm,markersize=3,edgecolor='#454545',linewidth=.2)
    ax.set(xlim=(m.x0,m.x1),ylim=(m.y0,m.y1));ax.set_aspect('equal');ax.set_axis_off()
    title='Heat-related deaths\nwithout further AC penetration growth' if kind=='reference' else 'Heat-related mortality protection\nwith no AC operating restriction'
    m.label_panel(ax,letter,f'SSP{ssp} | {title}')
    note=f'National deaths: {q.D.sum():,.0f}' if kind=='reference' else f'National protection rate: {q.A.sum()/q.D.sum():.1%}'
    ax.text(.01,.025,note,transform=ax.transAxes,fontsize=7.2,weight='bold')
    ax.text(.08,.93,'N',transform=ax.transAxes,ha='center',fontsize=7.5,weight='bold')
    ax.annotate('',xy=(.08,.92),xytext=(.08,.81),xycoords='axes fraction',arrowprops={'arrowstyle':'-|>','lw':1,'color':'#333333'})
    inset=ax.inset_axes([.79,.025,.18,.245])
    m.province_poly.plot(ax=inset,facecolor='#F5F5F5',edgecolor='#777777',linewidth=.25)
    m.province_lines.plot(ax=inset,color='#555555',linewidth=.5)
    inset.set(xlim=(105,125),ylim=(3,25),xticks=[],yticks=[]);inset.set_aspect('equal')
    for sp in inset.spines.values():sp.set_color('#555555');sp.set_linewidth(.5)

def colorbar(fig,cax,kind):
    if kind=='reference':
        cb=fig.colorbar(plt.cm.ScalarMappable(norm=death_norm,cmap=death_cmap),cax=cax,orientation='horizontal',ticks=bound,spacing='uniform')
        cb.set_label('Heat-related deaths (persons)',fontsize=8)
    else:
        cb=fig.colorbar(plt.cm.ScalarMappable(norm=BENEFIT_NORM,cmap=ALLRISK_CMAP),cax=cax,orientation='horizontal',ticks=BENEFIT_BOUNDS,spacing='uniform')
        cb.ax.xaxis.set_major_formatter(ticker.PercentFormatter(1,decimals=0))
        cb.set_label('Heat-related mortality protection rate (%)',fontsize=8)
    cb.ax.tick_params(labelsize=7.2,length=2,pad=2)

#%% Three SSP rows and two AC scenarios
fig=plt.figure(figsize=(8.4,10.5))
for row,ssp in enumerate([126,245,585]):
    for col,kind in enumerate(['reference','allrisk']):
        ax=fig.add_axes([.025+col*.500,.720-row*.295,.450,.230])
        draw(ax,ssp,kind,'abcdef'[row*2+col])
for col,kind in enumerate(['reference','allrisk']):
    colorbar(fig,fig.add_axes([.050+col*.500,.065,.400,.012]),kind)
fig.savefig(OUT/'Figure1_SA_SB_vertical_two_columns.png',dpi=280)
fig.savefig(OUT/'Figure1_SA_SB_vertical_two_columns.svg');plt.close(fig)

#%% Export each column as a separate figure
for col,(kind,stem) in enumerate([('reference','Figure1_SA_reference_deaths'),('allrisk','Figure1_SB_allrisk_protection')]):
    fig=plt.figure(figsize=(4.2,10.5))
    for row,ssp in enumerate([126,245,585]):
        ax=fig.add_axes([.050,.720-row*.295,.900,.230]);draw(ax,ssp,kind,'abcdef'[row*2+col])
    colorbar(fig,fig.add_axes([.100,.065,.800,.012]),kind)
    fig.savefig(OUT/(stem+'.png'),dpi=280);fig.savefig(OUT/(stem+'.svg'));plt.close(fig)
    for row,ssp in enumerate([126,245,585]):
        fig=plt.figure(figsize=(6.0,5.0));ax=fig.add_axes([.025,.18,.95,.70]);draw(ax,ssp,kind,'abcdef'[row*2+col])
        colorbar(fig,fig.add_axes([.12,.08,.76,.018]),kind)
        fig.savefig(OUT/'panels'/f'{kind}_SSP{ssp}.png',dpi=280);fig.savefig(OUT/'panels'/f'{kind}_SSP{ssp}.svg');plt.close(fig)
baseline.to_csv(OUT/'reference_map_data.csv.gz',index=False,compression='gzip')
allrisk.to_csv(OUT/'allrisk_protection_map_data.csv.gz',index=False,compression='gzip')
(OUT/'metadata.json').write_text(json.dumps(dict(reference='D22 under fixed 2014 AC coverage',
    allrisk='M1: gamma=1, projected coverage, all qualifying heat-risk days',health_rule='Tmean >22.0 C',
    death_bounds=bound,protection_bounds=BENEFIT_BOUNDS,county_sample=2456,
    primary_layout='3 SSP rows x 2 scenario columns; 8.4 x 10.5 inches',
    overall_title=False,subtitle=False,grey_footer=False,
    left_label='Heat-related deaths without further AC penetration growth',
    right_label='Heat-related mortality protection with no AC operating restriction'),indent=2),encoding='utf-8')
print('Saved vertical paired maps and separate vertical columns',flush=True)
