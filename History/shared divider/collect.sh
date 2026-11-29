set -eu
cd "$(dirname "$0")"
ssh -S /tmp/ece010-codex-peak.sock krishp2@ece010.ece.local.cmu.edu 'cd /scratch/643_vitis_krishp2/project/reports/shared_b1024 && while [ ! -f COMPLETE ]; do sleep 15; done && tar czf - */reports */result.json' > raw.tgz
python3 - <<'PY'
import tarfile,json
with tarfile.open('raw.tgz') as t:r=[json.load(t.extractfile(m)) for m in t if m.name.endswith('result.json')]
assert len(r)==65 and all(x['status']=='synthesized' for x in r)
open('results.json','w').write(json.dumps(r))
PY
export MPLCONFIGDIR=/tmp/kmeans-mpl
python3 plot.py
python3 compare.py
