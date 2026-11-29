import os
os.environ['MPLCONFIGDIR']='/tmp/kmeans-matplotlib'
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import csv,json
from pathlib import Path
r=Path(__file__).resolve().parents[1]/'reports/sweep_20261110/snapshot_94'
f=json.loads((r/'pareto.json').read_text())
a=[x for x in csv.DictReader((r/'summary.csv').open()) if x['within_resource_limits']=='True']
plt.rcParams.update({'font.size':14,'axes.spines.top':False,'axes.spines.right':False})
fig,ax=plt.subplots(figsize=(20,12));fig.subplots_adjust(left=.075,right=.97,top=.86,bottom=.16)
ax.scatter([float(x['latency_max_ms_150MHz']) for x in a],[float(x['mean_utilization_percent']) for x in a],c='#cbd1d5',s=55,label='Other configurations within resource limits',zorder=2)
ax.plot([x['latency_max_ms_150MHz'] for x in f],[x['mean_utilization_percent'] for x in f],'--',c='#28658e',lw=2,label='Pareto frontier',zorder=3)
# All 15 frontier points on one linear scale. Labels spread into free space.
positions=[(1100,59),(1300,43),(3000,36),(3000,31),(3500,26.5),(3500,23.5),(4700,29.5),(5200,22),(6400,26),(6100,18),(7300,16),(9800,23),(9700,17),(9600,11),(11100,9)]
for row,xy in zip(f,positions):
 x=row['latency_max_ms_150MHz'];y=row['mean_utilization_percent']
 ax.scatter(x,y,s=100,c='#28658e',edgecolors='white',linewidths=1,zorder=4)
 label=f"{row['P_POINT']} / {row['P_CENTROID']} / {row['P_DIMENSION']}"
 ax.annotate(label,(x,y),xytext=xy,ha='center',va='center',fontweight='bold',fontsize=14,color='#214861',bbox=dict(boxstyle='round,pad=.3',fc='white',ec='#ccdbe5'),arrowprops=dict(arrowstyle='-',lw=1.2,color='#8196a5'),zorder=5)
# Highlight selected dominated configurations using actual CSV coordinates.
selected={'p2_k8_d8_b256':(2850,46),'p4_k1_d1_b256':(10300,32),'p2_k2_d2_b256':(7800,25),'p8_k1_d1_b256':(10300,39)}
for row in a:
 if row['configuration'] not in selected: continue
 x=float(row['latency_max_ms_150MHz']);y=float(row['mean_utilization_percent'])
 ax.scatter(x,y,s=135,c='#ce762d',edgecolors='white',linewidths=1,zorder=6)
 label=f"{row['P_POINT']} / {row['P_CENTROID']} / {row['P_DIMENSION']}"
 ax.annotate(label,(x,y),xytext=selected[row['configuration']],ha='center',va='center',fontweight='bold',fontsize=14,color='#98501d',bbox=dict(boxstyle='round,pad=.3',fc='#fff8f1',ec='#dfb88e'),arrowprops=dict(arrowstyle='-',lw=1.3,color='#c78b55'),zorder=6)
ax.scatter([],[],s=90,c='#ce762d',label='Highlighted non-Pareto configurations')
ax.set(xlim=(-250,11800),ylim=(6,64),xlabel='Estimated latency (ms)',ylabel='Mean resource utilization (%)')
ax.set_xticks(range(0,12001,1000));ax.set_yticks(range(10,65,5));ax.grid(alpha=.18)
ax.legend(loc='upper right',fontsize=12,frameon=False)
fig.text(.075,.95,'Pareto frontier and selected dominated configurations',fontsize=25,fontweight='bold',color='#22323e')
fig.text(.075,.905,'Configuration = point lanes / centroid lanes / dimension lanes   •   One shared linear scale',fontsize=15,color='#536573')
fig.text(.075,.055,'94-result snapshot; 65 configurations within HLS resource limits. Buffer: 256 points. Iterations: 1,000.\nLatency: maximum HLS cycle estimate at 150 MHz, not board measurements. Utilization: mean DSP / BRAM / LUT / FF percentages.\nOverlapping points retain their true locations; leader lines identify every Pareto configuration.',fontsize=11,color='#61707b',linespacing=1.5)
for ext in ['png','pdf','svg']:fig.savefig(r/f'pareto_with_dominated.{ext}',dpi=180,bbox_inches='tight')
