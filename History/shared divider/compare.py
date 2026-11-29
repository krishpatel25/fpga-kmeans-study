import csv,json,tarfile,re,collections,statistics
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
rows=list(csv.DictReader(open('summary.csv')));old={r['configuration']:r for r in csv.DictReader(open('../pendigits_b1024/summary.csv'))}
with tarfile.open('raw.tgz') as t:
 counts=collections.Counter()
 for m in t:
  if m.name.endswith('_csynth.rpt'):
   counts[m.name.split('/')[0]]+=len(re.findall(rb'^\s*\|sdiv_.*?_U\d+\s*\|',t.extractfile(m).read(),re.M))
assert len(rows)==65 and {r['configuration'] for r in rows}==set(old)
for r in rows:
 b=old[r['configuration']];r['signed_divider_instances']=counts[r['configuration']];r['old_LUT']=b['LUT'];r['LUT_saved']=int(b['LUT'])-int(r['LUT']);r['latency_change_pct']=100*(float(r['latency_max_ms_150MHz'])/float(b['latency_max_ms_150MHz'])-1)
with open('comparison.csv','w') as f:
 w=csv.DictWriter(f,rows[0]);w.writeheader();w.writerows(rows)
fig,axes=plt.subplots(4,3,figsize=(12,10),sharey=True)
for i,res in enumerate(['BRAM_18K','DSP','FF','LUT']):
 for j,knob in enumerate(['P_POINT','P_CENTROID','P_DIMENSION']):
  ax=axes[i,j];groups=collections.defaultdict(list)
  for r in rows:
   g=tuple(r[k] for k in ['P_POINT','P_CENTROID','P_DIMENSION'] if k!=knob);groups[g].append((int(r[knob]),float(r[res+'_percent'])))
  for g in groups.values():
   x,y=zip(*sorted(g));ax.plot(x,y,'.-',color='#22668a',alpha=.35)
  ax.set_xscale('log',base=2);ticks=sorted({int(r[knob]) for r in rows});ax.set_xticks(ticks,labels=ticks);ax.set_ylim(-3,max(103,max(float(r[res+'_percent']) for r in rows)+3));ax.grid(alpha=.14)
  if not j:ax.set_ylabel(res+' used (%)')
  if not i:ax.set_title(knob[2:].capitalize()+' lanes')
fig.suptitle('Shared-divider resource use · each line holds the other two lane counts fixed');fig.tight_layout();fig.savefig('resources.png',dpi=165)
print('dividers',collections.Counter(counts.values()),'median LUTs saved',statistics.median(r['LUT_saved'] for r in rows),'clock and resource pass',sum(r['passes_screen']=='True' for r in rows))
for r in sorted(rows,key=lambda r:float(r['latency_max_ms_150MHz']))[:3]:print(r['configuration'],r['latency_max_ms_150MHz'],r['LUT'],r['passes_screen'])
