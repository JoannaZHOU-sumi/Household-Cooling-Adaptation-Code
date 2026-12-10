"""Spearman correlations of provincial reference deaths in Supplementary Table 13b."""

import json
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parent.parent


def table_13b(root=ROOT):
    results = root / 'results'
    keys = ['SSP', 'mcode', 'longitude', 'latitude']
    counties = pd.read_csv(results / 'inputs/prepared_counties.csv')
    models = json.loads((root / 'inputs/daily_manifest.json').read_text(encoding='utf-8'))['models']
    days = [f'days_{model}' for model in models]
    tmax = pd.read_csv(root / 'inputs/AC_atleastone_poisson.csv',
                       usecols=['SSP', 'mcode_county', 'Longitude', 'Latitude', *days])
    tmax = tmax.rename(columns={'mcode_county': 'mcode', 'Longitude': 'longitude',
                                'Latitude': 'latitude'})
    matched = counties.merge(tmax, on=keys, how='left', validate='one_to_one')
    assert len(models) == 21 and matched.groupby('SSP').size().eq(2456).all()
    event_days = matched[days].to_numpy()
    assert np.isfinite(event_days).all() and (event_days >= 0).all()
    matched['Tmax'] = event_days.mean(axis=1) * matched.daily_deaths * matched.RR_CDC
    group = ['SSP', 'province_en']
    deaths = matched.groupby(group).Tmax.sum().to_frame()
    for column, scenario, grade in [('Warning level 3', 'M1', 4), ('Tmean', 'S1', 0)]:
        province = pd.read_csv(results / scenario / 'figure1_province.csv')
        selected = province.loc[(province.gamma == 1) & (province.level == grade)]
        deaths[column] = selected.set_index(group).D
    assert deaths.notna().all().all() and deaths.groupby(level='SSP').size().eq(28).all()

    rows = []
    for ssp, provincial in deaths.groupby(level='SSP'):
        rho = provincial.corr(method='spearman')
        rows.append({'SSP': ssp,
                     'Warning level 3 vs Tmean': rho.loc['Warning level 3', 'Tmean'],
                     'Warning level 3 vs Tmax': rho.loc['Warning level 3', 'Tmax'],
                     'Tmean vs Tmax': rho.loc['Tmean', 'Tmax']})
    return pd.DataFrame(rows)


if __name__ == '__main__':
    output = ROOT / 'results' / 'supplementary_table_13b.csv'
    table_13b().to_csv(output, index=False)
