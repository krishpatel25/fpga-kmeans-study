import csv,itertools,collections,statistics
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
read=lambda f:list(csv.DictReader(open(f)))
lane=['P_POINT','P_CENTROID','P_DIMENSION']; names=['Point lanes','Centroid lanes','Dimension lanes','Buffer capacity (points)']
resources={'BRAM':'BRAM_18K_percent','DSP':'DSP_percent','FF':'FF_percent','LUT':'LUT_percent'}
configs={tuple(int(r[k]) for k in lane)+(int(r['BUFFER_POINTS']),):r for r in read('baseline256.csv')+read('summary.csv')}
fig,axes=plt.subplots(4,4,figsize=(15,10),sharey=True); stats=[]
for i,(res,col) in enumerate(resources.items()):
 for j,ax in enumerate(axes[i]):
  groups=collections.defaultdict(list)
  for key,r in configs.items():
   if j<3 and key[3]!=1024:continue
   groups[key[:j]+key[j+1:]].append((key[j],float(r[col]),r['passes_screen']=='False' if 'passes_screen' in r else float(r['estimated_period_ns'])>1000/150))
  ds=[]
  for g in groups.values():
   g.sort();xs,ys,miss=zip(*g)
   ds.extend(b[1]-a[1] for a,b in zip(g,g[1:]) if j==3 or b[0]==2*a[0])
   ax.plot(xs,ys,color='#316c8c',alpha=.28,lw=1,marker='.',ms=4)
   ax.scatter([x for x,m in zip(xs,miss) if m],[y for y,m in zip(ys,miss) if m],color='#b95726',s=9,zorder=3)
  ax.set_xscale('log',base=2); ticks=sorted({x for g in groups.values() for x,_,_ in g});ax.set_xticks(ticks,labels=ticks);ax.set_ylim(-3,103);ax.grid(axis='y',alpha=.18)
  if i==0:ax.set_title(names[j])
  if j==0:ax.set_ylabel(res+' used (%)')
  stats.append([res,names[j],len(ds),round(statistics.median(ds),2),round(min(ds),2),round(max(ds),2)])
fig.suptitle('FPGA resource use across matched K-means configurations',fontsize=17)
fig.legend(handles=[Line2D([],[],color='#316c8c',label='Same other knob settings'),Line2D([],[],color='#b95726',marker='o',ls='',label='HLS clock estimate misses 150 MHz')],loc='lower center',ncol=2)
fig.tight_layout(rect=(0,.04,1,.96));fig.savefig('resource_matrix.png',dpi=180)
with open('resource_changes.csv','w') as f:
 w=csv.writer(f);w.writerow(['resource','knob','matched_pairs','median_change_pp','min_change_pp','max_change_pp']);w.writerows(stats)
print(stats)
rows=read('summary.csv');print(collections.Counter(max(resources,key=lambda k:float(r[resources[k]])) for r in rows))
for k,c in resources.items():
 r=max(rows,key=lambda r:float(r[c]));print(k,r['configuration'],r[c])
print(collections.Counter(r['P_CENTROID'] for r in rows if r['passes_screen']=='False'))
