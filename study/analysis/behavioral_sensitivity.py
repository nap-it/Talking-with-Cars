"""Participant-bootstrap and influence checks for behavioral models."""
from analyze_behavioral_metrics import OUT, build, METRICS, CONDS, exact_signed
import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.stats.multitest import multipletests
import statsmodels.formula.api as smf
RNG=np.random.default_rng(7619)
df=build(); blocks=[]
# Demeaning removes participant intercepts; condition dummies remain covariates.
for pid,g in df.groupby('id'):
    x=np.column_stack([(g.condition=='AR').astype(float),(g.condition=='Voice').astype(float),g.distance])
    y=g[METRICS].to_numpy(); blocks.append((x-x.mean(axis=0),y-y.mean(axis=0)))
X=np.stack([a for a,b in blocks]);Y=np.stack([b for a,b in blocks]);boot=[]
for k in range(10000):
    ix=RNG.integers(20,size=20);boot.append(np.linalg.lstsq(X[ix].reshape(-1,3),Y[ix].reshape(-1,3),rcond=None)[0][2])
boot=np.array(boot);rows=[]
for i,m in enumerate(METRICS):
    lo,hi=np.quantile(boot[:,i],[.025,.975]);sl=[]
    for j in range(20):
        keep=np.arange(20)!=j;sl.append(np.linalg.lstsq(X[keep].reshape(-1,3),Y[keep].reshape(-1,3),rcond=None)[0][2,i])
    rows.append(dict(metric=m,bootstrap_ci_low=lo,bootstrap_ci_high=hi,leave_one_out_min=min(sl),leave_one_out_max=max(sl)))
pd.DataFrame(rows).to_csv(OUT/'distance_bootstrap_influence.csv',index=False)
# Holm family across the three within-participant distance slopes, separately per model.
a=pd.read_csv(OUT/'models.csv');a=a[((a.model=='distance')&(a.term=='distance_within'))|((a.model=='participant_FE_HC3')&(a.term=='distance'))].copy();a['p_holm_3']=a.groupby('model').p.transform(lambda x:multipletests(x,method='holm')[1]);a.to_csv(OUT/'distance_multiplicity.csv',index=False)
# Condition-specific slopes are descriptive, not powered moderation tests.
rows=[]
for m in METRICS:
    fit=smf.ols(m+' ~ C(id)+C(condition)*distance',df).fit(cov_type='cluster',cov_kwds={'groups':df.id,'use_correction':True},use_t=True)
    terms=[t for t in fit.params.index if ':distance' in t]
    w=fit.wald_test(' = '.join(terms)+' = 0',scalar=True)
    rows.append(dict(metric=m,interaction_wald=float(w.statistic),p=float(w.pvalue)))
r=pd.DataFrame(rows);r['q_BH_3']=multipletests(r.p,method='fdr_bh')[1];r.to_csv(OUT/'distance_interactions.csv',index=False)
# Precision sensitivity: intervals within tolerance are indeterminate, not recoded as later.
rows=[]
for tol in [0,.05,.1,.25,.5,1]:
    for c,g in df.groupby('condition',observed=True):
        rows.append(dict(tolerance=tol,condition=c,before=int((g.initiation < -tol).sum()),indeterminate=int((g.initiation.abs()<=tol).sum()),after=int((g.initiation>tol).sum())))
pd.DataFrame(rows).to_csv(OUT/'early_crossing_tolerance.csv',index=False)
# Descriptive ICC uncertainty: balanced two-way ANOVA moment estimator, participant bootstrap.
rows=[]
for m in METRICS:
    a=df.pivot(index='id',columns='condition',values=m)[CONDS].to_numpy()
    def icc(x):
        n,k=x.shape;means=x.mean(axis=1);res=x-means[:,None]-x.mean(axis=0)[None,:]+x.mean()
        msb=k*np.var(means,ddof=1);mse=np.square(res).sum()/((n-1)*(k-1));v=max(0,(msb-mse)/k)
        return v/(v+mse)
    b=[icc(a[RNG.integers(20,size=20)]) for _ in range(10000)];lo,hi=np.quantile(b,[.025,.975]);rows.append(dict(metric=m,icc=icc(a),bootstrap_ci_low=lo,bootstrap_ci_high=hi))
pd.DataFrame(rows).to_csv(OUT/'participant_icc_uncertainty.csv',index=False)
# Exploratory questionnaire associations use existing audited scores, matched by id/condition.
s=pd.read_csv(OUT.parent/'study_results/intermediate/study_long.csv');d=df.merge(s[['participant_id','condition','nasa_tlx','perceived_safety','tia']],left_on=['id','condition'],right_on=['participant_id','condition'],validate='one_to_one')
rows=[]
for m in METRICS:
    for predictor in ['nasa_tlx','perceived_safety','tia']:
        f=smf.ols(m+' ~ C(id)+C(condition)+'+predictor,d).fit(cov_type='cluster',cov_kwds={'groups':d.id,'use_correction':True},use_t=True);ci=f.conf_int().loc[predictor]
        rows.append(dict(metric=m,predictor=predictor,beta=f.params[predictor],ci_low=ci.iloc[0],ci_high=ci.iloc[1],p=f.pvalues[predictor]))
r=pd.DataFrame(rows);r['q_BH_9']=multipletests(r.p,method='fdr_bh')[1];r.to_csv(OUT/'questionnaire_associations.csv',index=False)
print(pd.read_csv(OUT/'distance_bootstrap_influence.csv').to_string(index=False));print(pd.read_csv(OUT/'distance_multiplicity.csv').to_string(index=False));print(pd.read_csv(OUT/'participant_icc_uncertainty.csv').to_string(index=False));print(r.to_string(index=False))

# Small-cluster sensitivity with participant clustering and t(19) inference.
rows=[]
for m in METRICS:
    f=smf.ols(m+' ~ C(condition)+C(id)+distance',df).fit(cov_type='cluster',cov_kwds={'groups':df.id,'use_correction':True},use_t=True)
    ci=f.conf_int().loc['distance']
    rows.append(dict(metric=m,beta=f.params.distance,se=f.bse.distance,ci_low=ci.iloc[0],ci_high=ci.iloc[1],p=f.pvalues.distance))
r=pd.DataFrame(rows);r['p_holm_3']=multipletests(r.p,method='holm')[1];r.to_csv(OUT/'distance_clustered_FE.csv',index=False)
print(r.to_string(index=False))
