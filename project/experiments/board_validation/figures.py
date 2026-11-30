from pathlib import Path
import csv
from statistics import median
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import ScalarFormatter
from analyze import summarize, fields

here=Path(__file__).resolve().parent
rows=[dict(zip(fields,row)) for row in summarize()]
by_name={}
for row in rows:
    key=row['configuration']
    by_name.setdefault(key,[]).append(row)
def session(row):
    return here.parents[1]/'all the runs'/row['configuration']/row['session']
# For paired comparisons prefer the MPV board campaign when a new repeat exists.
sel=[next((r for r in group if (session(r)/'boot_id.txt').exists()),group[0]) for group in by_name.values()]
sel.sort(key=lambda r:r['board_median_ms'])
def label(r):
    return '/'.join(k[1:] for k in r['configuration'].split('_')[:3])
fig,ax=plt.subplots(figsize=(9,5))
for i,r in enumerate(sel):
    h=r['hls_ms']; m=r['board_median_ms']
    ax.plot([h,m],[i,i],color='#9faeb3',lw=2)
    ax.scatter(h,i,facecolor='white',edgecolor='#63737c',zorder=3,label='HLS estimate' if i==0 else None)
    ax.scatter(m,i,color='#186d70',zorder=4,label='FPGA median' if i==0 else None)
    ax.text(max(h,m)*1.08,i,f'{m:,.1f} ms',va='center',fontsize=9)
ax.set_xscale('log');ax.set_xlim(30,8500);ax.set_xticks([50,100,200,500,1000,2000,5000]);ax.xaxis.set_major_formatter(ScalarFormatter())
ax.set_yticks(range(len(sel)),[f"{label(r)}   ·   {r['clock_MHz']} MHz" for r in sel]);ax.invert_yaxis();ax.set_xlabel('Kernel latency in milliseconds (log scale)');ax.set_title('K-means on the Ultra96-V2',loc='left')
ax.legend(loc='lower right');ax.grid(axis='x',alpha=.18);fig.tight_layout();fig.savefig(here/'measured_latency.png',dpi=180);plt.close(fig)
front=[r for r in sel if not any(s['board_median_ms']<=r['board_median_ms'] and s['routed_peak_user_budget_pct']<=r['routed_peak_user_budget_pct'] and (s['board_median_ms']<r['board_median_ms'] or s['routed_peak_user_budget_pct']<r['routed_peak_user_budget_pct']) for s in sel)]
fig,ax=plt.subplots(figsize=(9.5,5))
ax.plot([r['board_median_ms'] for r in front],[r['routed_peak_user_budget_pct'] for r in front],'--',color='#258187',alpha=.65)
for i,r in enumerate(sel):
    x=r['board_median_ms']; y=r['routed_peak_user_budget_pct']
    ax.scatter(x,y,color='#176c71' if r in front else '#7d858a',s=38,zorder=3)
    ax.annotate(label(r),(x,y),xytext=(5,7 if i%2==0 else -13),textcoords='offset points',fontsize=9)
ax.set_xscale('log');ax.set_xlim(75,6400);ax.set_ylim(0,82);ax.set_xlabel('Median FPGA kernel latency (ms, log scale)');ax.set_ylabel('Peak routed kernel use (% of user budget)');ax.set_title('Measured trade-offs across the selected designs',loc='left');ax.grid(alpha=.18);fig.tight_layout();fig.savefig(here/'measured_pareto.png',dpi=180);plt.close(fig)
with (here/'measured_grid.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=fields+['measured_pareto']);w.writeheader()
    for r in sel:w.writerow(dict(r,measured_pareto=r in front))
