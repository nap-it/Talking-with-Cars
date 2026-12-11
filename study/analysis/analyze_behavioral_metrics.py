"""Reproduce behavioral analyses from anonymized relative event times."""
from pathlib import Path
import json, re, itertools, warnings
import numpy as np
import pandas as pd
from scipy import stats
import statsmodels.formula.api as smf
from statsmodels.stats.multitest import multipletests
from statsmodels.stats.contingency_tables import cochrans_q
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

OUT=Path(__file__).resolve().parents[1]/'generated/behavioral_analysis'
OUT.mkdir(parents=True, exist_ok=True)
ROOT=Path(__file__).resolve().parents[1]
CONDS=['No AR','AR','Voice']; METRICS=['gaze','initiation','crossing']
LABELS={'gaze':'Vehicle-looking interval (s)','initiation':'Standstill-to-crossing interval (s)','crossing':'Crossing duration (s)'}
RNG=np.random.default_rng(20260909)

def build(base=100, zero_missing=False):
    """Reconstruct events using the source divisor (100) or a sensitivity divisor.

    Whole seconds are relative to each participant's earliest retained event.
    The final source field is retained separately; its video frame rate is not
    established. No absolute clock origin is available in this package.
    """
    events = pd.read_csv(ROOT / "data/source/video_events.csv")
    names = {"gaze_start":"gaze_start", "gaze_end":"gaze_end", "stop":"vehicle_standstill",
             "start":"first_foot_lift", "cross_start":"crossing_start", "end":"crossing_end"}
    rows = []
    for _, r in events.iterrows():
        x = dict(id=int(r.participant_id), code=r.participant_code, condition=r.condition)
        for short, name in names.items():
            fraction = r[name + "_fraction_field"]
            if pd.notna(fraction) and fraction >= base:
                raise ValueError("Fraction field exceeds selected timebase")
            x[short] = r[name + "_relative_whole_seconds"] * base + fraction
        x['gaze'] = (x['gaze_end'] - x['gaze_start']) / base
        if r.zero_looking_interval and not zero_missing:
            x['gaze'] = 0.
        x['initiation'] = (x['start'] - x['stop']) / base
        x['crossing'] = (x['end'] - x['cross_start']) / base
        x['stop_from_gaze'] = (x['stop'] - x['gaze_start']) / base
        x['gaze_end_from_stop'] = (x['gaze_end'] - x['stop']) / base
        x['gaze_end_from_start'] = (x['gaze_end'] - x['start']) / base
        x['post_start_gaze_overlap'] = max(0,min(x['gaze_end'],x['end'])-max(x['gaze_start'],x['start']))/base if np.isfinite(x['gaze_start']) else np.nan
        x['pre_start_gaze_overlap'] = max(0,min(x['gaze_end'],x['start'])-x['gaze_start'])/base if np.isfinite(x['gaze_start']) else np.nan
        rows.append(x)
    distances = []
    for condition, filename in [('No AR','no_ar.csv'), ('AR','ar.csv'), ('Voice','voice.csv')]:
        for _, r in pd.read_csv(ROOT / 'data/source' / filename).iterrows():
            distances.append(dict(id=int(r['Subject Nr']), code=r['Code'], condition=condition,
                                  distance=r['AV Distance to Pedestrian when started braking'],
                                  request=r['AV Distance to Pedestrian when they command stop'] if condition=='Voice' else np.nan,
                                  old_early=r['Did the participant cross before the car stopped?'] if condition!='Voice' else None))
    df = pd.DataFrame(rows).merge(pd.DataFrame(distances), on=['id','code','condition'], validate='one_to_one')
    assert len(df)==60 and df.id.nunique()==20
    df['gap']=df.request-df.distance
    df['distance_within']=df.distance-df.groupby('id').distance.transform('mean')
    df['distance_between']=df.groupby('id').distance.transform('mean')
    # Conditional chronological rank only; not a recovered randomization log.
    df['inferred_position']=df.groupby('id')['start'].rank().astype(int)
    df['condition']=pd.Categorical(df.condition,CONDS,ordered=True)
    return df.sort_values(['id','condition']).reset_index(drop=True)

def exact_signed(d):
    d=np.round(np.asarray(d),9);d=d[d!=0]
    if len(d)==0:return 0.,1.,0.
    r=stats.rankdata(np.abs(d)); ir=np.rint(r*2).astype(int)
    ways=np.array([1],dtype=np.int64)
    for k in ir:
        new=np.zeros(len(ways)+k,dtype=np.int64);new[:len(ways)]+=ways;new[k:]+=ways;ways=new
    pos=ir[d>0].sum();tot=ir.sum(); obs=abs(2*pos-tot)
    p=ways[np.abs(2*np.arange(len(ways))-tot)>=obs].sum()/2**len(d)
    return min(pos,tot-pos)/2,float(p),(2*pos-tot)/tot

