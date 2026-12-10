# -*- coding: utf-8 -*-






from pathlib import Path
from functools import lru_cache
import hashlib,json,os,subprocess
import numpy as np
import pandas as pd
from scipy.spatial import cKDTree


CODE_DIR=Path(__file__).resolve().parent
BUNDLE_ROOT=CODE_DIR.parent
SETTINGS=json.loads((BUNDLE_ROOT/'settings.json').read_text(encoding='utf-8'))
PROJECT_ROOT=BUNDLE_ROOT
CLIMATE_ROOT=BUNDLE_ROOT/'RAW_DATA_NOT_REQUIRED'
INPUT_DIR=BUNDLE_ROOT/'inputs'
OUTPUT_ROOT=Path(os.environ.get('HEAT_HEALTH_OUTPUT_ROOT',str(CODE_DIR.parent/'results')))
SSPS=(126,245,585)
GDP_PC_CHINA_2020_RMB=73338.0
GAMMAS=(1.,.8,.65,.5,.35)
EXCLUDED_MODELS={'multi-model-mean','TaiESM1'}
OPERATION_THRESHOLD_C=float(SETTINGS['operation_threshold_C'])
HEALTH_THRESHOLD_C=SETTINGS['health_floor_C']
if 'HEAT_HEALTH_FLOOR_C' in os.environ:
    HEALTH_THRESHOLD_C=None if os.environ['HEAT_HEALTH_FLOOR_C']=='none' else float(os.environ['HEAT_HEALTH_FLOOR_C'])
VARIANTS={
 'M1':dict(label=f'分级高温_Tmean>{HEALTH_THRESHOLD_C}℃_AC all the time',season='JunSep',operation='all_time',framework='graded_heat'),
 'M2':dict(label=f'分级高温_Tmean>{HEALTH_THRESHOLD_C}℃_AC strictly Tmean>{OPERATION_THRESHOLD_C}℃',season='JunSep',operation='strict26',framework='graded_heat'),
 'S1':dict(label='原热浪方法_Tmean_最近一点_平均风险',season='annual',operation='all_time',framework='event_average_risk'),
}
REGIONS={'华北':['Beijing','Tianjin','Hebei','Shanxi','InnerMongolia'],'东北':['Liaoning','Jilin','Heilongjiang'],
 '西北':['Shaanxi','Gansu','Ningxia','Xinjiang'],'华东':['Shanghai','Jiangsu','Zhejiang','Anhui','Fujian','Jiangxi','Shandong'],
 '华中':['Henan','Hubei','Hunan'],'华南':['Guangdong','Guangxi'],'西南':['Chongqing','Sichuan','Guizhou','Yunnan']}
REGION_MAP={p:r for r,ps in REGIONS.items() for p in ps}

def save(frame,name):
    target=OUTPUT_ROOT/name;target.parent.mkdir(parents=True,exist_ok=True)
    frame.to_csv(target,index=False,encoding='utf-8-sig',compression='gzip' if str(name).endswith('.gz') else None)
    return target

