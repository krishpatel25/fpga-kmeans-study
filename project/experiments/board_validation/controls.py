"""Reconstruct the board controls from unedited session logs and routed reports."""
import ast
import csv
from pathlib import Path
import re
from statistics import median

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
RUNS = PROJECT / "all the runs"
GRID = PROJECT / "experiments/clock_buffer_grid/latest/results_with_retry.csv"
STREAM = "p1_c8_d16_b1024_f200"
CACHE = "x1_resident25_" + STREAM
OLD = "p2_c8_d16_b1024_f300"
LARGE = "p2_c8_d16_b2048_f300"
ALT = "e0_" + LARGE
HOLDOUT = ("p4_c1_d1_b1024_f300", "p8_c1_d1_b1024_f300", "p1_c8_d4_b1024_f300")


def read_csv(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def save(name, rows):
    if rows:
        with (HERE / name).open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)


def variant_cycles(name):
    if name == CACHE:
        lines = (HERE / "residency/csynth.rpt").read_text().splitlines()
        row = next(line for line in lines if "|+ lloyds_algorithm_top " in line)
        return int(row.split("|")[4])
    p, c, d, buf, f = map(int, re.search(r'p(\d+)_c(\d+)_d(\d+)_b(\d+)_f(\d+)', name).groups())
    variant = "alternating_cluster_state" if name == ALT else "clock_buffer_grid"
    matches = [r for r in read_csv(GRID) if r["variant"] == variant and
               [r[k] for k in ("point","centroid","dimension","buffer","MHz")] ==
               list(map(str, (p,c,d,buf,f)))]
    assert len(matches) == 1, (name, matches)
    return int(matches[0]["cycles"])


def board_comparisons():
    rows = []
    for name in (STREAM, CACHE, OLD, LARGE, ALT, *HOLDOUT):
        package = RUNS / name
        sessions = sorted(f.parent for f in package.glob("measurements_*/boot_id.txt"))
        for session in sessions:
            evidence = package / "evidence"
            clock = int(ast.literal_eval((evidence / "kernel_clock_pin.txt").read_text())["CLKFREQUENCY"]) // 10**6
            assert name.endswith(f"_f{clock}")
            config = (session / "configuration.txt").read_text()
            assert name in config and config == (package / "configuration.txt").read_text()
            assert "All user specified timing constraints are met." in next(evidence.glob("*timing_summary_routed.rpt")).read_text()
            for index in range(11):
                log = (session / f"run_{index}.log").read_text()
                assert "N=8192 K=8 D=16 iterations=1000" in log
                assert "TEST PASSED: 0 mismatches" in log and "Execution mode: hardware" in log
            trials = read_csv(session / "timing.csv")
            assert [int(t["run"]) for t in trials] == list(range(1, 11))
            kernel = [float(t["kernel_us"])/1000 for t in trials]
            total = [float(t["transfers_kernel_readback_us"])/1000 for t in trials]
            assert all(b >= a > 0 for a,b in zip(kernel,total))
            util = next(evidence.glob("*kernel_util_routed.rpt")).read_text()
            line = next(s for s in util.splitlines() if "| lloyds_algorithm_top " in s)
            res = re.findall(r'(\d+)\s*\[\s*([\d.]+)%\]', line)
            cycles = variant_cycles(name)
            resident = 2048 if name == CACHE else 0
            rows.append(dict(configuration=name, session=session.name, clock_MHz=clock,
                             cycles=cycles, hls_ms=cycles/clock/1000, median_ms=median(kernel),
                             min_ms=min(kernel), max_ms=max(kernel), total_median_ms=median(total),
                             LUT=int(res[0][0]), FF=int(res[2][0]), BRAM=int(res[3][0]),
                             DSP=int(res[4][0]), peak_user_pct=max(float(res[i][1]) for i in (0,2,3,4)),
                             logical_point_bytes=32*(resident+(8192-resident)*1000)))
    return rows


def working_sets(comparisons):
    rows = []
    for cfg in (STREAM, CACHE):
        for logfile in sorted((HERE / "working_set" / cfg).glob("*.log")):
            n = int(logfile.stem)
            contents = logfile.read_text()
            assert contents.count("TEST PASSED: 0 mismatches") == 4
            assert contents.count(f"N={n} K=8 D=16 iterations=1000") == 4
            times = [float(x)/1000 for x in re.findall(r'^Kernel event time: ([\d.]+) us', contents, re.M)]
            assert len(times) == 4
            resident = min(n, 2048) if cfg == CACHE else 0
            timed = times[1:]
            rows.append(dict(configuration=cfg, points=n, resident_points=resident, timed_runs=3,
                             median_ms=median(timed), min_ms=min(timed), max_ms=max(timed),
                             logical_point_bytes=32*(resident + 1000*(n-resident))))
        for row in comparisons:
            if row["configuration"] == cfg:
                rows.append(dict(configuration=cfg, points=8192, resident_points=2048 if cfg==CACHE else 0,
                                 timed_runs=10, **{k:row[k] for k in ("median_ms","min_ms","max_ms","logical_point_bytes")}))
    return sorted(rows, key=lambda r:(r["points"],r["configuration"]))


def ddr_diagnostics():
    scaling, freshness = [], []
    for path in sorted((HERE / "ddr_checks").glob("ddr_bench*")):
        mhz = int(re.search(r'f(\d+)', path.name)[1])
        for log in sorted(path.glob("scale_*.log")):
            n = int(log.stem.split("_")[1])
            content = log.read_text()
            values = re.findall(r'^0,(\d+),([\d.]+),[\d.]+$',content,re.M)
            assert [int(i) for i,t in values] == list(range(1,11))
            assert not re.search(r'CHECKSUM MISMATCH mode 0 run [1-9]',content)
            times = [float(t)/1000 for i,t in values]
            scaling.append(dict(clock_MHz=mhz,iterations=n,median_ms=median(times),
                                min_ms=min(times),max_ms=max(times),GBps=8192*32*n/median(times)/1e6,
                                warmup_failures=content.count("CHECKSUM MISMATCH mode 0 run 0")))
        for log in sorted(path.glob("freshness_*.log")):
            lines = [s for s in log.read_text().splitlines() if s.startswith("DIAG ")]
            assert len(lines) == 5
            for s in lines:
                record = dict(field.split("=") for field in s.split()[1:])
                record.update(clock_MHz=mhz, matches_current=record["got"]==record["expected"],
                              matches_previous=record["got"]==record["previous"],
                              matches_sentinel=record["got"]==record["sentinel"])
                if int(record["trial"]) and not record["matches_current"]:
                    raise ValueError(f"Timed diagnostic failed at {log}: {s}")
                freshness.append(record)
    return scaling, freshness


if __name__ == "__main__":
    packages = board_comparisons()
    save("controlled_builds.csv", packages)
    save("working_sets.csv", working_sets(packages))
    scaling, freshness = ddr_diagnostics()
    save("ddr_scaling.csv", scaling)
    save("ddr_freshness.csv", freshness)
    for row in packages:
        print(row["configuration"], round(row["hls_ms"],3), round(row["median_ms"],3), "ms")
