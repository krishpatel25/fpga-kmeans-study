"""Run once inside a fresh experiment directory with Vitis 2023.2 on PATH."""
import os
import signal
import concurrent.futures as cf
import csv, hashlib, itertools, json, shutil, subprocess, tempfile
from pathlib import Path
import xml.etree.ElementTree as ET
root=Path(__file__).resolve().parent
source=root/'src'
clocks=[(2,75),(3,100),(0,150),(4,200),(1,300),(5,400),(6,600)]
lanes=list(itertools.product([1,2,4,8],[1,2,4,8],[1,2,4,8,16],[256,1024,2048]))
def run_synthesis(command, directory, log, timeout=3600):
    # The Vitis shell launcher spawns an engine. Give this trial its own group.
    with subprocess.Popen(command, cwd=directory, stdout=log,
                          stderr=subprocess.STDOUT, start_new_session=True) as child:
        try:
            return child.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(child.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            child.wait()
            return 124


def trial(cfg,index):
 p,k,d,b=cfg; cid,mhz=clocks[index];out=root/'runs'/('p%d_k%d_d%d_b%d_f%d'%(p,k,d,b,mhz));out.mkdir(parents=True,exist_ok=True)
 path=out/'result.json'
 if path.exists():return json.loads(path.read_text())
 period=1000./mhz
 with tempfile.TemporaryDirectory(dir=str(out)) as tmp:
  flags='-DP_POINT=%d -DP_CENTROID=%d -DP_DIMENSION=%d -DBUFFER_POINTS=%d'%cfg
  script='open_project {'+tmp+'/hls}\nset_top lloyds_algorithm_top\n'
  for name in ('lloyds_algorithm_top.cpp','lloyds_algorithm_util.cpp'):script+='add_files {%s} -cflags {%s}\n'%(source/name,flags)
  script+='open_solution solution -flow_target vitis\nset_part {xczu3eg-sbva484-1-i}\ncreate_clock -period %.8f -name default\nset_clock_uncertainty 27%%\ncsynth_design\nexit\n'%period
  (out/'run.tcl').write_text(script)
  with (out/'synthesis.log').open('w') as log:
   rc=run_synthesis(['vitis_hls','-f',str(out/'run.tcl')],tmp,log)
  row=dict(point=p,centroid=k,dimension=d,buffer=b,clock_id=cid,MHz=mhz,exit_code=rc,status='error')
  report=Path(tmp)/'hls/solution/syn/report'
  if not rc and (report/'lloyds_algorithm_top_csynth.xml').is_file():
   shutil.copytree(str(report),str(out/'reports'));x=ET.parse(report/'lloyds_algorithm_top_csynth.xml')
   cycles=int(x.findtext('.//Worst-caseLatency'));est=float(x.findtext('.//EstimatedClockPeriod'))
   for res in ('DSP','LUT','FF','BRAM_18K'):
    row[res]=100*int(x.findtext('.//Resources/'+res))/int(x.findtext('.//AvailableResources/'+res))
   peak=max(row[r] for r in ('DSP','LUT','FF','BRAM_18K'))
   row.update(status='synthesized',cycles=cycles,estimated_ns=est,peak_percent=peak,fit=peak<=100,clock_pass=est<=period,ms=cycles/(mhz*1000))
  path.write_text(json.dumps(row));return row
def passes(row):return row['status']=='synthesized' and row['fit'] and row['clock_pass']
def search(cfg):
 lo,hi=0,6
 while lo<=hi:
  mid=(lo+hi)//2;r=trial(cfg,mid)
  if passes(r):lo=mid+1
  else:hi=mid-1
 # Verify every skipped setting: resynthesis can change area, cycles and timing nonmonotonically.
 for idx in range(7):trial(cfg,idx)
def phase(fn):
 with cf.ThreadPoolExecutor(max_workers=8) as pool:
  for i,f in enumerate(cf.as_completed([pool.submit(fn,c) for c in lanes]),1):
   f.result();print(i,'/300 designs',flush=True)
if __name__=='__main__':
 phase(lambda cfg:trial(cfg,2))
 print('150 MHz slice complete',flush=True)
 phase(search)
 rows=[json.loads(f.read_text()) for f in sorted(root.glob('runs/*/result.json'))]
 with (root/'summary.csv').open('w') as f:
  w=csv.DictWriter(f,list(dict.fromkeys(k for r in rows for k in r)));w.writeheader();w.writerows(rows)
 print('Finished',len(rows),'trials',flush=True)
