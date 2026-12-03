#!/usr/bin/env bash
set -euo pipefail
root=$(cd "$(dirname "$0")" && pwd)
socket=${1:-/tmp/ece010-codex-peak.sock}
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
ssh -T -S "$socket" -o BatchMode=yes krishp2@ece010.ece.local.cmu.edu python3 - >"$stage/completed.tar.gz" <<'PY'
import json
import os
from pathlib import Path
import sys
import tarfile

os.chdir("/scratch/643_vitis_krishp2/high_resource_20261202")
with tarfile.open(fileobj=sys.stdout.buffer, mode="w|gz") as archive:
    for result_path in sorted(Path("runs").glob("*/attempt_*/result.json")):
        try:
            row = json.loads(result_path.read_text())
        except (OSError, ValueError):
            continue
        attempt = result_path.parent
        for name in ("result.json", "run.tcl", "synthesis.log", "hls/solution/syn/report"):
            path = attempt / name
            if path.exists():
                archive.add(str(path))
PY
tar -xzf "$stage/completed.tar.gz" -C "$stage"
if [[ -d "$stage/runs" ]]; then
    cp -R "$stage/runs" "$root/"
fi
python3 "$root/sweep.py" --collect
python3 "$root/summarize.py"
