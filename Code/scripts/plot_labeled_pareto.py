import os
os.environ['MPLCONFIGDIR']='/tmp/kmeans-matplotlib'
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import MultipleLocator, FormatStrFormatter
from pathlib import Path
import json,csv
r=Path(__file__).resolve().parents[1]/'reports/sweep_20261110/snapshot_94'
front=json.loads((r/'pareto.json').read_text())
rows=list(csv.DictReader((r/'summary.csv').open()))
rows=[x for x in rows if x['within_resource_limits']=='True']
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':13,'axes.spines.top':False,'axes.spines.right':False})
fig,axes=plt.subplots(1,3,figsize=(21,8),gridspec_kw={'width_ratios':[1,1.6,1.2]})
fig.subplots_adjust(left=.055,right=.98,bottom=.19,top=.77,wspace=.22)
settings=[(128.70,129.30,35,63,'Fastest designs · zoomed in'),(3400,7400,17,36,'Middle latency range'),(10350,11400,11,22,'Lowest-resource designs')]
# Label positions are intentionally spread out; arrows retain exact data locations.
labels={
'p2_k8_d16_b256':(129.02,58),'p1_k8_d16_b256':(129.10,43),
'p1_k8_d8_b256':(4180,34),'p1_k4_d8_b256':(4300,31),
'p1_k2_d8_b256':(3650,27.5),'p1_k1_d8_b256':(3650,24.5),
'p1_k2_d4_b256':(4900,29),'p1_k1_d4_b256':(5400,25),
'p1_k8_d2_b256':(6900,25),'p1_k2_d2_b256':(6000,20.5),'p1_k1_d2_b256':(7000,18),
'p2_k8_d1_b256':(10980,20),'p1_k8_d1_b256':(10980,17.5),
'p1_k2_d1_b256':(10550,12),'p1_k1_d1_b256':(11100,14.5)}
for ax,(lo,hi,yl,yh,title) in zip(axes,settings):
 rr=[x for x in rows if lo<=float(x['latency_max_ms_150MHz'])<=hi]
 ax.scatter([float(x['latency_max_ms_150MHz']) for x in rr],[float(x['mean_utilization_percent']) for x in rr],color='#c7cdd2',s=45,zorder=2,label='Other configurations')
 ff=[x for x in front if lo<=x['latency_max_ms_150MHz']<=hi]
 ax.plot([x['latency_max_ms_150MHz'] for x in ff],[x['mean_utilization_percent'] for x in ff],color='#24618b',ls='--',lw=1.6,zorder=3)
 for x in ff:
  xx=x['latency_max_ms_150MHz']; yy=x['mean_utilization_percent']; label=f"{x['P_POINT']} / {x['P_CENTROID']} / {x['P_DIMENSION']}"
  ax.scatter(xx,yy,color='#24618b',s=95,edgecolor='white',linewidth=1,zorder=4)
  ax.annotate(label,(xx,yy),xytext=labels[x['configuration']],fontsize=14,fontweight='bold',color='#173d59',ha='center',va='center',bbox=dict(boxstyle='round,pad=.28',fc='white',ec='#d5dfe5',lw=.8),arrowprops=dict(arrowstyle='-',color='#718696',lw=1),zorder=5)
 ax.set(xlim=(lo,hi),ylim=(yl,yh),title=title,xlabel='Estimated latency (ms)')
 ax.grid(alpha=.18,zorder=0);ax.tick_params(labelsize=12)
ax=axes[0];ax.xaxis.set_major_locator(MultipleLocator(.2));ax.xaxis.set_major_formatter(FormatStrFormatter('%.1f'))
axes[1].xaxis.set_major_locator(MultipleLocator(1000));axes[2].xaxis.set_major_locator(MultipleLocator(250))
axes[0].set_ylabel('Mean resource utilization (%)',labelpad=12)
fig.text(.055,.93,'K-means: labeled Pareto configurations',fontsize=25,fontweight='bold',color='#202b33')
fig.text(.055,.875,'Labels = point lanes / centroid lanes / dimension lanes     •     Blue = Pareto frontier     •     Gray = other designs',fontsize=14,color='#425663')
fig.text(.055,.825,'Three separate linear-axis views; axis ranges differ. Lower latency and lower utilization are preferable.',fontsize=12,color='#65737d')
fig.text(.055,.065,'94 completed configurations · 65 within individual resource limits · buffer = 256 points · 1,000 iterations\nLatency = maximum HLS cycle estimate at 150 MHz. Utilization = average DSP, BRAM, LUT and FF percentage.\nSynthesis estimates, not board measurements; platform overhead and routed feasibility are not included.',fontsize=11,color='#65737d',linespacing=1.5)
for ext in ['png','pdf','svg']:fig.savefig(r/f'pareto_labeled.{ext}',dpi=200,bbox_inches='tight',facecolor='white')
print(r/'pareto_labeled.png')
