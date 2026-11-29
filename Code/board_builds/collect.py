"""Collect completed board bundles atomically from the two isolated build queues."""
import hashlib
from pathlib import Path
import subprocess
import tempfile
import time

here = Path(__file__).resolve().parent
destination = here.parents[2] / 'all the runs'
destination.mkdir(exist_ok=True)
remote = '/scratch/643_vitis_krishp2/board_eight_20261127_v1'
jobs = [s.split()[0] for s in (here/'jobs.tsv').read_text().splitlines()]
last = {}
while True:
    for index, name in enumerate(jobs):
        if (destination/name).exists():
            continue
        number, socket = ('010','ece010-krishp2') if index % 2 == 0 else ('024','ece024-codex-peak')
        host = f'krishp2@ece{number}.ece.local.cmu.edu'
        opts = ['-o','BatchMode=yes','-o','ConnectTimeout=8','-o',f'ControlPath=/private/tmp/{socket}.sock']
        result = subprocess.run(['ssh',*opts,host,
            f'cd {remote} && if test -f logs/{name}.status; then cat logs/{name}.status; elif test -d work/{name}; then echo running; else echo queued; fi'],
            capture_output=True,text=True)
        state = result.stdout.strip() if result.returncode == 0 else result.stderr.strip()
        if last.get(name) != state:
            print(name, state, flush=True)
            last[name] = state
        if state != 'PASS':
            continue
        with tempfile.TemporaryDirectory(dir=destination) as tmp:
            copy = subprocess.run(['scp','-qr',*opts,host+':'+remote+'/delivery/'+name,tmp])
            if copy.returncode:
                continue
            bundle = Path(tmp)/name
            for row in (bundle/'SHA256SUMS').read_text().splitlines():
                digest, path = row.split(maxsplit=1)
                if hashlib.sha256((bundle/path).read_bytes()).hexdigest()!=digest:
                    raise RuntimeError(f'Checksum mismatch: {name}/{path}')
            bundle.rename(destination/name)
            print('Verified locally:',name,flush=True)
    if all((destination/n).is_dir() for n in jobs):
        break
    time.sleep(60)
