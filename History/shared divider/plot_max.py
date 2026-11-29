import csv,json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
rows=sorted(json.load(open('results.json')),key=lambda r:(r['P_POINT'],r['P_CENTROID'],r['P_DIMENSION']))
x=lambda r:r['latency_max_ms_150MHz']
resources=['DSP','BRAM_18K','LUT','FF']
for r in rows:
 r['peak_resource']=max(resources,key=lambda k:r[k+'_percent'])
 r['max_utilization_percent']=r[r['peak_resource']+'_percent']
y=lambda r:r['max_utilization_percent']
good=[r for r in rows if r['status']=='synthesized']
ok=[r for r in good if r['within_resource_limits'] and float(r['estimated_period_ns'])<=1000/150]
front=[r for r in ok if not any(x(b)<=x(r) and y(b)<=y(r) and (x(b)<x(r) or y(b)<y(r)) for b in ok)]
front.sort(key=x)
tag=lambda r:'/'.join(str(r[k]) for k in ('P_POINT','P_CENTROID','P_DIMENSION'))
for r in rows:r.update(passes_screen=r in ok,pareto=r in front)
with open('summary_max.csv','w') as f:
 w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rows for k in r)));w.writeheader();w.writerows(rows)
fig,(a,t)=plt.subplots(1,2,figsize=(12,6),gridspec_kw={'width_ratios':[3,1]});t.axis('off')
for subset,color,m,name in [(ok,'#aab6bf','o','Passes fit and clock screens'),([r for r in good if r not in ok],'#b67144','x','Outside fit or clock screen')]:
 a.scatter(list(map(x,subset)),list(map(y,subset)),c=color,marker=m,label=name)
a.plot(list(map(x,front)),list(map(y,front)),'o--',color='#135d83',label='Pareto frontier');a.set(xscale='log',xlabel='Estimated latency at 150 MHz (ms, log scale)',ylabel='Maximum resource utilization (%)',title='Shared-divider Pareto frontier · 1,024-point buffer');a.legend(fontsize=8);a.grid(alpha=.18)
t.text(0,.98,'Frontier, fastest first\nPoint / centroid / dimension',va='top',weight='bold');t.text(0,.87,'\n'.join(f'{tag(r):>8}    {x(r):8,.1f} ms' for r in front),va='top',family='monospace',fontsize=9)
fig.tight_layout();fig.savefig('pareto_max.png',dpi=160)

print(len(front),[(tag(r),x(r),y(r)) for r in front[:6]])
