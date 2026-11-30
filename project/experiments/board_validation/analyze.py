"""Summarize complete frozen-kernel sessions directly from the board logs."""
from pathlib import Path
import csv
import re
from statistics import median

here = Path(__file__).resolve().parent
bundles = here.parents[1] / 'all the runs'
fields = ('configuration clock_MHz hls_ms session board_median_ms board_min_ms board_max_ms '
          'total_median_ms error_vs_hls_pct LUT FF BRAM DSP routed_peak_user_budget_pct').split()

def session_metrics(folder, name):
    if not (folder/'summary.txt').exists():
        return
    for i in range(11):
        log = (folder/f'run_{i}.log').read_text()
        assert f'Configuration: {name};' in log and 'Execution mode: hardware' in log
        assert 'TEST PASSED: 0 mismatches' in log and 'N=8192 K=8 D=16 iterations=1000' in log
    with (folder/'timing.csv').open() as fh:
        timed = list(csv.DictReader(fh))
    assert [int(t['run']) for t in timed] == list(range(1, 11))
    kernel = [float(t['kernel_us'])/1000 for t in timed]
    total = [float(t['transfers_kernel_readback_us'])/1000 for t in timed]
    assert all(b >= a > 0 for a, b in zip(kernel, total))
    return [median(kernel), min(kernel), max(kernel), median(total)]

def summarize():
    rows = []
    for spec in csv.DictReader((bundles/'build_manifest.csv').read_text().splitlines()):
        name = spec['configuration']
        b = bundles/name
        routed = next((b/'evidence').glob('*kernel_util_routed.rpt')).read_text()
        line = next(s for s in routed.splitlines() if '| lloyds_algorithm_top ' in s)
        values = re.findall(r'(\d+)\s*\[\s*([\d.]+)%\]', line)
        resources = [values[i] for i in (0, 2, 3, 4)]
        hls = float(spec['HLS_ms'])
        for folder in sorted(b.glob('measurements_*')):
            m = session_metrics(folder, name)
            if m:
                rows.append([name,int(spec['target_MHz']),hls,folder.name,*m,100*(m[0]/hls-1),
                             *[int(v[0]) for v in resources],max(float(v[1]) for v in resources)])
    with (here/'board_sessions.csv').open('w',newline='') as fh:
        writer = csv.writer(fh)
        writer.writerow(fields)
        writer.writerows(rows)
    return rows

if __name__ == '__main__':
    for row in summarize():
        print(row[0], row[3], round(row[4],3), 'ms')
