#!/bin/bash
set -eu
cd "$(dirname "$0")"
peer=krishp2@ece010.ece.local.cmu.edu
sock=/tmp/ece010-codex-peak.sock
r=/scratch/643_vitis_krishp2/project/reports
ssh -S "$sock" "$peer" "cd $r/pendigits_b1024 && while [ ! -f COMPLETE ]; do sleep 15; done && cat COMPLETE && tar czf raw_reports.tgz */reports */result.json"
scp -q -o ControlPath="$sock" "$peer:$r/pendigits_b1024/raw_reports.tgz" .
scp -q -o ControlPath="$sock" "$peer:$r/pendigits_fit_sweep/summary.csv" baseline256.csv
python3 - <<'PY'
import json,tarfile
with tarfile.open('raw_reports.tgz') as t:
 rows=[json.load(t.extractfile(m)) for m in t if m.name.endswith('/result.json')]
assert len(rows)==65 and all(r['BUFFER_POINTS']==1024 for r in rows)
open('results.json','w').write(json.dumps(rows))
PY
MPLCONFIGDIR=/tmp/kmeans-mpl python3 plot.py
MPLCONFIGDIR=/tmp/kmeans-mpl python3 compare_buffers.py
