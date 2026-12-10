# -*- coding: utf-8 -*-






from pathlib import Path
from statistics import NormalDist
import hashlib, json
import numpy as np
import pandas as pd

B = Path(__file__).resolve().parent.parent
OUT = B / 'results/uncertainty_ER_GCM_20261113'
OUT.mkdir(parents=True, exist_ok=True)
SSPS = [126, 245, 585]
GAMMAS = [.35, .5, .65, .8, 1.]
VARIANTS = ['M1', 'M2']
N = 20000
SEED = 20261113
Z975 = NormalDist().inv_cdf(.975)
METRICS = ['D', 'A', 'R', 'F', 'I_before', 'I_after', 'I_change']


def original_index(deaths, population):
    x = np.r_[0., np.cumsum(population) / np.sum(population)]
    y = np.r_[0., np.cumsum(deaths) / np.sum(deaths)]
    integrate = np.trapezoid if hasattr(np, 'trapezoid') else np.trapz
    return abs(float(1 - 2 * integrate(y, x)))


def er_inputs():
    row = pd.read_csv(B / 'inputs/graded_ER_original.csv').iloc[0]
    point = np.array([row[f'level{j}_pi'] / 100 for j in range(1, 5)])
    lower = np.array([row[f'level{j}_lpi'] / 100 for j in range(1, 5)])
    upper = np.array([row[f'level{j}_upi'] / 100 for j in range(1, 5)])
    mu = np.log1p(point)
    se = (np.log1p(upper) - np.log1p(lower)) / (2 * Z975)
    np.testing.assert_allclose(np.expm1(mu - Z975 * se), lower, atol=1e-12)
    np.testing.assert_allclose(np.expm1(mu + Z975 * se), upper, atol=1e-12)
    rng = np.random.default_rng(SEED)
    half = rng.standard_normal((N // 2, 4))
    z = np.stack([half, -half], axis=1).reshape(N, 4)
    draws = {'independent': np.expm1(mu + z * se),
             'shared_z': np.expm1(mu + z[:, :1] * se)}
    assert all(np.isfinite(e).all() and (e > 0).all() for e in draws.values())
    audit = pd.DataFrame(dict(level=range(1, 5), ER=point, lower95=lower,
        upper95=upper, logRR=mu, logRR_SE=se))
    for name, e in draws.items():
        audit[f'{name}_sample_lo'] = np.quantile(e, .025, axis=0)
        audit[f'{name}_sample_hi'] = np.quantile(e, .975, axis=0)
    audit.to_csv(OUT / 'ER_input_audit.csv', index=False, encoding='utf-8-sig')
    np.savez_compressed(OUT / 'ER_draws.npz', point=point,
        independent=draws['independent'], shared_z=draws['shared_z'])
    return point, draws, audit


def coefficients(point):
    prepared = pd.read_csv(B / 'results/inputs/prepared_counties.csv')
    models = sorted(json.loads((B / 'inputs/daily_manifest.json').read_text(encoding='utf-8'))['models'])
    provinces = sorted(prepared.province_en.unique())
    assert len(models) == 21 and len(provinces) == 28
    nd = np.zeros((3, 21, 4)); md = np.zeros_like(nd)
    na = np.zeros((3, 21, 5, 2, 4)); ma = np.zeros_like(na)
    pdcoef = np.zeros((3, 21, 28, 4))
    pacoef = np.zeros((3, 21, 5, 2, 28, 4))
    pop = np.zeros((3, 28))
    curve_checks = 0
    for si, ssp in enumerate(SSPS):
        q = prepared[prepared.SSP.eq(ssp)].copy()
        q['delta_P'] = q.P_2060 - q.P_2014
        q = q.sort_values(['delta_P', 'mcode'], kind='stable').reset_index(drop=True)
        pn = q.population.to_numpy()
        rankweight = 2 * (pn.cumsum() - pn / 2) / pn.sum() - 1
        pidx = pd.Categorical(q.province_en, categories=provinces).codes
        np.add.at(pop[si], pidx, pn)
        for mi, model in enumerate(models):
            e = pd.read_csv(B / 'results/exposure' / f'SSP{ssp}_{model}.csv.gz')
            e = e[e.season.eq('JunSep')].set_index('mcode').loc[q.mcode]
            w = q.daily_deaths.to_numpy()[:, None] * e[[f'level{j}_days' for j in range(1, 5)]].to_numpy()
            whot = q.daily_deaths.to_numpy()[:, None] * e[[f'level{j}_hot_days' for j in range(1, 5)]].to_numpy()
            nd[si, mi] = w.sum(0)
            md[si, mi] = (w * rankweight[:, None]).sum(0)
            np.add.at(pdcoef[si, mi], pidx, w)
            for gi, gamma in enumerate(GAMMAS):
                factor = (gamma * (q.P_2060 - q.P_2014) / (1 - gamma * q.P_2014)).to_numpy()
                for vi, variant in enumerate(VARIANTS):
                    aw = (w if variant == 'M1' else whot) * factor[:, None]
                    na[si, mi, gi, vi] = aw.sum(0)
                    ma[si, mi, gi, vi] = (aw * rankweight[:, None]).sum(0)
                    np.add.at(pacoef[si, mi, gi, vi], pidx, aw)
                    d = w @ point; a = aw @ point
                    direct = original_index(d - a, pn)
                    fast = abs(float((md[si, mi] - ma[si, mi, gi, vi]) @ point / (d - a).sum()))
                    np.testing.assert_allclose(direct, fast, rtol=1e-10, atol=1e-12)
                    curve_checks += 1
        print('Coefficient inputs ready:', ssp, flush=True)
    # Check the national point estimates and Figure 2 indices.
    point_checks = 0
    figure2 = pd.read_csv(B / 'figures/figure2/plot_data/indices_and_population_shares.csv')
    for vi, variant in enumerate(VARIANTS):
        active = pd.read_csv(B / 'results' / variant / 'figure1_national.csv').query('level == 0')
        for si, ssp in enumerate(SSPS):
            for gi, gamma in enumerate(GAMMAS):
                z = active[active.SSP.eq(ssp) & active.gamma.eq(gamma)].iloc[0]
                d = nd[si].mean(0) @ point; a = na[si, :, gi, vi].mean(0) @ point
                np.testing.assert_allclose([d, a, d-a], [z.D, z.A, z.R], rtol=1e-11, atol=1e-7)
                if gamma == 1:
                    state = 'strict26' if variant == 'M2' else 'all_risk_days'
                    old = figure2.query('SSP == @ssp and level == 0 and state == @state').iloc[0]
                    new = abs((md[si].mean(0)-ma[si, :, gi, vi].mean(0)) @ point / (d-a))
                    np.testing.assert_allclose(new, old.I, atol=1e-12)
                point_checks += 1
    np.savez_compressed(OUT / 'propagation_coefficients.npz', national_D=nd,
        national_A=na, national_rank_moment_D=md, national_rank_moment_A=ma,
        province_D=pdcoef, province_A=pacoef, province_population=pop)
    np.testing.assert_allclose(pdcoef.sum(2), nd, rtol=1e-12, atol=1e-7)
    np.testing.assert_allclose(pacoef.sum(4), na, rtol=1e-12, atol=1e-7)
    meta = dict(SSPs=SSPS, GCMs=models, gammas=GAMMAS, variants=VARIANTS,
        provinces=provinces, levels=[1,2,3,4], national_D_axes=['SSP','GCM','level'],
        national_A_axes=['SSP','GCM','gamma','variant','level'],
        province_D_axes=['SSP','GCM','province','level'],
        province_A_axes=['SSP','GCM','gamma','variant','province','level'],
        existing_national_scenarios_reproduced=point_checks,
        original_curve_integrals_verified=curve_checks)
    (OUT / 'coefficient_axes.json').write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding='utf-8')
    return nd, na, md, ma, pdcoef, pacoef, pop, meta


def evaluate(cd, ca, cm, cam, er):
    d = cd @ er.T; a = ca @ er.T; r = d - a
    ib = np.abs((cm @ er.T) / d)
    ia = np.abs(((cm-cam) @ er.T) / r)
    return dict(D=d, A=a, R=r, F=a/d, I_before=ib, I_after=ia, I_change=ia-ib)


def national_results(coeff, point, draws):
    nd, na, md, ma = coeff[:4]
    rows = []
    max_conv = 0.
    for correlation, er in draws.items():
        for si, ssp in enumerate(SSPS):
            for vi, variant in enumerate(VARIANTS):
                for gi, gamma in enumerate(GAMMAS):
                    cd, ca, cm, cam = nd[si], na[si, :, gi, vi], md[si], ma[si, :, gi, vi]
                    joint = evaluate(cd, ca, cm, cam, er)
                    er_only = evaluate(cd.mean(0, keepdims=True), ca.mean(0, keepdims=True),
                        cm.mean(0, keepdims=True), cam.mean(0, keepdims=True), er)
                    gcm = evaluate(cd, ca, cm, cam, point[None, :])
                    central = evaluate(cd.mean(0, keepdims=True), ca.mean(0, keepdims=True),
                        cm.mean(0, keepdims=True), cam.mean(0, keepdims=True), point[None, :])
                    np.testing.assert_allclose(joint['D'], joint['A']+joint['R'], rtol=1e-12)
                    for metric in METRICS:
                        values = joint[metric]
                        lo, hi = np.quantile(values, [.025,.975])
                        half_lo, half_hi = np.quantile(values[:, :N//2], [.025,.975])
                        conv = max(abs(half_lo-lo), abs(half_hi-hi)) / max(hi-lo, 1e-12)
                        max_conv = max(max_conv, float(conv))
                        v = values.var()
                        vg = values.mean(1).var(); ve = values.mean(0).var()
                        interaction = (values - values.mean(1, keepdims=True) - values.mean(0, keepdims=True) + values.mean()).var()
                        np.testing.assert_allclose(v, vg+ve+interaction, rtol=1e-8, atol=1e-12)
                        elo,ehi = np.quantile(er_only[metric], [.025,.975])
                        glo,ghi = np.quantile(gcm[metric], [.025,.975])
                        rows.append(dict(correlation=correlation, variant=variant, SSP=ssp,
                            gamma=gamma, metric=metric, point=float(central[metric][0,0]),
                            joint_lo=float(lo), joint_median=float(np.median(values)), joint_hi=float(hi),
                            ER_lo=float(elo), ER_hi=float(ehi),
                            GCM_lo=float(glo), GCM_hi=float(ghi),
                            variance_GCM_share=float(vg/v) if v else 0.,
                            variance_ER_share=float(ve/v) if v else 0.,
                            variance_interaction_share=float(interaction/v) if v else 0.,
                            half_vs_full_endpoint_change_fraction=float(conv),
                            joint_share_above_zero=float((values > 0).mean())))
        print('National propagation ready:', correlation, flush=True)
    result = pd.DataFrame(rows)
    result.to_csv(OUT / 'national_uncertainty_all.csv', index=False, encoding='utf-8-sig')
    primary = result.query('variant == "M2" and gamma == 1')
    primary.to_csv(OUT / 'national_M2_main.csv', index=False, encoding='utf-8-sig')
    return result, max_conv


def province_ranks(coeff, point, draws):
    pdcoef, pacoef, pop, meta = coeff[4:]
    rows = []
    for correlation, er in draws.items():
        for si, ssp in enumerate(SSPS):
            # gamma=1, M2. The same four-grade ER draw applies to all 28 provinces.
            cr = pdcoef[si] - pacoef[si, :, 4, 1]
            rates = np.einsum('gpl,nl->gnp', cr, er) / pop[si][None,None,:] * 1e5
            ranks = np.argsort(np.argsort(-rates, axis=2), axis=2).astype(np.int8) + 1
            point_gcm = np.einsum('gpl,l->gp', cr, point) / pop[si][None,:] * 1e5
            gcm_rank = np.argsort(np.argsort(-point_gcm,axis=1),axis=1) + 1
            point_rate = point_gcm.mean(0)
            point_rank = np.argsort(np.argsort(-point_rate)) + 1
            for pi, name in enumerate(meta['provinces']):
                rl,rm,rh = np.quantile(ranks[:,:,pi], [.025,.5,.975])
                yl,yh = np.quantile(rates[:,:,pi], [.025,.975])
                rows.append(dict(correlation=correlation, SSP=ssp, province_en=name,
                    point_residual_rate_per100k=float(point_rate[pi]), point_rank=int(point_rank[pi]),
                    GCM_rank_min=int(gcm_rank[:,pi].min()), GCM_rank_median=float(np.median(gcm_rank[:,pi])),
                    GCM_rank_max=int(gcm_rank[:,pi].max()), GCM_models_rank1=int((gcm_rank[:,pi]==1).sum()),
                    joint_rank_lo=float(rl), joint_rank_median=float(rm), joint_rank_hi=float(rh),
                    joint_case_share_rank1=float((ranks[:,:,pi]==1).mean()),
                    joint_case_share_top3=float((ranks[:,:,pi]<=3).mean()),
                    joint_residual_rate_lo=float(yl), joint_residual_rate_hi=float(yh)))
            print('Province ranks ready:', correlation, ssp, flush=True)
    result = pd.DataFrame(rows)
    result.to_csv(OUT / 'province_M2_main_ranks.csv', index=False, encoding='utf-8-sig')
    return result


def main():
    point, draws, er_audit = er_inputs()
    coeff = coefficients(point)
    result, conv = national_results(coeff, point, draws)
    ranks = province_ranks(coeff, point, draws)
    primary = result.query('correlation == "independent" and variant == "M2" and gamma == 1')
    report = dict(passed=True, sample_counties_per_SSP=2456, provinces=28, GCMs=21,
        draws_per_correlation=N, seed=SEED, correlations=['independent','shared_z'],
        health_floor_C=22, operation_threshold_C=26, season='June-September',
        logRR_normal_95_limits_reconstructed_exactly=True,
        ER_sharing='same grade draw across all counties, provinces, GCMs, SSPs and paired scenarios',
        interval='2.5th-97.5th percentiles within each separately specified correlation and SSP',
        population_baseline_mortality_AC_trajectories='fixed within each SSP',
        gamma='one scenario per protection effectiveness',
        GCM_weighting='equal weight for the 21-member model ensemble',
        convergence_max_endpoint_change_fraction_of_full_interval=conv,
        existing_national_scenarios_reproduced=coeff[-1]['existing_national_scenarios_reproduced'],
        original_curve_integrals_verified=coeff[-1]['original_curve_integrals_verified'],
        province_to_national_coefficients_reconcile=True,
        preserved_for_COR=['ER_draws.npz','propagation_coefficients.npz','coefficient_axes.json'])
    assert conv < .02, ('Increase draws: half/full endpoint difference exceeds 2% of interval width',conv)
    (OUT / 'validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    export = dict(national=result.to_dict('records'), ranks=ranks.to_dict('records'),
        ER=er_audit.to_dict('records'), validation=report)
    (OUT / 'workbook_data.json').write_text(json.dumps(export,ensure_ascii=False),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False,indent=2))
    print(primary[['SSP','metric','point','joint_lo','joint_hi','variance_GCM_share']].to_string(index=False))


if __name__ == '__main__':
    main()
