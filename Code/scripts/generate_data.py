#!/usr/bin/env python3
"""Deterministic bounded fixed-point test workload; values are raw integers."""
from pathlib import Path
import re
root = Path(__file__).resolve().parents[1]
s = (root / 'src/kmeans_config.h').read_text()
def param(name):
    return int(re.search(r'^#define '+name+r'\s+(\d+)', s, re.M).group(1))
n, k, d = (param(x) for x in ('N','K','D'))
(root / 'data').mkdir(exist_ok=True)
for name, rows in (
    ('points.csv', ([i%k*256+j*2+((i//k+j)%3-1)*16 for j in range(d)] for i in range(n))),
    ('initial_centers.csv', ([c*256+j*2 for j in range(d)] for c in range(k)))):
    with (root/'data'/name).open('w') as f:
        for row in rows: f.write(','.join(map(str,row))+'\n')
print(f'Wrote {n} points and {k} initial centers, {d} coordinates each, to {root / "data"}')