def omnibus(w,B=99999):
    a=w.to_numpy();n,k=a.shape;r=stats.rankdata(a,axis=1)
    obs=np.square(r.sum(axis=0)).sum()
    perms=np.array(list(itertools.permutations(range(k))))
    count=0
    for offset in range(0,B,5000):
        b=min(5000,B-offset);ix=perms[RNG.integers(len(perms),size=(b,n))]
        sr=np.take_along_axis(np.broadcast_to(r,(b,n,k)),ix,axis=2).sum(axis=1)
        count+=(np.square(sr).sum(axis=1)>=obs-1e-9).sum()
    q,p=stats.friedmanchisquare(*a.T)
    return dict(n=n,Q=q,p_asymptotic=p,p_permutation=(count+1)/(B+1),kendall_W=q/(n*(k-1)))

def comparisons(df,tag,B=99999):
    desc=[];oms=[];pairs=[]
    for m in METRICS:
        for c in CONDS:
            a=df.loc[df.condition==c,m].dropna().to_numpy();q=np.quantile(a,[.25,.5,.75])
            desc.append(dict(metric=m,condition=c,n=len(a),mean=a.mean(),sd=a.std(ddof=1),q25=q[0],median=q[1],q75=q[2],minimum=a.min(),maximum=a.max()))
        w=df.pivot(index='id',columns='condition',values=m)[CONDS]
        oms.append(dict(metric=m,**omnibus(w.dropna(),B)))
        for a,b in [('AR','No AR'),('Voice','No AR'),('Voice','AR')]:
            z=w[[a,b]].dropna();d=(z[a]-z[b]).to_numpy();W,p,rrb=exact_signed(d)
            boot=d[RNG.integers(len(d),size=(20000,len(d)))].mean(axis=1);lo,hi=np.quantile(boot,[.025,.975])
            pairs.append(dict(metric=m,contrast=a+' minus '+b,n=len(d),mean_difference=d.mean(),ci_low=lo,ci_high=hi,median_difference=np.median(d),W=W,p=p,rank_biserial=rrb,dz=d.mean()/d.std(ddof=1),paired_t_p=stats.ttest_1samp(d,0).pvalue))
    om=pd.DataFrame(oms);om['p_holm_3']=multipletests(om.p_permutation,method='holm')[1]
    pair=pd.DataFrame(pairs);pair['p_holm_9']=multipletests(pair.p,method='holm')[1];pair['p_holm_within_metric']=pair.groupby('metric').p.transform(lambda x:multipletests(x,method='holm')[1])
    for name,data in [('descriptives',pd.DataFrame(desc)),('omnibus',om),('paired_contrasts',pair)]:data.to_csv(OUT/f'{tag}_{name}.csv',index=False)
    return om,pair

def fitmodels(df):
    results=[];diagnostics=[];person=[]
    for m in METRICS:
        for label,rhs in [('condition','C(condition)'),('distance','C(condition)+distance_within+distance_between'),('order_sensitivity','C(condition)+C(inferred_position)'),('distance_order_sensitivity','C(condition)+distance_within+distance_between+C(inferred_position)')]:
            d=df.dropna(subset=[m]).copy()
            with warnings.catch_warnings(record=True) as ws:
                warnings.simplefilter('always')
                f=smf.mixedlm(m+' ~ '+rhs,d,groups=d.id).fit(reml=True,method='powell',disp=False)
            diagnostics.append(dict(metric=m,model=label,n=len(d),converged=f.converged,participant_variance=float(f.cov_re.iloc[0,0]),residual_variance=f.scale,icc=float(f.cov_re.iloc[0,0]/(f.cov_re.iloc[0,0]+f.scale)),warnings=' | '.join(str(x.message) for x in ws),residual_shapiro_p=stats.shapiro(f.resid).pvalue))
            ci=f.conf_int()
            for term in f.fe_params.index:results.append(dict(metric=m,model=label,term=term,beta=f.fe_params[term],se=f.bse[term],ci_low=ci.loc[term,0],ci_high=ci.loc[term,1],p=f.pvalues[term]))
            if label=='condition':
                for pid,effect in f.random_effects.items():person.append(dict(metric=m,id=pid,estimated_participant_offset=float(effect.iloc[0])))
        # Participant fixed effects + HC3: conditional association, small-sample sensitivity.
        d=df.dropna(subset=[m]);f=smf.ols(m+' ~ C(condition)+C(id)+distance',d).fit(cov_type='HC3')
        ci=f.conf_int();results.append(dict(metric=m,model='participant_FE_HC3',term='distance',beta=f.params.distance,se=f.bse.distance,ci_low=ci.loc['distance',0],ci_high=ci.loc['distance',1],p=f.pvalues.distance))
    pd.DataFrame(results).to_csv(OUT/'models.csv',index=False);pd.DataFrame(diagnostics).to_csv(OUT/'model_diagnostics.csv',index=False);pd.DataFrame(person).to_csv(OUT/'participant_offsets.csv',index=False)
    return pd.DataFrame(results),pd.DataFrame(diagnostics)

