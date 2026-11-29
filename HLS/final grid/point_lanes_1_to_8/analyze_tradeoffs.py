"""Fixed-buffer Pendigits study. Run directly, or pass three lane counts for a prediction."""
import csv
import sys
from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt
from sklearn.ensemble import ExtraTreesRegressor
from sklearn.model_selection import LeaveOneOut, cross_val_predict

root = Path(__file__).resolve().parent
resources = ['DSP', 'LUT', 'FF', 'BRAM_18K']
targets = ['ms'] + resources
with (root / 'results.csv').open() as f:
    rows = [r for r in csv.DictReader(f) if r['buffer'] == '1024' and r['clock_pass'] == 'True']
def key(r):
    return tuple(int(r[n]) for n in ('point', 'centroid', 'dimension'))
best = {}
for r in sorted(rows, key=lambda r: float(r['ms'])):
    if r['fit'] == 'True':
        best.setdefault(key(r), r)
keys = sorted(best)
def features(config):
    p,c,d = np.log2(config)
    return [p,c,d,p+c,p+d,c+d,p+c+d,int(c==3),int(d==4)]
X = [features(k) for k in keys]
Y = np.array([[float(best[k][t]) for t in targets] for k in keys])
model = ExtraTreesRegressor(n_estimators=100, random_state=42, max_features=1.0)
def fit_predict(config):
    model.fit(X,np.log(Y))
    return np.exp(model.predict([features(config)]))[0]
if len(sys.argv)>1:
    config = tuple(map(int,sys.argv[1:]))
    if len(config)!=3 or any(v not in allowed for v,allowed in zip(config,([1,2,4,8],[1,2,4,8],[1,2,4,8,16]))):
        sys.exit('Expected point, centroid, dimension lane counts within the study grid.')
    print('Conditional prediction for a passing build. Feasibility requires synthesis.')
    print(dict(zip(targets,fit_predict(config))))
    sys.exit()
plt.rcParams.update({'axes.spines.top':False,'axes.spines.right':False,'font.size':10})
def save(fig,name):
    fig.savefig(root/name,dpi=175,bbox_inches='tight')
    plt.close(fig)
baseline = min(Y[:,0])
fig,axes=plt.subplots(1,4,figsize=(12,3.4),sharey=True,layout='constrained')
for ax,res in zip(axes,resources):
    candidates = [r for r in rows if all(float(r[j])<=100 for j in resources if j!=res)]
    breaks=sorted({100.,200.}|{float(r[res]) for r in candidates if 100<float(r[res])<=200})
    fastest=[min(float(r['ms']) for r in candidates if float(r[res])<=b) for b in breaks]
    ax.step(breaks,fastest,where='post',lw=2.6,color='#187369')
    ax.set(title=res.replace('BRAM_18K','BRAM'),xticks=[100,150,200],ylim=(25,47))
    ax.grid(axis='y',alpha=.2)
    if min(fastest)<baseline:
        ax.annotate(f'{min(fastest):.2f} ms', (breaks[-1],min(fastest)),xytext=(-4,7),textcoords='offset points',ha='right')
    else: ax.text(149,baseline+1,f'{baseline:.2f} ms',ha='center')
axes[0].set_ylabel('Fastest estimated latency (ms)')
fig.supxlabel('Available capacity of the selected resource (% of current FPGA)')
fig.suptitle('Increasing one resource at a time • existing HLS schedules',weight='bold')
save(fig,'resource_upgrade.png')
names=['Point','Centroid','Dimension']
pairs=[]
for i,name in enumerate(names):
    changes=[]
    for k,r in best.items():
        neighbor=list(k);neighbor[i]*=2
        s=best.get(tuple(neighbor))
        if s is None: continue
        t,u=float(r['ms']),float(r['peak_percent'])
        v,w=float(s['ms']),float(s['peak_percent'])
        changes.append([100*(1-v/t),w-u,100*(1-v*w/(t*u))])
    pairs.append(np.array(changes))
    print(name,len(changes),np.median(changes,axis=0))
fig,axes=plt.subplots(1,3,figsize=(13,4),layout='constrained')
for j,(ax,title) in enumerate(zip(axes,['Latency reduction (%)','Peak utilization increase (pp)','Latency × peak utilization reduction (%)'])):
    for i,a in enumerate(pairs):
        data=a[:,j]
        ax.scatter(i+np.random.default_rng(i).uniform(-.18,.18,len(data)),data,s=14,color='#498293',alpha=.45)
        med=np.median(data);ax.plot([i-.24,i+.24],[med]*2,lw=3,color='#142f40')
    ax.set(xticks=range(3),xticklabels=names,title=title);ax.axhline(0,color='#777',lw=.8);ax.grid(axis='y',alpha=.15)
fig.suptitle('Effect of doubling one lane count • dots are matched pairs, bars are medians',weight='bold')
save(fig,'lane_tradeoffs.png')
pred=np.exp(cross_val_predict(model,X,np.log(Y),cv=LeaveOneOut()))
fig,axes=plt.subplots(1,5,figsize=(15,3.6),layout='constrained')
for j,(t,ax) in enumerate(zip(targets,axes)):
    a=Y[:,j];b=pred[:,j];lo=min(min(a),min(b));hi=max(max(a),max(b))
    ax.scatter(a,b,s=17,alpha=.7,color='#247488');ax.plot([lo,hi],[lo,hi],'--',color='#777',lw=1)
    if j==0:
        ax.set(xscale='log',yscale='log')
        metric=f'Median error {np.median(abs(b/a-1))*100:.1f}%'
    else:metric=f'MAE {np.mean(abs(a-b)):.1f} pp'
    ax.set_title(('Latency (ms)' if j==0 else t.replace('BRAM_18K','BRAM')+' (%)')+'\n'+metric)
    print(t,metric)
axes[0].set_ylabel('Model prediction')
fig.supxlabel('Held-out synthesis result');fig.suptitle('Predicting a new lane combination • one held out at a time',weight='bold')
save(fig,'prediction_accuracy.png')
with (root/'heldout_predictions.csv').open('w') as f:
    writer=csv.writer(f);writer.writerow(['point','centroid','dimension']+[prefix+t for prefix in ('hls_','pred_') for t in targets])
    for k,a,b in zip(keys,Y,pred):writer.writerow([*k,*a,*b])
print('best product',min(best,key=lambda k:float(best[k]['ms'])*float(best[k]['peak_percent'])))
