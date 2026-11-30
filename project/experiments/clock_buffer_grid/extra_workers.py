"""Precompute high-clock trials in isolated directories while the main sweep runs."""
import concurrent.futures
import itertools
import os
from pathlib import Path

import run

grid = Path(__file__).resolve().parent
run.root = grid / "extra_workers"
run.root.mkdir(exist_ok=True)
# run.source remains bound to the original frozen source.
def precompute(task):
    cfg, index = task
    name = "p%d_k%d_d%d_b%d_f%d" % (*cfg, run.clocks[index][1])
    destination = grid / "runs" / name
    if destination.exists():
        return
    run.trial(cfg, index)
    # Publish complete directories only. Never replace an active or completed run.
    if not destination.exists():
        try:
            os.rename(run.root / "runs" / name, destination)
        except OSError:
            if not destination.exists():
                raise

if __name__ == "__main__":
    with concurrent.futures.ThreadPoolExecutor(max_workers=11) as workers:
        tasks = itertools.product(reversed(run.lanes), (6, 5, 4, 3, 1, 0))
        for _ in workers.map(precompute, tasks):
            pass
