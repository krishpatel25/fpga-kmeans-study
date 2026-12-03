#!/usr/bin/env python3
"""Run serial HLS trials on frozen K-means source and collect comparable results."""
import argparse
import csv
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
PARTS = {"u280": "xcu280-fsvh2892-2L-e", "ultra96": "xczu3eg-sbva484-1-i"}
RESOURCES = ("DSP", "LUT", "FF", "BRAM_18K", "URAM")
POINT_BYTES = 8192 * 16 * 2 * 1000


def manifest():
    with (ROOT / "trials.csv").open() as stream:
        return {row["case"]: row for row in csv.DictReader(stream)}


def verify_sources():
    provenance = ROOT / "source.sha256"
    for line in provenance.read_text().splitlines():
        expected, filename = line.split()
        if hashlib.sha256((ROOT / filename).read_bytes()).hexdigest() != expected:
            raise ValueError("Frozen source hash mismatch: " + filename)
    return hashlib.sha256(provenance.read_bytes()).hexdigest()


def read_report(path, mhz):
    tree = ET.parse(path)
    result = {"status": "synthesized"}
    for resource in RESOURCES:
        used = tree.findtext(".//AreaEstimates/Resources/" + resource)
        cap = tree.findtext(".//AreaEstimates/AvailableResources/" + resource)
        if used is not None and cap is not None:
            result[resource] = int(used)
            result[resource + "_capacity"] = int(cap)
            if int(cap):
                result[resource + "_pct"] = 100 * int(used) / int(cap)
    if any(resource not in result for resource in RESOURCES[:-1]):
        raise ValueError("Missing expected resource fields")
    result["fit_hls"] = all(
        result[resource] <= result[resource + "_capacity"]
        for resource in RESOURCES if resource in result
    )
    period = float(tree.findtext(".//EstimatedClockPeriod"))
    result["estimated_ns"] = period
    result["clock_pass_hls"] = period <= 1000.0 / mhz
    latency = tree.findtext(".//Worst-caseLatency", default="")
    if latency.isdecimal() and int(latency) > 0:
        cycles = int(latency)
        result["cycles"] = cycles
        result["hls_target_ms"] = cycles / (mhz * 1000.0)
        result["point_read_lower_bound_GBs_for_hls_target"] = (
            POINT_BYTES / (result["hls_target_ms"] * 1e6)
        )
    return result


def run(row, executable, source_id, timeout):
    out = ROOT / "runs" / row["case"]
    out.mkdir(parents=True, exist_ok=True)
    complete = sorted(out.glob("attempt_*/result.json"))
    if complete and json.loads(complete[-1].read_text())["status"] == "synthesized":
        print(row["case"] + " already synthesized", flush=True)
        return
    attempt = out / ("attempt_%03d" % (len(list(out.glob("attempt_*"))) + 1))
    attempt.mkdir()
    p, c, d, mhz = (int(row[key]) for key in ("P", "C", "D", "MHz"))
    part = PARTS[row["device"]]
    flags = "-DP_POINT=%d -DP_CENTROID=%d -DP_DIMENSION=%d -DBUFFER_POINTS=1024" % (p, c, d)
    src = ROOT / "src"
    script = [
        "open_project hls", "set_top lloyds_algorithm_top",
        *["add_files {%s} -cflags {%s}" % (src / name, flags)
          for name in ("lloyds_algorithm_top.cpp", "lloyds_algorithm_util.cpp")],
        "open_solution solution -flow_target vitis", "set_part {%s}" % part,
        "create_clock -period %.8f -name default" % (1000.0 / mhz),
        "set_clock_uncertainty 27%", "csynth_design", "exit",
    ]
    (attempt / "run.tcl").write_text("\n".join(script) + "\n")
    print("Starting " + row["case"], flush=True)
    interrupted = False
    with (attempt / "synthesis.log").open("w") as log:
        with subprocess.Popen([executable, "-f", "run.tcl"], cwd=attempt, stdout=log,
                              stderr=subprocess.STDOUT, start_new_session=True) as child:
            try:
                code = child.wait(timeout=timeout or None)
            except (subprocess.TimeoutExpired, KeyboardInterrupt) as exc:
                interrupted = isinstance(exc, KeyboardInterrupt)
                if child.poll() is None:
                    os.killpg(child.pid, signal.SIGKILL)
                child.wait()
                code = 130 if interrupted else 124
    result = dict(row, part=part, buffer=1024, source_manifest_sha256=source_id,
                  attempt=attempt.name, exit_code=code,
                  status={124: "timeout", 130: "interrupted"}.get(code, "error"))
    report = attempt / "hls/solution/syn/report/lloyds_algorithm_top_csynth.xml"
    if code == 0 and report.is_file():
        try:
            result.update(read_report(report, mhz))
        except (ValueError, TypeError, ET.ParseError) as exc:
            result["report_error"] = str(exc)
    (attempt / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    print(row["case"] + ": " + result["status"], flush=True)
    if interrupted:
        raise KeyboardInterrupt


def collect():
    paths = sorted(ROOT.glob("runs/*/attempt_*/result.json"))
    rows = [json.loads(path.read_text()) for path in paths]
    if rows:
        fields = list(dict.fromkeys(key for row in rows for key in row))
        with (ROOT / "results.csv").open("w") as stream:
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)
    print("%d completed attempts" % len(rows))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--list", action="store_true")
    action.add_argument("--collect", action="store_true")
    action.add_argument("--run", nargs="+", metavar="CASE")
    parser.add_argument("--timeout", type=int, default=3600,
                        help="Per-trial limit in seconds. Use 0 for no limit.")
    args = parser.parse_args()
    if args.timeout < 0:
        parser.error("--timeout must be zero or positive")
    trials = manifest()
    if args.list:
        verify_sources()
        print((ROOT / "trials.csv").read_text(), end="")
    elif args.collect:
        collect()
    else:
        if any(case not in trials for case in args.run):
            parser.error("Unknown case; use --list")
        executable = shutil.which("vitis_hls")
        if not executable:
            parser.error("Load the course Vitis HLS environment first")
        source_id = verify_sources()
        with (ROOT / ".runner.lock").open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                parser.error("A sweep is already active in this directory")
            for case in args.run:
                run(trials[case], executable, source_id, args.timeout)
                collect()


if __name__ == "__main__":
    main()
