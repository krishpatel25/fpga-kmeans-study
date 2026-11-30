"""Read independent DDR sessions, flag any mismatch including a warm-up."""
from pathlib import Path
from statistics import median
import csv,re
here=Path(__file__).resolve().parent
root=here.parents[1]/'all the runs'
rows=[]
for cfg in sorted(root.glob('ddr_bench_f*')):
    clock=int(re.match(r'ddr_bench_f(\d+)',cfg.name)[1])
    for log in sorted(cfg.glob('measurements_*/run.log')):
        s=log.read_text()
        for mode in range(3):
            records=re.findall(rf'^{mode},(\d+),([\d.]+),([\d.]+)$',s,re.M)
            if [int(r[0]) for r in records]!=list(range(1,11)):continue
            ms=[float(r[1])/1000 for r in records]
            rows.append([cfg.name,log.parent.name,clock,mode,median(ms),262.144/median(ms),min(ms),max(ms),
                         len(re.findall(r'^CHECKSUM MISMATCH mode \d run 0:',s,re.M)),
                         len(re.findall(r'^CHECKSUM MISMATCH mode \d run [1-9]\d*:',s,re.M)),
                         'Execution mode: hardware' in s])
with (here/'ddr_sessions.csv').open('w',newline='') as f:
    w=csv.writer(f);w.writerow('package session clock_MHz mode median_ms GBps min_ms max_ms session_warmup_failures session_timed_failures hardware'.split());w.writerows(rows)
