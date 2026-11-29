import csv,json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
rows=sorted(json.load(open('results.json')),key=lambda r:(r['P_POINT'],r['P_CENTROID'],r['P_DIMENSION']))
x=lambda r:r['latency_max_ms_150MHz']
y=lambda r:r['mean_utilization_percent']
good=[r for r in rows if r['status']=='synthesized']
ok=[r for r in good if r['within_resource_limits'] and float(r['estimated_period_ns'])<=1000/150]
front=[r for r in ok if not any(x(b)<=x(r) and y(b)<=y(r) and (x(b)<x(r) or y(b)<y(r)) for b in ok)]
front.sort(key=x)
tag=lambda r:'/'.join(str(r[k]) for k in ('P_POINT','P_CENTROID','P_DIMENSION'))
for r in rows:r.update(passes_screen=r in ok,pareto=r in front)
with open('summary.csv','w') as f:
 w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rows for k in r)));w.writeheader();w.writerows(rows)
fig,(a,t)=plt.subplots(1,2,figsize=(12,6),gridspec_kw={'width_ratios':[3,1]});t.axis('off')
for subset,color,m,name in [(ok,'#aab6bf','o','Passes fit and clock screens'),([r for r in good if r not in ok],'#b67144','x','Outside fit or clock screen')]:
 a.scatter(list(map(x,subset)),list(map(y,subset)),c=color,marker=m,label=name)
a.plot(list(map(x,front)),list(map(y,front)),'o--',color='#135d83',label='Pareto frontier');a.set(xscale='log',xlabel='Estimated latency at 150 MHz (ms, log scale)',ylabel='Mean DSP / BRAM / LUT / FF utilization (%)',title='Latency versus FPGA resource use · 1,024-point buffer');a.legend(fontsize=8);a.grid(alpha=.18)
t.text(0,.98,'Frontier, fastest first\nPoint / centroid / dimension',va='top',weight='bold');t.text(0,.87,'\n'.join(f'{tag(r):>8}    {x(r):8,.1f} ms' for r in front),va='top',family='monospace',fontsize=9)
fig.tight_layout();fig.savefig('pareto.png',dpi=160)
fig,axes=plt.subplots(1,3,figsize=(14,4.5),sharey=True)
keys=['P_POINT','P_CENTROID','P_DIMENSION']
for i,a in enumerate(axes):
 other=[k for k in keys if k!=keys[i]]
 for pair in [(1,1),(2,2),(4,4),((8,16) if i==0 else (1,16) if i==1 else (1,8))]:
  sub=sorted([r for r in ok if tuple(r[k] for k in other)==pair],key=lambda r:r[keys[i]])
  if len(sub)>=2:a.plot([r[keys[i]] for r in sub],list(map(x,sub)),'o-',label='/'.join(map(str,pair)))
 a.set(xscale='log',yscale='log',xlabel=['Point lanes','Centroid lanes','Dimension lanes'][i]);a.set_xticks([1,2,4,8,16],labels=['1','2','4','8','16']);a.legend(title='Fixed '+ '/'.join(k[2:].lower() for k in other),fontsize=8,title_fontsize=8);a.grid(alpha=.2)
axes[0].set_ylabel('Estimated latency (ms, log scale)');fig.suptitle('Change one lane count at a time · designs passing both screens');fig.tight_layout();fig.savefig('lanes.png',dpi=160)
print(len(rows),len(ok),[(tag(r),round(x(r),2)) for r in front])
