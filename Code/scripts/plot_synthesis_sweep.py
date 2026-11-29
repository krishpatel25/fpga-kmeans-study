#!/usr/bin/env python3
"""Plot report estimates, not measured board latency or physical silicon area."""
import os
os.environ.setdefault('MPLCONFIGDIR','/tmp/kmeans-matplotlib')
import csv,json,sys
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
root=Path(sys.argv[1]); rows=[json.loads(p.read_text()) for p in sorted(root.glob('p*/result.json'))]
valid=[r for r in rows if r['status']=='synthesized' and 'latency_max_ms_150MHz' in r]
if not valid: raise SystemExit('No numeric synthesis estimates to plot')
keys=list(dict.fromkeys(k for r in rows for k in r))
with (root/'summary.csv').open('w') as f:
 w=csv.DictWriter(f,fieldnames=keys);w.writeheader();w.writerows(rows)
feasible=[r for r in valid if r['within_resource_limits']]
front=[r for r in feasible if not any(s['latency_max_ms_150MHz']<=r['latency_max_ms_150MHz'] and s['mean_utilization_percent']<=r['mean_utilization_percent'] and (s['latency_max_ms_150MHz']<r['latency_max_ms_150MHz'] or s['mean_utilization_percent']<r['mean_utilization_percent']) for s in feasible)]
front.sort(key=lambda r:r['latency_max_ms_150MHz'])
(root/'pareto.json').write_text(json.dumps(front,indent=2))
plt.rcParams.update({'font.size':11,'axes.spines.top':False,'axes.spines.right':False})
fig,ax=plt.subplots(figsize=(10,6.3))
fig.subplots_adjust(left=.10,right=.97,top=.90,bottom=.23)
for pp,color in zip([1,2,4,8,16],['#27649a','#16877a','#c18423','#8059a4','#be5264']):
 rr=[r for r in feasible if r['P_POINT']==pp]
 ax.scatter([r['latency_max_ms_150MHz'] for r in rr],[r['mean_utilization_percent'] for r in rr],label=f'{pp} point lane(s)',color=color,s=38,alpha=.8)
bad=[r for r in valid if not r['within_resource_limits']]
ax.scatter([r['latency_max_ms_150MHz'] for r in bad],[r['mean_utilization_percent'] for r in bad],marker='x',color='#999999',label='Exceeds a device resource',s=36)
ax.plot([r['latency_max_ms_150MHz'] for r in front],[r['mean_utilization_percent'] for r in front],ls='--',color='#242424',lw=1.2,label='Estimated Pareto frontier')
ax.set(xlabel='HLS maximum latency estimate at 150 MHz (ms)',ylabel='Mean resource utilization (%)',title='K-means synthesis: latency vs. resource utilization')
ax.grid(alpha=.15);ax.legend(fontsize=8)
fig.text(.5,.035,'Fixed source snapshot, L=1000, buffer=256. Mean of DSP/BRAM/LUT/FF utilization.\nHLS runtime-bound estimates; excludes host overhead. Resource fit does not prove routed feasibility.',ha='center',fontsize=9,color='#555555')
for ext in ['png','svg','pdf']:fig.savefig(root/f'latency_vs_resources.{ext}',dpi=200,bbox_inches='tight')
ax.set_xscale('log')
fig.savefig(root/'latency_vs_resources_log.png',dpi=200,bbox_inches='tight')
# A separate view keeps oversized configurations from obscuring the useful range.
fig2,ax2=plt.subplots(figsize=(10,6.3))
fig2.subplots_adjust(left=.10,right=.97,top=.90,bottom=.23)
for pp,color in zip([1,2,4,8,16],['#27649a','#16877a','#c18423','#8059a4','#be5264']):
 rr=[r for r in feasible if r['P_POINT']==pp]
 if rr: ax2.scatter([r['latency_max_ms_150MHz'] for r in rr],[r['mean_utilization_percent'] for r in rr],label=f'{pp} point lane(s)',color=color,s=38,alpha=.8)
ax2.plot([r['latency_max_ms_150MHz'] for r in front],[r['mean_utilization_percent'] for r in front],ls='--',color='#242424',lw=1.2,label='Estimated Pareto frontier')
ax2.set(xscale='log',xlabel='HLS maximum latency estimate at 150 MHz (ms, log scale)',ylabel='Mean resource utilization (%)',title='K-means: configurations within HLS resource limits')
ax2.grid(alpha=.15);ax2.legend(fontsize=8)
fig2.text(.5,.035,'L=1000; buffer=256. Mean of DSP/BRAM/LUT/FF percentages.\nSynthesis estimates only; excludes host overhead and platform resource cost.',ha='center',fontsize=9,color='#555555')
for ext in ['png','svg','pdf']: fig2.savefig(root/f'latency_vs_resources_feasible.{ext}',dpi=200,bbox_inches='tight')
fig,axes=plt.subplots(2,2,figsize=(10,7),layout='constrained')
for ax,res in zip(axes.flat,['DSP','BRAM_18K','LUT','FF']):
 ax.scatter([r['latency_max_ms_150MHz'] for r in valid],[r[res+'_percent'] for r in valid],s=20,color='#27649a')
 ax.axhline(100,color='#b34b45',ls='--',lw=1);ax.set(xlabel='HLS maximum latency at 150 MHz (ms)',ylabel=res+' utilization (%)');ax.grid(alpha=.15)
fig.suptitle('Individual resource constraints — HLS estimates')
fig.savefig(root/'individual_resources.png',dpi=200)
print(f'{len(rows)} results; {len(valid)} numeric estimates; {len(feasible)} within resource limits; {len(front)} Pareto configurations')