def explore(df):
    cor=[]
    for m in METRICS:
        for c in CONDS:
            predictors=['distance']+(['request','gap'] if c=='Voice' else [])
            for x in predictors:
                d=df.loc[df.condition==c,[m,x]].dropna();r,p=stats.spearmanr(d[m],d[x]);cor.append(dict(metric=m,condition=c,predictor=x,n=len(d),rho=r,p=p))
    # 15 prespecified exploratory associations.
    cor=pd.DataFrame(cor);cor['q_BH_15']=multipletests(cor.p,method='fdr_bh')[1];cor.to_csv(OUT/'distance_correlations.csv',index=False)
    early=[]
    for c in CONDS:
        a=df.loc[df.condition==c,'initiation'].dropna();k=int((a<0).sum());ci=stats.binomtest(k,len(a)).proportion_ci()
        early.append(dict(condition=c,n=len(a),before_stop=k,proportion=k/len(a),ci_low=ci.low,ci_high=ci.high,within_half_second=int((a.abs()<=.5).sum())))
    pd.DataFrame(early).to_csv(OUT/'early_crossing.csv',index=False)
    w=df.pivot(index='id',columns='condition',values='initiation')[CONDS].dropna();b=(w<0).astype(int);q=cochrans_q(b)
    # Permutation of binary conditions within participant, preserving their totals.
    ranks=omnibus(b,99999)
    (OUT/'early_crossing_test.json').write_text(json.dumps(dict(n=len(b),Q=float(q.statistic),p_asymptotic=float(q.pvalue),p_permutation=ranks['p_permutation']),indent=2))
    d=df.dropna(subset=['gaze','stop_from_gaze']);f=smf.ols('gaze ~ C(condition)+C(id)+stop_from_gaze',d).fit(cov_type='HC3')
    (OUT/'gaze_timing_model.txt').write_text(f.summary().as_text()+'\nWARNING: gaze and stop_from_gaze share gaze_start; algebraic coupling prevents causal interpretation.\n')
    # Differences against old binary field are audit flags, not corrections.
    audit=df[df.old_early.notna()].copy();audit['new_early']=np.where(audit.initiation<0,'Yes','No');audit[audit.old_early!=audit.new_early][['id','code','condition','old_early','new_early','initiation']].to_csv(OUT/'old_binary_disagreements.csv',index=False)
    return cor

def figures(df):
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,'pdf.fonttype':42})
    colors=['#777777','#337eaa','#bd6630']
    fig,axs=plt.subplots(1,3,figsize=(12,4))
    for ax,m in zip(axs,METRICS):
        w=df.pivot(index='id',columns='condition',values=m)[CONDS]
        for _,r in w.iterrows():ax.plot(range(3),r,color='.8',linewidth=.65,zorder=1)
        for i,c in enumerate(CONDS):
            a=w[c].dropna();ax.scatter(np.repeat(i,len(a)),a,s=18,color=colors[i],alpha=.8,zorder=2)
            ax.plot([i-.13,i+.13],[a.median()]*2,color='black',lw=2.5,zorder=3)
        if m=='initiation':ax.axhline(0,color='black',ls='--',lw=.8)
        ax.set(xticks=range(3),xticklabels=CONDS,ylabel=LABELS[m]);ax.grid(axis='y',alpha=.15)
    fig.suptitle('',fontsize=10)
    fig.tight_layout();fig.savefig(OUT/'behavioral_conditions.png',dpi=220);fig.savefig(OUT/'behavioral_conditions.pdf');plt.close(fig)
    fig,axs=plt.subplots(1,3,figsize=(12,3.8))
    for ax,m in zip(axs,METRICS):
        for i,c in enumerate(CONDS):
            d=df[df.condition==c];ax.scatter(d.distance,d[m],color=colors[i],label=c,s=24,alpha=.8)
        ax.set(xlabel='Recorded braking-onset distance (m)',ylabel=LABELS[m]);ax.grid(alpha=.15)
    axs[0].legend(frameon=False);fig.tight_layout();fig.savefig(OUT/'distance_associations.png',dpi=220);fig.savefig(OUT/'distance_associations.pdf');plt.close(fig)
    fig,axs=plt.subplots(1,3,figsize=(10,7),sharey=True)
    for ax,m in zip(axs,METRICS):
        a=df.pivot(index='id',columns='condition',values=m).reindex(columns=CONDS);a.index=['P%02d'%x for x in a.index]
        im=ax.imshow(a,aspect='auto',cmap='coolwarm' if m=='initiation' else 'viridis',norm=matplotlib.colors.TwoSlopeNorm(vcenter=0, vmin=float(a.min().min()), vmax=float(a.max().max())) if m=='initiation' else None);ax.set(xticks=range(3),xticklabels=CONDS,yticks=range(20),yticklabels=a.index,title=LABELS[m]);fig.colorbar(im,ax=ax,shrink=.6)
    fig.tight_layout();fig.savefig(OUT/'participant_profiles.png',dpi=180);fig.savefig(OUT/'participant_profiles.pdf');plt.close(fig)

if __name__=='__main__':
    df=build();df.to_csv(OUT/'behavioral_long.csv',index=False)
    om,pairs=comparisons(df,'primary');models,diag=fitmodels(df);corr=explore(df);figures(df)
    print(om.to_string(index=False));print(pairs.to_string(index=False));print(diag.to_string(index=False));print(corr.to_string(index=False))
