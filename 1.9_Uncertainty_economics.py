from pathlib import Path
import json
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / 'results/uncertainty_ER_GCM_20261113'
OUT = ROOT / 'results/uncertainty_economics'


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    axes = json.loads((SOURCE / 'coefficient_axes.json').read_text(encoding='utf-8'))
    coefficients = np.load(SOURCE / 'propagation_coefficients.npz')
    risks = np.load(SOURCE / 'ER_draws.npz')
    province_rows, total_rows = [], []
    gi = axes['gammas'].index(1.0)
    for variant in axes['variants']:
        points = pd.read_csv(ROOT / 'results' / variant / 'figure5_economics.csv')
        points = points.query('gamma == 1 and level == 0')
        for si, ssp in enumerate(axes['SSPs']):
            point = points[points.SSP.eq(ssp)].set_index('province_en').loc[axes['provinces']]
            vi = axes['variants'].index(variant)
            coeff = coefficients['province_A'][si, :, gi, vi]
            np.testing.assert_allclose(np.einsum('mpl,l->mp', coeff, risks['point']).mean(0), point.A, rtol=1e-10)
            vsl = point.VSL_dynamic_China_milUSD.to_numpy()
            for correlation in ['independent', 'shared_z']:
                avoided = np.einsum('mpl,dl->mdp', coeff, risks[correlation]).reshape(-1, len(point))
                benefit = avoided * vsl
                for efficiency, cost_col, electricity_col in [
                    ('original', 'delta_TSC_milUSD', 'E_kWh'),
                    ('improved', 'delta_TSC_milUSD_tech', 'E_tech_kWh')]:
                    cost = point[cost_col].to_numpy()
                    cor = benefit / cost
                    lo, hi = np.quantile(cor, [.025, .975], axis=0)
                    point_cor = point.A.to_numpy() * vsl / cost
                    for pi, name in enumerate(point.index):
                        province_rows.append(dict(variant=variant, SSP=ssp, gamma=1, correlation=correlation,
                            efficiency=efficiency, province_en=name, COR=point_cor[pi],
                            COR_lo=lo[pi], COR_hi=hi[pi], share_COR_above_one=float((cor[:, pi] > 1).mean())))
                    count = (cor > 1).sum(1)
                    count_lo, count_hi = np.quantile(count, [.025, .975])
                    pooled_cor = benefit.sum(1) / cost.sum()
                    pooled_lo, pooled_hi = np.quantile(pooled_cor, [.025, .975])
                    electricity = point[electricity_col].sum()
                    electricity_ratio = electricity / avoided.sum(1) / 1e6
                    energy_lo, energy_hi = np.quantile(electricity_ratio, [.025, .975])
                    total_rows.append(dict(variant=variant, SSP=ssp, gamma=1, correlation=correlation,
                        efficiency=efficiency, combinations=len(count), count_above_one=int((point_cor > 1).sum()),
                        count_lo=count_lo, count_hi=count_hi, pooled_COR=float((point.A.to_numpy() * vsl).sum() / cost.sum()),
                        pooled_COR_lo=pooled_lo, pooled_COR_hi=pooled_hi,
                        electricity_per_death_million_kWh=float(electricity / point.A.sum() / 1e6),
                        electricity_per_death_lo=energy_lo, electricity_per_death_hi=energy_hi))
            print(variant, ssp, flush=True)
    pd.DataFrame(province_rows).to_csv(OUT / 'province_uncertainty.csv', index=False, encoding='utf-8-sig')
    pd.DataFrame(total_rows).to_csv(OUT / 'combined_uncertainty.csv', index=False, encoding='utf-8-sig')


if __name__ == '__main__':
    main()