def digest(path):
    h=hashlib.sha256()
    with open(path,'rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''):h.update(block)
    return h.hexdigest()

def source_file(relative,fallback):
    # Read the prepared input from the local inputs folder.
    path=INPUT_DIR/fallback
    assert path.exists(),str(path)
    return path


def model_files(ssp):
    manifest=json.loads((INPUT_DIR/'daily_manifest.json').read_text(encoding='utf-8'))
    return {m:INPUT_DIR/'daily_tmean'/f'SSP{ssp}_{m}.npz' for m in manifest['models']}


def active_models():
    sets=[set(model_files(s)) for s in SSPS]
    models=sorted(set.intersection(*sets))
    assert len(models)==21
    for s in SSPS:
        for path in model_files(s).values():assert path.exists(),str(path)
    return models


def nearest_valid_point(source_lon,source_lat,query_lon,query_lat,valid=None):

    coords=np.column_stack([source_lon,source_lat]);queries=np.column_stack([query_lon,query_lat])
    good=np.isfinite(coords).all(1) if valid is None else np.isfinite(coords).all(1)&np.asarray(valid,bool)
    ids=np.flatnonzero(good);out=np.full(len(queries),-1,int)
    qgood=np.isfinite(queries).all(1)
    if len(ids) and qgood.any():
        _,chosen=cKDTree(coords[good]).query(queries[qgood],k=1)
        out[qgood]=ids[chosen]
    return out

#%% county preparation: exact administrative-code joins; skip missing records
@lru_cache(maxsize=1)
def prepare_counties():
    book=source_file('ncc_review/3rd_review/data/Heat_Health_Warning.xlsx','Heat_Health_Warning.xlsx')
    w=pd.read_excel(book,sheet_name=0);w['source_excel_row']=np.arange(2,len(w)+2)
    assert w.mcode.is_unique
    loc=pd.read_csv(INPUT_DIR/'county_locations.csv')
    w=w.merge(loc,on='mcode',how='left',validate='one_to_one')
    raw=pd.read_csv(source_file('data/update0902/AC_atleastone_poisson.csv','AC_atleastone_poisson.csv'))
    
    if {'AC_2014','AC_2060_adjusted'}.issubset(raw.columns):
        raw['P_2014']=1-np.exp(-raw.AC_2014.clip(lower=0))
        raw['P_2060']=1-np.exp(-raw.AC_2060_adjusted.clip(lower=0))
    base=pd.read_csv(INPUT_DIR/'future_daily_baseline_2060.csv').rename(columns={'2060':'daily_deaths'})
    pop=pd.read_csv(INPUT_DIR/'county_population.csv')
    rows=[];skips=[]
    for s,scenario in [(126,'SSP1'),(245,'SSP2'),(585,'SSP5')]:
        ac=raw[raw.SSP.eq(s)].copy()
        
        ac=ac.merge(loc[['mcode','longitude','latitude']],left_on='mcode_county',right_on='mcode',how='left')
        ac['point_distance']=(ac.Longitude-ac.longitude)**2+(ac.Latitude-ac.latitude)**2
        ac=ac.sort_values('point_distance',kind='stable').drop_duplicates('mcode_county')
        ac=ac.rename(columns={'mcode_county':'county_code'})
        b=base[base.scenario.eq(scenario)][['mcode_county','daily_deaths']]
        assert b.mcode_county.is_unique
        pp=pop[pop.SSP.eq(s)][['mcode_county','population']]
        assert pp.mcode_county.is_unique
        q=w.merge(b,left_on='mcode',right_on='mcode_county',how='left',validate='one_to_one').drop(columns='mcode_county')
        q=q.merge(pp,left_on='mcode',right_on='mcode_county',how='left',validate='one_to_one').drop(columns='mcode_county')
        cols=['county_code','province_en','P_2014','P_2060','RR_CDC']
        q=q.merge(ac[cols],left_on='mcode',right_on='county_code',how='left',validate='one_to_one').drop(columns='county_code')
        reasons=np.full(len(q),'',object)
        conditions=[(~q.mcode.isin(b.mcode_county),'code_not_in_original_baseline'),
                    (q.daily_deaths.isna(),'original_baseline_value_missing'),
                    (q[['longitude','latitude']].isna().any(axis=1),'county_location_missing'),
                    (q[['P_2014','P_2060','population','RR_CDC']].isna().any(axis=1),'AC_population_or_event_ER_missing'),
                    (q[[f'level{j}_Tem_mean' for j in range(1,5)]].isna().any(axis=1),'heat_threshold_missing'),
                    ((q.population<=0)|(q.daily_deaths<0)|(q.P_2014<0)|(q.P_2014>=1)|(q.P_2060<0)|(q.P_2060>1),'invalid_input_value')]
        for bad,label in conditions:reasons[(reasons=='')&bad.to_numpy()]=label
        ascending=(np.diff(q[[f'level{j}_Tem_mean' for j in range(1,5)]].to_numpy(),axis=1)>0).all(axis=1)
        reasons[(reasons=='')&~ascending]='thresholds_not_ascending'
        q['SSP']=s;q['skip_reason']=reasons
        skips.append(q[q.skip_reason.ne('')]);rows.append(q[q.skip_reason.eq('')])
    all_valid=pd.concat(rows,ignore_index=True)
    common=set.intersection(*(set(all_valid[all_valid.SSP.eq(s)].mcode) for s in SSPS))
    dropped=all_valid[~all_valid.mcode.isin(common)].copy();dropped['skip_reason']='not_complete_in_all_SSPs'
    all_valid=all_valid[all_valid.mcode.isin(common)].sort_values(['SSP','mcode']).reset_index(drop=True)
    all_valid['region']=all_valid.province_en.map(REGION_MAP)
    save(all_valid,'inputs/prepared_counties.csv');save(pd.concat(skips+[dropped],ignore_index=True),'inputs/skipped_counties.csv')
    summary=all_valid.groupby(['SSP','Province'],as_index=False).agg(valid_counties=('mcode','nunique'),population=('population','sum'))
    save(summary,'inputs/valid_sample_by_province.csv')
    return all_valid

def risk_inputs():
    book=source_file('ncc_review/3rd_review/data/Heat_Health_Warning.xlsx','Heat_Health_Warning.xlsx')
    row=pd.read_excel(book,sheet_name=1).iloc[0]
    er=np.array([row[f'level{j}_pi']/100 for j in range(1,5)],float)
    return er

@lru_cache(maxsize=1)
def economic_inputs():
    df=pd.read_csv(INPUT_DIR/'economic_reference.csv')
    df=df[df.SSP.astype(str).isin(['126','245','585'])].copy();df['SSP']=df.SSP.astype(int)
    df['VSL_dynamic_China_milUSD']=1.70*np.sqrt(df.GDP_pc_2060_RMB/GDP_PC_CHINA_2020_RMB)
    df['VSL_dynamic_Global_milUSD']=2.64*np.sqrt(df.GDP_pc_2060_RMB/GDP_PC_CHINA_2020_RMB)
    axis=pd.read_csv(INPUT_DIR/'original_province_AC_axis.csv')
    return df.merge(axis,on=['SSP','province_en'],validate='one_to_one')

def electricity_inputs():
    q=pd.read_csv(INPUT_DIR/'electricity_reference.csv')
    return q

#%% Daily temperature exposure and heatwave event days
def event_mask(temperature_K,threshold_K):
    exceed=temperature_K>=np.asarray(threshold_K,dtype=temperature_K.dtype)[None,:]
    keep=np.zeros_like(exceed);pairs=exceed[:-1]&exceed[1:];keep[:-1]|=pairs;keep[1:]|=pairs
    return keep

def grid_key(lon,lat):
    return np.rint((np.asarray(lat)-15.05)*10).astype(int)*700+np.rint((np.asarray(lon)-70.05)*10).astype(int)

def exposure_signature(q,ssp,model):
    cols=['mcode','longitude','latitude']+[f'level{j}_Tem_mean' for j in range(1,5)]
    h=hashlib.sha256(q.sort_values('mcode')[cols].to_csv(index=False,float_format='%.12g').encode())
    path=model_files(ssp)[model];stat=path.stat()
    h.update(str((path.name,stat.st_size,HEALTH_THRESHOLD_C,OPERATION_THRESHOLD_C,'offline_native_float32_v1')).encode())
    return h.hexdigest()


def calculate_model_exposure(ssp,model,force=False):
    q=prepare_counties();q=q[q.SSP.eq(ssp)].sort_values('mcode').reset_index(drop=True)
    path=OUTPUT_ROOT/'exposure'/f'SSP{ssp}_{model}.csv.gz';meta=path.with_suffix('.json')
    signature=exposure_signature(q,ssp,model)
    if not force and path.exists() and meta.exists() and json.loads(meta.read_text())['signature']==signature:
        return pd.read_csv(path)
    with np.load(model_files(ssp)[model],allow_pickle=False) as z:
        np.testing.assert_array_equal(z['mcode'],q.mcode.to_numpy())
        tempK=z['temperature_K'];month=z['month'];lon=z['grid_lon'];lat=z['grid_lat'];tau=z['legacy_P99_K']
    assert tempK.shape==(365,len(q)) and tempK.dtype==np.float32
    temp=tempK.astype(float)-273.15
    event=event_mask(tempK,tau)
    operating=temp>OPERATION_THRESHOLD_C
    health=np.ones_like(operating) if HEALTH_THRESHOLD_C is None else temp>float(HEALTH_THRESHOLD_C)
    thresholds=q[[f'level{j}_Tem_mean' for j in range(1,5)]].to_numpy()
    rows=[]
    for season,mask in [('JunSep',(month>=6)&(month<=9)),('annual',np.ones(365,bool))]:
        raw=np.stack([(temp[mask]>=thresholds[:,j][None,:]).sum(0) for j in range(4)],axis=1)
        screened=np.stack([((temp[mask]>=thresholds[:,j][None,:])&health[mask]).sum(0) for j in range(4)],axis=1)
        eligible=np.stack([((temp[mask]>=thresholds[:,j][None,:])&health[mask]&operating[mask]).sum(0) for j in range(4)],axis=1)
        def exclusive(x):return x-np.column_stack([x[:,1:],np.zeros(len(q),int)])
        days=exclusive(screened);hot=exclusive(eligible);unfiltered=exclusive(raw)
        z=pd.DataFrame(dict(mcode=q.mcode,SSP=ssp,GCM=model,season=season,grid_lon=lon,grid_lat=lat,
            old_event_days=event[mask].sum(0),old_event_hot_days=(event[mask]&operating[mask]).sum(0)))
        z.loc[~np.isfinite(tau),['old_event_days','old_event_hot_days']]=np.nan
        for j in range(4):
            z[f'level{j+1}_days']=days[:,j];z[f'level{j+1}_hot_days']=hot[:,j]
            z[f'level{j+1}_unfiltered_days']=unfiltered[:,j]
        rows.append(z)
    result=pd.concat(rows,ignore_index=True);path.parent.mkdir(parents=True,exist_ok=True)
    result.to_csv(path,index=False,compression='gzip')
    meta.write_text(json.dumps(dict(signature=signature,nearest_k=1,health_floor_C=HEALTH_THRESHOLD_C,
        operation_threshold_C=OPERATION_THRESHOLD_C,source='local matched native daily Tmean float32 cache')),encoding='utf-8')
    return result


def build_exposures(force=False):
    models=active_models();assert models,'No common valid GCMs found'
    missing=[]
    for s in SSPS:
        for model in models:
            q=calculate_model_exposure(s,model,force=force)
            if q.empty:missing.append(dict(SSP=s,GCM=model,reason='no_valid_temperature_point'))
    save(pd.DataFrame(missing,columns=['SSP','GCM','reason']),'inputs/skipped_models.csv')
    print('Nearest-point exposure ready:',len(models),'GCMs;',len(prepare_counties())//3,'counties per SSP')

#%% for main results, heat mortality with different level risk
def concentration_curve(q,deaths):
    t=pd.DataFrame(dict(pop=q.population,D=deaths,delta=q.P_2060-q.P_2014))
    t=t.groupby('delta',sort=True)[['pop','D']].sum()
    x=np.r_[0,t['pop'].cumsum()/t['pop'].sum()];y=np.r_[0,t.D.cumsum()/t.D.sum()] if t.D.sum()>0 else np.full(len(t)+1,np.nan)
    return pd.DataFrame(dict(cumulative_population=x,cumulative_deaths=y)),abs(1-2*np.trapezoid(y,x))

def calculate_variant(variant):
    spec=VARIANTS[variant];inputs=prepare_counties();er=risk_inputs();models=active_models()
    county=[];model_province=[];curves=[]
    for s in SSPS:
        q=inputs[inputs.SSP.eq(s)].sort_values('mcode').reset_index(drop=True)
        nmodel=len(models);allD=[];allHot=[]
        for model in models:
            e=calculate_model_exposure(s,model);e=e[e.season.eq(spec['season'])].set_index('mcode').reindex(q.mcode)
            if spec['framework']=='graded_heat':
                days=e[[f'level{j}_days' for j in range(1,5)]].to_numpy()
                hotdays=e[[f'level{j}_hot_days' for j in range(1,5)]].to_numpy()
                D=q.daily_deaths.to_numpy()[:,None]*days*er[None,:]
                hot=q.daily_deaths.to_numpy()[:,None]*hotdays*er[None,:]
            else:
                D=(q.daily_deaths*q.RR_CDC).to_numpy()[:,None]*e.old_event_days.to_numpy()[:,None]
                hot=(q.daily_deaths*q.RR_CDC).to_numpy()[:,None]*e.old_event_hot_days.to_numpy()[:,None]
            valid=np.isfinite(D).all(1)&np.isfinite(hot).all(1)
            if not valid.all():
                save(q.loc[~valid].assign(variant=variant,GCM=model,reason='exposure_missing'),f'inputs/skipped_{variant}_{s}_{model}.csv')
            allD.append(D);allHot.append(hot)
            f=(q.P_2060-q.P_2014)/(1-q.P_2014)
            a=(D if spec['operation']=='all_time' else hot)*f.to_numpy()[:,None]
            t=pd.DataFrame(dict(Province=q.Province,population=q.population,D=D.sum(1),A=a.sum(1),R=D.sum(1)-a.sum(1)))
            t=t[valid].groupby('Province',as_index=False).sum();t['SSP']=s;t['GCM']=model;t['variant']=variant
            model_province.append(t)
        ds=np.stack(allD);hs=np.stack(allHot)
        valid=np.isfinite(ds).all((0,2))&np.isfinite(hs).all((0,2))
        q=q[valid].reset_index(drop=True);D=ds[:,valid].mean(0);hot=hs[:,valid].mean(0)
        levels=range(1,5) if spec['framework']=='graded_heat' else []
        for gamma in GAMMAS:
            factor=(gamma*(q.P_2060-q.P_2014)/(1-gamma*q.P_2014)).to_numpy()
            for level in [0]+list(levels):
                d=D.sum(1) if level==0 else D[:,level-1]
                eligible=(D if spec['operation']=='all_time' else hot)
                h=eligible.sum(1) if level==0 else eligible[:,level-1]
                A=h*factor;res=d-A
                z=q[['mcode','Province','province_en','region','CNTY','longitude','latitude','population','P_2014','P_2060','daily_deaths','RR_CDC']].copy()
                z['variant']=variant;z['SSP']=s;z['season']=spec['season'];z['gamma']=gamma;z['level']=level;z['models']=nmodel
                z['D']=d;z['eligible_D']=h;z['A']=A;z['R']=res
                z['F']=np.divide(A,d,out=np.full(len(d),np.nan),where=d>0)
                county.append(z)
                for state,dead in [('before',d),('after',res)]:
                    curve,index=concentration_curve(q,dead)
                    curve['variant']=variant;curve['SSP']=s;curve['gamma']=gamma;curve['level']=level;curve['state']=state;curve['index']=index
                    curves.append(curve)
    c=pd.concat(county,ignore_index=True)
    save(c,f'{variant}/figure1_county.csv.gz');save(pd.concat(model_province,ignore_index=True),f'{variant}/model_province.csv')
    save(pd.concat(curves,ignore_index=True),f'{variant}/figure2_curves.csv.gz')
    aggregate_figures(variant,c,pd.concat(curves,ignore_index=True))
    (OUTPUT_ROOT/variant/'calculation_metadata.json').write_text(json.dumps(dict(signature=calculation_signature(variant),health_floor_C=HEALTH_THRESHOLD_C if variant in ('M1','M2') else None,operation_threshold_C=OPERATION_THRESHOLD_C,season=spec['season'])),encoding='utf-8')
    return c

#%% for heatwave event with average risk, sensitivity tests



def calculate_legacy():return calculate_variant('S1')

def aggregate_figures(variant,c,curves):
    keys=['variant','SSP','season','gamma','level']
    p=c.groupby(keys+['Province','province_en','region'],as_index=False)[['population','D','eligible_D','A','R']].sum()
    p['F']=p.A/p.D.replace(0,np.nan);p['D_per100k']=p.D/p.population*1e5;p['A_per100k']=p.A/p.population*1e5;p['R_per100k']=p.R/p.population*1e5
    ec=economic_inputs();p=p.merge(ec,on=['SSP','province_en'],how='left',validate='many_to_one')
    p['E_kWh']=p.E_kWh100m*1e8;p['E_tech_kWh']=p.E_kWh100m_tech*1e8
    p['E_percapita_kWh']=p.E_kWh/p.population;p['E_tech_percapita_kWh']=p.E_tech_kWh/p.population
    p['E_per_avoided_death']=p.E_kWh/p.A.replace(0,np.nan)
    p['E_tech_per_avoided_death']=p.E_tech_kWh/p.A.replace(0,np.nan)
    p['benefit_milUSD']=p.A*p.VSL_dynamic_China_milUSD;p['benefit_global_milUSD']=p.A*p.VSL_dynamic_Global_milUSD
    p['COR']=p.benefit_milUSD/p.delta_TSC_milUSD;p['COR_tech']=p.benefit_milUSD/p.delta_TSC_milUSD_tech
    p['net_benefit_milUSD']=p.benefit_milUSD-p.delta_TSC_milUSD;p['net_benefit_tech_milUSD']=p.benefit_milUSD-p.delta_TSC_milUSD_tech
    p['COR_global']=p.benefit_global_milUSD/p.delta_TSC_milUSD;p['COR_tech_global']=p.benefit_global_milUSD/p.delta_TSC_milUSD_tech
    
    # Use the current mortality estimates in the provincial economic table.
    p['original_energy_population']=p['pop']
    p['pop']=p.population;p['lives_saved']=p.A;p['total_deaths']=p.D
    p['mean_noadap']=p.D;p['mean_ac']=p.R;p['mean_benefit']=p.A;p['benefit_rate']=p.F
    p['Benefit_milUSD']=p.benefit_milUSD;p['Benefit_milUSD_global']=p.benefit_global_milUSD
    p['Benefit_bilUSD']=p.benefit_milUSD/1000;p['Benefit_bilUSD_global']=p.benefit_global_milUSD/1000
    p['BCR']=p.COR;p['BCR_tech']=p.COR_tech;p['BCR_global']=p.COR_global;p['BCR_tech_global']=p.COR_tech_global
    p['delta_TSC_bilUSD']=p.delta_TSC_milUSD/1000;p['delta_TSC_bilUSD_tech']=p.delta_TSC_milUSD_tech/1000
    p['lives_saved_per_100k']=p.A_per100k;p['elec_per_capita_kWh']=p.E_percapita_kWh
    p['elec_per_life_saved']=p.E_per_avoided_death
    p['P_2014']=p.P_2014_prov;p['P_2060']=p.P_2060_prov;p['P_diff']=p.P_2060-p.P_2014
    p['Scenario']='SSP'+p.SSP.astype(str)
    for col,asc in [('F',True),('R_per100k',False),('COR',False),('COR_tech',False),('E_per_avoided_death',True)]:p[col+'_rank']=p.groupby(keys)[col].rank(method='min',ascending=asc)
    nation=c.groupby(keys,as_index=False)[['population','D','eligible_D','A','R']].sum();nation['F']=nation.A/nation.D.replace(0,np.nan)
    nation['D_per100k']=nation.D/nation.population*1e5;nation['R_per100k']=nation.R/nation.population*1e5
    en=ec.groupby('SSP')[['E_kWh100m','E_kWh100m_tech']].sum()
    nation['E_kWh']=nation.SSP.map(en.E_kWh100m)*1e8;nation['E_tech_kWh']=nation.SSP.map(en.E_kWh100m_tech)*1e8
    nation['E_per_avoided_death']=nation.E_kWh/nation.A.replace(0,np.nan)
    idx=curves.groupby(keys[:2]+['gamma','level','state'],as_index=False)['index'].first().pivot(index=['variant','SSP','gamma','level'],columns='state',values='index').reset_index().rename(columns={'before':'index_before','after':'index_after'})
    nation=nation.merge(idx,on=['variant','SSP','gamma','level'],validate='one_to_one')
    save(nation,f'{variant}/figure1_national.csv');save(p,f'{variant}/figure1_province.csv');save(nation,f'{variant}/figure2_indices.csv')
    save(p,f'{variant}/figure4_electricity_health.csv');save(p,f'{variant}/figure5_economics.csv')
    reg=c.groupby(keys+['region'],as_index=False)[['population','D','A','R']].sum();reg['F']=reg.A/reg.D.replace(0,np.nan);save(reg,f'{variant}/region_results.csv')
    coefficients=[]
    for gamma,t in p[p.SSP.eq(245)&p.level.eq(0)].groupby('gamma'):
        use=t.COR_tech.gt(0)&t.P_2060_prov.notna()
        x=t.loc[use,'P_2060_prov'].to_numpy();y=np.log10(t.loc[use,'COR_tech'])
        a,b,intercept=np.polyfit(x,y,2)
        coefficients.append(dict(variant=variant,gamma=gamma,a=a,b=b,c=intercept,turning_point=-b/(2*a),n=len(x)))
    save(pd.DataFrame(coefficients),f'{variant}/figure5_U_fit.csv')
    cost_sensitivity(p,variant)
    return nation,p

def cost_sensitivity(p,variant):

    hist=json.loads((INPUT_DIR/'historical_electricity.json').read_text())
    z=p.copy();hist_energy=z.province_en.map(hist)*.043679872*100
    hist_capital=z.TSC_hist-hist_energy
    z['incremental_capital_15']=z.capital_cost_milUSD-hist_capital
    z['incremental_energy']=z.energy_cost_milUSD_tech-hist_energy
    crf=lambda r:r*(1+r)**10/((1+r)**10-1)
    z['cost_DR5']=z.incremental_capital_15*crf(.05)/crf(.15)+z.incremental_energy
    z['COR_DR5']=z.benefit_milUSD/z.cost_DR5;z['COR_DR5_global']=z.benefit_global_milUSD/z.cost_DR5
    z['VSL_US_milUSD']=9.5*(z.VSL_dynamic_China_milUSD/1.7)
    z['COR_US']=z.A*z.VSL_US_milUSD/z.delta_TSC_milUSD
    z['COR_tech_US']=z.A*z.VSL_US_milUSD/z.delta_TSC_milUSD_tech
    z['unit_cost_milUSD_tech']=z.delta_TSC_milUSD_tech/z.A.replace(0,np.nan)
    save(z,f'{variant}/supplement_cost_VSL_sensitivity.csv')

def calculation_signature(variant):
    h=hashlib.sha256(prepare_counties().to_csv(index=False).encode())
    h.update(b'graded_heat_nearest1_v20261107_2')
    h.update(digest(Path(__file__)).encode())
    h.update(economic_inputs().to_csv(index=False).encode())
    h.update(risk_inputs().tobytes());h.update(str((VARIANTS[variant],active_models(),GAMMAS)).encode())
    return h.hexdigest()

def get_table(variant,figure):
    path=OUTPUT_ROOT/variant/f'{figure}.csv'
    meta=OUTPUT_ROOT/variant/'calculation_metadata.json'
    if not path.exists() or not meta.exists() or json.loads(meta.read_text())['signature']!=calculation_signature(variant):calculate_variant(variant)
    return pd.read_csv(path)

def run_all(force_exposure=False,make_plots=False):
    build_exposures(force=force_exposure)
    for variant in VARIANTS:calculate_variant(variant)
    save(electricity_inputs(),'common/figure3_electricity_unchanged.csv')
    snapshot=pd.read_csv(INPUT_DIR/'published_original_snapshot.csv');save(snapshot,'common/submitted_Tmax_snapshot.csv')
    summary=dict(valid_counties_per_SSP=prepare_counties().groupby('SSP').mcode.nunique().to_dict(),provinces=int(prepare_counties().Province.nunique()),models=active_models(),spatial_method='nearest valid point; k=1',variants=VARIANTS)
    (OUTPUT_ROOT/'run_manifest.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    if make_plots:
        for variant in VARIANTS:
            for fig in [1,2,4,5]:plot_figure(variant,fig)
        plot_figure('M1',3)
    print(json.dumps(summary,ensure_ascii=False,indent=2))
    return summary

def plot_figure(variant,figure):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter
    target=OUTPUT_ROOT/variant/'figures';target.mkdir(parents=True,exist_ok=True)
    plt.rcParams.update({'font.family':'DejaVu Sans','axes.spines.top':False,'axes.spines.right':False})
    if figure==1:
        path=OUTPUT_ROOT/variant/'figure1_county.csv.gz'
        if not path.exists():calculate_variant(variant)
        q=pd.read_csv(path);q=q[q.gamma.eq(1)&q.level.eq(0)]
        fig,axes=plt.subplots(3,2,figsize=(10,12),layout='constrained')
        for i,s in enumerate(SSPS):
            t=q[q.SSP.eq(s)]
            for j,(col,label) in enumerate([('D','Reference deaths'),('F','Fraction avoided')]):
                points=axes[i,j].scatter(t.longitude,t.latitude,c=t[col],s=6,cmap='YlOrRd' if j==0 else 'Blues',vmin=0,vmax=1 if j else None)
                axes[i,j].set(title=f'SSP{s}: {label}',xlim=(73,135),ylim=(18,54));fig.colorbar(points,ax=axes[i,j],shrink=.7)
    elif figure==2:
        path=OUTPUT_ROOT/variant/'figure2_curves.csv.gz'
        if not path.exists():calculate_variant(variant)
        q=pd.read_csv(path);q=q[q.gamma.eq(1)&q.level.eq(0)]
        fig,axes=plt.subplots(1,3,figsize=(13,4),layout='constrained')
        for ax,s in zip(axes,SSPS):
            for state in ['before','after']:
                t=q[q.SSP.eq(s)&q.state.eq(state)];ax.plot(t.cumulative_population,t.cumulative_deaths,label=f'{state}; I={t["index"].iloc[0]:.3f}')
            ax.plot([0,1],[0,1],'k--',lw=.7);ax.set(title=f'SSP{s}',xlabel='Cumulative population',ylabel='Cumulative deaths');ax.legend(fontsize=8)
    elif figure==3:
        q=electricity_inputs();z=q.groupby('Scenario').E_kWh100m.sum()
        scenarios=['SSP1','SSP126','SSP126_Tech','SSP2','SSP245','SSP245_Tech','SSP5','SSP585','SSP585_Tech']
        fig,ax=plt.subplots(figsize=(11,4),layout='constrained');ax.bar(scenarios,z.reindex(scenarios)/1e4);ax.tick_params(axis='x',rotation=35);ax.set(ylabel='Trillion kWh',title='Original electricity projections retained')
    elif figure==4:
        q=get_table(variant,'figure4_electricity_health');q=q[q.gamma.eq(1)&q.level.eq(0)]
        fig,axes=plt.subplots(2,3,figsize=(13,8),layout='constrained')
        for j,s in enumerate(SSPS):
            t=q[q.SSP.eq(s)]
            for i,col in enumerate(['E_percapita_kWh','E_tech_percapita_kWh']):
                axes[i,j].scatter(t[col],t.A_per100k)
                for row in t[t.province_en.isin(['Yunnan','Guangdong','Shanghai','Fujian'])].itertuples():axes[i,j].annotate(row.province_en,(getattr(row,col),row.A_per100k),fontsize=7)
                axes[i,j].set(title=f'SSP{s}'+(' efficiency' if i else ''),xlabel='Cooling electricity kWh/person',ylabel='Additional deaths avoided /100,000')
    elif figure==5:
        q=get_table(variant,'figure5_economics');q=q[q.gamma.eq(1)&q.level.eq(0)]
        fig,axes=plt.subplots(2,3,figsize=(13,8),layout='constrained')
        for j,s in enumerate(SSPS):
            t=q[q.SSP.eq(s)]
            for i,cost in enumerate(['delta_TSC_milUSD','delta_TSC_milUSD_tech']):
                ax=axes[i,j];ax.scatter(t[cost]/1000,t.benefit_milUSD/1000);maximum=max(t[cost].max(),t.benefit_milUSD.max())/1000;ax.plot([0,maximum],[0,maximum],'k--',lw=.7)
                for row in t[t.province_en.isin(['Yunnan','Guangdong','Fujian'])].itertuples():ax.annotate(row.province_en,(getattr(row,cost)/1000,row.benefit_milUSD/1000),fontsize=7)
                ax.set(title=f'SSP{s}'+(' efficiency' if i else ''),xlabel='Incremental cost, billion USD',ylabel='Mortality benefit, billion USD')
        fit=get_table(variant,'figure5_U_fit');t=q[q.SSP.eq(245)];coef=fit[fit.gamma.eq(1)].iloc[0]
        ff,ax=plt.subplots(figsize=(8,4),layout='constrained');ax.scatter(t.P_2060_prov,t.COR_tech);xp=np.linspace(t.P_2060_prov.min(),t.P_2060_prov.max(),100);ax.plot(xp,10**(coef.a*xp*xp+coef.b*xp+coef.c),'r--');ax.axhline(1,color='gray',ls=':');ax.set_yscale('log');ax.xaxis.set_major_formatter(PercentFormatter(1));ax.set(xlabel='2060 AC penetration',ylabel='Cost-offset ratio',title='Original Figure 5g method');ff.savefig(target/'Figure5g.png',dpi=220);plt.close(ff)
    else:raise ValueError(figure)
    fig.suptitle(VARIANTS[variant]['label'] if figure!=3 else 'Figure 3: shared unchanged electricity inputs',fontfamily='Microsoft YaHei')
    fig.savefig(target/f'Figure{figure}.png',dpi=220);plt.close(fig)
    return target/f'Figure{figure}.png'

if __name__=='__main__':run_all(make_plots=True)
