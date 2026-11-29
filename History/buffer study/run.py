#!/usr/bin/env python3
"""Isolated synthesis-only sweep. Does not touch IDE settings or latest links."""
import concurrent.futures as cf
import csv, hashlib, itertools, json, shutil, subprocess, sys, time
from pathlib import Path
import xml.etree.ElementTree as ET
root=Path(sys.argv[1]).resolve()
workers=int(sys.argv[2]) if len(sys.argv)>2 else 4
root.mkdir(parents=True,exist_ok=True)
source=root/'src'
if not source.exists(): shutil.copytree(Path.cwd()/'src',source)
(root/'source_sha256.json').write_text(json.dumps({p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in source.iterdir() if p.is_file()},indent=2))
configs=[(1, 1, 1), (1, 1, 2), (1, 1, 4), (1, 1, 8), (1, 1, 16), (1, 2, 1), (1, 2, 2), (1, 2, 4), (1, 2, 8), (1, 2, 16), (1, 4, 1), (1, 4, 2), (1, 4, 4), (1, 4, 8), (1, 4, 16), (1, 8, 1), (1, 8, 2), (1, 8, 4), (1, 8, 8), (1, 8, 16), (2, 1, 1), (2, 1, 2), (2, 1, 4), (2, 1, 8), (2, 1, 16), (2, 2, 1), (2, 2, 2), (2, 2, 4), (2, 2, 8), (2, 2, 16), (2, 4, 1), (2, 4, 2), (2, 4, 4), (2, 4, 8), (2, 4, 16), (2, 8, 1), (2, 8, 2), (2, 8, 4), (2, 8, 8), (2, 8, 16), (4, 1, 1), (4, 1, 2), (4, 1, 4), (4, 1, 8), (4, 2, 1), (4, 2, 2), (4, 2, 4), (4, 2, 8), (4, 4, 1), (4, 4, 2), (4, 4, 4), (4, 4, 8), (4, 8, 1), (4, 8, 4), (8, 1, 1), (8, 1, 2), (8, 1, 4), (8, 1, 8), (8, 2, 1), (8, 2, 2), (8, 2, 4), (8, 4, 1), (16, 1, 1), (16, 1, 2), (16, 2, 1)]
def run(cfg):
 p,k,d=cfg; name=f'p{p}_k{k}_d{d}_b1024'; out=root/name; out.mkdir(exist_ok=True)
 result=out/'result.json'
 if result.exists(): return json.loads(result.read_text())
 flags=f'-DP_POINT={p} -DP_CENTROID={k} -DP_DIMENSION={d} -DBUFFER_POINTS=1024'
 # csynth_design only: no XO export, linking, or board execution.
 tcl=out/'run.tcl'
 tcl.write_text(f'open_project -reset {{{out}/hls}}\nset_top lloyds_algorithm_top\n'+''.join(f'add_files {{{source/f}}} -cflags {{{flags}}}\n' for f in ['lloyds_algorithm_top.cpp','lloyds_algorithm_util.cpp'])+'open_solution -reset solution -flow_target vitis\nset_part {xczu3eg-sbva484-1-i}\ncreate_clock -period 6.6 -name default\nset_clock_uncertainty 27%\ncsynth_design\nexit\n')
 start=time.time()
 existing=out/'hls/solution/syn/report/lloyds_algorithm_top_csynth.xml'
 if existing.exists() and (out/'synthesis.log').exists() and 'Finished Command csynth_design' in (out/'synthesis.log').read_text():
  rc=0
 else:
  with (out/'synthesis.log').open('w') as log:
   try: rc=subprocess.run(['vitis_hls','-f',str(tcl)],cwd=str(out),stdout=log,stderr=subprocess.STDOUT,timeout=3600).returncode
   except subprocess.TimeoutExpired: rc=124
 row=dict(configuration=name,P_POINT=p,P_CENTROID=k,P_DIMENSION=d,BUFFER_POINTS=1024,exit_code=rc,seconds=round(time.time()-start,1),status='failed')
 report=out/'hls/solution/syn/report'
 xml=report/'lloyds_algorithm_top_csynth.xml'
 if rc==0 and xml.exists():
  shutil.copytree(str(report),str(out/'reports')) if not (out/'reports').exists() else None
  x=ET.parse(xml).getroot(); get=lambda path:x.findtext(path)
  row['status']='synthesized'
  row['latency_min_cycles']=get('PerformanceEstimates/SummaryOfOverallLatency/Best-caseLatency')
  row['latency_max_cycles']=get('PerformanceEstimates/SummaryOfOverallLatency/Worst-caseLatency')
  row['estimated_period_ns']=get('PerformanceEstimates/SummaryOfTimingAnalysis/EstimatedClockPeriod')
  ratios=[]
  for res in ['DSP','BRAM_18K','LUT','FF']:
   used=int(get('AreaEstimates/Resources/'+res)); cap=int(get('AreaEstimates/AvailableResources/'+res))
   row[res]=used; row[res+'_percent']=100*used/cap; ratios.append(used/cap)
  row['mean_utilization_percent']=100*sum(ratios)/4
  row['within_resource_limits']=max(ratios)<=1
  try: row['latency_max_ms_150MHz']=int(row['latency_max_cycles'])/150000
  except (TypeError,ValueError): pass
 result.write_text(json.dumps(row,indent=2))
 return row
rows=[]
with cf.ThreadPoolExecutor(max_workers=workers) as pool:
 for row in pool.map(run,configs):
  rows.append(row)
  keys=list(dict.fromkeys(k for r in rows for k in r))
  with (root/'summary.csv').open('w') as f:
   w=csv.DictWriter(f,fieldnames=keys);w.writeheader();w.writerows(rows)
  print(f'{len(rows)}/{len(configs)} {row["configuration"]}: {row["status"]}',flush=True)
(root/'COMPLETE').write_text(f'{len(rows)} configurations; {sum(r["status"]=="synthesized" for r in rows)} synthesized\n')
