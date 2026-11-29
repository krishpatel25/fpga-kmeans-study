import os
os.environ['MPLCONFIGDIR']='/tmp/kmeans-matplotlib'
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import ScalarFormatter
from pathlib import Path
import csv,json,re,hashlib
r=Path(__file__).resolve().parents[1]/'reports/small_sweep_20261122'
rows=list(csv.DictReader((r/'summary.csv').open()))
assert len(rows)==16 and all(x['status']=='synthesized' for x in rows)
for x in rows:
 x['meets_nominal_6_6ns_HLS_target']=float(x['estimated_period_ns'])<=6.6
 x['latency_per_iteration_ms_estimate']=float(x['latency_max_ms_150MHz'])/1000
keys=list(rows[0])
with (r/'summary.csv').open('w') as f:
 w=csv.DictWriter(f,fieldnames=keys);w.writeheader();w.writerows(rows)
ok=[x for x in rows if x['within_resource_limits']=='True' and x['meets_nominal_6_6ns_HLS_target']]
xx=lambda x:float(x['latency_max_ms_150MHz']); yy=lambda x:float(x['mean_utilization_percent'])
front=[x for x in ok if not any(xx(z)<=xx(x) and yy(z)<=yy(x) and (xx(z)<xx(x) or yy(z)<yy(x)) for z in ok)]
front.sort(key=xx)
lab=lambda x:'/'.join(x[k] for k in ['P_POINT','P_CENTROID','P_DIMENSION'])
plt.rcParams.update({'font.size':12,'axes.spines.top':False,'axes.spines.right':False})
fig,(ax,bx)=plt.subplots(1,2,figsize=(16,7));fig.subplots_adjust(left=.07,right=.98,top=.84,bottom=.24,wspace=.28)
base=sorted([x for x in rows if x['P_CENTROID']=='1' and x['P_DIMENSION']=='1'],key=lambda x:int(x['P_POINT']))
ax.plot([int(x['P_POINT']) for x in base],[xx(x)/1000 for x in base],'o-',color='#28658e',lw=2)
for x in base:ax.annotate(f'{xx(x)/1000:.2f} s',(int(x['P_POINT']),xx(x)/1000),xytext=(8,8),textcoords='offset points',fontsize=12)
ax.set(xlabel='Point lanes (centroid = 1, dimension = 1)',ylabel='Estimated total latency (seconds)',title='Point parallelism now scales',ylim=(0,10),xlim=(.6,9));ax.set_xticks([1,2,4,8]);ax.grid(alpha=.18)
bx.scatter([xx(x) for x in ok],[yy(x) for x in ok],c='#b6c1ca',s=55,label='Meets resource + nominal HLS timing checks')
bad=[x for x in rows if not x['meets_nominal_6_6ns_HLS_target']]
bx.scatter([xx(x) for x in bad],[yy(x) for x in bad],marker='x',s=90,c='#c4782c',label='HLS timing risk (8.761 ns)')
bx.plot([xx(x) for x in front],[yy(x) for x in front],'o--',c='#28658e',label='Estimated Pareto frontier')
for i,x in enumerate(front):
 bx.annotate(lab(x),(xx(x),yy(x)),xytext=({'1/2/8':(-54,14),'2/2/2':(10,-2),'1/1/1':(-32,-18)}.get(lab(x),(9,8 if i%2==0 else -19))),textcoords='offset points',fontsize=10,color='#214861')
bx.set(xscale='log',xlabel='Estimated total latency (ms, log scale)',ylabel='Mean resource utilization (%)',title='Latency / resource trade-off',xlim=(95,13000),ylim=(9,65));bx.grid(alpha=.18);bx.legend(fontsize=8,loc='upper right')
fig.suptitle('Updated K-means kernel — small synthesis sweep',fontsize=21,fontweight='bold')
fig.text(.07,.075,'16 configurations · 8 concurrent jobs · N=8192, K=8, D=16, L=1000 · buffer=256\nLatency: maximum reported cycles at 150 MHz, not board measurements. Orange points assume a clock they did not meet in HLS.\nUtilization: mean DSP/BRAM/LUT/FF percentage. Kernel-only estimates; implementation timing and platform overhead remain unverified.',fontsize=10,color='#61707b',linespacing=1.5)
for ext in ['png','pdf','svg']:fig.savefig(r/f'small_sweep.{ext}',dpi=180,bbox_inches='tight')
lines=['# Updated K-means: 16-configuration synthesis sweep','', 'Completed November 22, 2026, on ECE010 with eight simultaneous jobs. All 16 syntheses succeeded and fit raw device resource capacities. 13 pass the nominal 6.6 ns HLS timing check; 3 estimate 8.761 ns. No physical builds or board tests were performed.','', '## Findings','', '- At centroid=dimension=1, point lanes 1/2/4/8 reduce estimated total latency from 8.538/4.333/2.230/1.179 seconds: approximately 1.00x/1.97x/3.83x/7.24x speedup.', '- 1/8/16 remains a strong area/performance choice: about 129 ms and 40.6% mean utilization. 2/8/16 is only about 0.17% faster and costs 57.4% mean utilization.', '- Timing risks: 1/4/4, 2/4/4, 1/4/8. Their 150 MHz latency projections are conditional, not validated operating points.', '- Full dimension parallelism can cause additional HLS loop transformations; parameter values alone do not describe all inferred hardware.','', '## All results','', '| Point / centroid / dimension | Max cycles | Latency at 150 MHz (ms) | DSP | BRAM18K | LUT | FF | Mean utilization | Estimated period (ns) | Timing check |','|---|---:|---:|---:|---:|---:|---:|---:|---:|---|']
for x in sorted(rows,key=xx):lines.append(f"| {lab(x)} | {x['latency_max_cycles']} | {xx(x):.3f} | {x['DSP']} | {x['BRAM_18K']} | {x['LUT']} | {x['FF']} | {yy(x):.1f}% | {x['estimated_period_ns']} | {'Pass (HLS only)' if x['meets_nominal_6_6ns_HLS_target'] else 'Risk'} |")
lines+=['','## Evidence and limits','', 'Each configuration directory contains the exact Tcl settings, synthesis log, JSON metrics, and copied XML/text synthesis reports. src/ and source_sha256.json preserve the run source. All runs use the same frozen source, 1000 iterations and 256-point buffer.','', 'Correctness evidence is the eight-configuration independent-reference C matrix from the preceding scheduling fix, tested at six iterations. This sweep is synthesis only and does not add correctness evidence for every selected configuration. Historical November 10 plots describe the earlier implementation and are kept separately.','', 'Mean utilization is an aggregate comparison metric, not physical area or a substitute for individual resource constraints. Runtime loop annotations govern HLS latency estimates. No conclusion here guarantees routed timing, memory bandwidth, or board performance.']
(r/'REPORT.md').write_text('\n'.join(lines)+'\n')
print('Saved report, 16-row CSV, PNG/PDF/SVG. Pareto:',[lab(x) for x in front])
