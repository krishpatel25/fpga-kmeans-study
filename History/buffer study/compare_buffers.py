import csv
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
key=lambda r:tuple(int(r[k]) for k in ('P_POINT','P_CENTROID','P_DIMENSION'))
old={key(r):r for r in csv.DictReader(open('baseline256.csv'))}
new=list(csv.DictReader(open('summary.csv')))
fig,ax=plt.subplots(figsize=(8,5))
for r in new:
 b=old[key(r)]
 if r['status']!='synthesized':continue
 x=float(b['latency_max_ms_150MHz']);y=float(r['latency_max_ms_150MHz'])
 r.update(latency_256_ms=x,reduction_percent=100*(1-y/x))
 ax.scatter(x,r['reduction_percent'],color='#17658a',alpha=.6)
ax.set(xscale='log',xlabel='Latency with 256-point buffer (ms, log scale)',ylabel='Latency reduction with 1,024-point buffer (%)',title='Same lanes, larger point buffer · 150 MHz estimates')
ax.axhline(0,color='gray',lw=.7);fig.tight_layout();fig.savefig('buffer_effect.png',dpi=180)
with open('comparison.csv','w') as f:
 w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in new for k in r)));w.writeheader();w.writerows(new)
