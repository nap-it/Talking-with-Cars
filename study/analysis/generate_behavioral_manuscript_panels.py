"""Match the manuscript's existing boxplots without recomputing statistics."""
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd
from generate_manuscript_figures_5_6 import box_panel, configure_subjective_figure_style
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'generated/manuscript_figures';OUT.mkdir(parents=True,exist_ok=True)
d=pd.read_csv(ROOT/'generated/behavioral_analysis/behavioral_long.csv').rename(columns={'id':'participant_id'})
p=pd.read_csv(ROOT/'generated/behavioral_analysis/primary_paired_contrasts.csv')
pvalue=float(p[(p.metric=='gaze')&(p.contrast=='Voice minus No AR')].p_holm_9.iloc[0])
configure_subjective_figure_style()
specs=[('gaze','Behavioral-Gaze','Vehicle-looking interval (s)',(-.4,9.6),[0,2,4,6,8]),('initiation','Behavioral-Initiation','Standstill-to-crossing interval (s)',(-3.5,6.7),[-3,0,3,6]),('crossing','Behavioral-Crossing','Crossing duration (s)',(0,8),[0,2,4,6,8])]
def draw(ax, spec):
 m,stem,label,limits,ticks=spec
 box_panel(ax,d,m,['No AR','AR','Voice'],None,label,limits,ticks,bracket=('No AR','Voice',f'Holm $p={pvalue:.4f}$') if m=='gaze' else None,show_pair_lines=False,show_sample_sizes=False,xlabel='Mode')
 if m=='initiation':ax.axhline(0,color='black',linestyle='--',linewidth=.65,zorder=0)
for spec in specs:
 fig,ax=plt.subplots(figsize=(2.4,2.9));fig.subplots_adjust(left=.25,right=.97,bottom=.19,top=.85);draw(ax,spec)
 for ext in ['pdf','png']:fig.savefig(OUT/(spec[1]+'.'+ext),dpi=220)
 plt.close(fig)
fig,axs=plt.subplots(1,3,figsize=(7.2,2.9));fig.subplots_adjust(left=.08,right=.985,bottom=.19,top=.85,wspace=.55)
for ax,spec in zip(axs,specs):draw(ax,spec)
for ext in ['pdf','png']:fig.savefig(OUT/('Behavioral-Outcomes.'+ext),dpi=220)
plt.close(fig)
assert d.groupby('condition').size().eq(20).all()
print('Created three equal-size PDF/PNG panels and a combined figure; bracket p=',pvalue)
