#!/usr/bin/env python3
"""Prepare a reproducible K-means workload from the supplied UEA archive."""
import csv, hashlib, json, random, zipfile
from pathlib import Path
root = Path(__file__).resolve().parents[1]
out = root / 'data/pendigits'
archive = out / 'raw/PenDigits.zip'
records = []
with zipfile.ZipFile(archive) as z:
    for split in ('TRAIN', 'TEST'):
        active = False
        count = 0
        for line in z.read(f'PenDigits_{split}.ts').decode().splitlines():
            line = line.strip()
            if line.lower() == '@data': active = True; continue
            if not active or not line or line.startswith('#'): continue
            a, b, label = line.split(':')
            xs, ys = [float(v) for v in a.split(',')], [float(v) for v in b.split(',')]
            assert len(xs) == len(ys) == 8
            vals = [v for pair in zip(xs, ys) for v in pair]
            assert all(v.is_integer() and 0 <= v <= 100 for v in vals)
            records.append((split, count, int(label), [int(v)*8 for v in vals]))
            count += 1
        assert count == {'TRAIN':7494,'TEST':3498}[split]
rng = random.Random(643)
chosen = rng.sample(range(len(records)), 8192)
points = [records[i][3] for i in chosen]
# Deterministic farthest-first seeds; no class labels used.
centers = [rng.randrange(len(points))]
nearest = [float('inf')]*len(points)
for _ in range(7):
    c = points[centers[-1]]
    nearest = [min(old, sum((a-b)**2 for a,b in zip(p,c))) for old,p in zip(nearest,points)]
    centers.append(max(range(len(points)), key=lambda i: nearest[i]))
for name, rows in [('points.csv',points),('initial_centers.csv',[points[i] for i in centers]),
                   ('sample_manifest.csv',[['experiment_row','source_split','source_row_zero_based','digit_label']]+[[j,*records[i][:3]] for j,i in enumerate(chosen)])]:
    with (out/name).open('w',newline='') as f: csv.writer(f,lineterminator='\n').writerows(rows)
meta = dict(url='https://www.timeseriesclassification.com/aeon-toolkit/PenDigits.zip', archive_sha256=hashlib.sha256(archive.read_bytes()).hexdigest(), N=8192,K=8,D=16,seed=643,layout='x1,y1,...,x8,y8',raw_scale=8,normalization='original / 8, encoded with 6 fractional bits (raw = original * 8)',initial_center_rows=centers,selection='uniform without replacement from merged train/test; hardware benchmark, not classification evaluation',max_coordinate=800,max_coordinate_sum=8192*800,max_total_distortion=8192*16*((800*800)>>6))
meta['sha256']={n:hashlib.sha256((out/n).read_bytes()).hexdigest() for n in ['points.csv','initial_centers.csv','sample_manifest.csv']}
(out/'metadata.json').write_text(json.dumps(meta,indent=2)+'\n')
print(json.dumps(meta,indent=2))
