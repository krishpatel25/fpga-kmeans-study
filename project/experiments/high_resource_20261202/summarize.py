#!/usr/bin/env python3
"""Build contour inputs from the archived Ultra96 and completed larger-device trials."""
import csv
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
POINT_MB = 262.144
RESOURCE_BUDGETS = (25, 50, 75, 100)
BANDWIDTH_BUDGETS = (2, 4, 4.264, 6, 8, 12, 16)
LATENCY_TARGETS_MS = (30, 31, 40, 45, 50, 61, 75, 100, 250)


def read_csv(name):
    with (ROOT / name).open() as stream:
        return list(csv.DictReader(stream))


def save(name, rows):
    with (ROOT / name).open("w") as stream:
        fields = list(dict.fromkeys(key for row in rows for key in row))
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def latency_cycles(report, module):
    path = report / (module + "_csynth.xml")
    if path.is_file():
        value = ET.parse(path).findtext(".//Worst-caseLatency", default="")
        if value.isdecimal():
            return int(value)


def point(row, old=False):
    dsp, lut = ("DSP", "LUT") if old else ("DSP_pct", "LUT_pct")
    delay = float(row["ms" if old else "hls_target_ms"])
    result = dict(device="ultra96_archive" if old else row["device"],
                  P=row["point" if old else "P"], C=row["centroid" if old else "C"],
                  D=row["dimension" if old else "D"], MHz=row["MHz"],
                  hls_ms=delay, DSP_pct=float(row[dsp]), LUT_pct=float(row[lut]),
                  point_read_floor_GBs=POINT_MB / delay)
    if not old:
        report = ROOT / "runs" / row["case"] / row["attempt"] / "hls/solution/syn/report"
        result.update(DSP_count=row["DSP"], LUT_count=row["LUT"],
                      producer_cycles=latency_cycles(report, "produce_batches"),
                      consumer_cycles=latency_cycles(report, "consume_batches"),
                      iteration_cycles=latency_cycles(report, "process_iteration"))
    else:
        result.update(DSP_count=round(result["DSP_pct"] * 360 / 100),
                      LUT_count=round(result["LUT_pct"] * 70560 / 100))
    return result


if __name__ == "__main__":
    points = [point(row, old=True) for row in read_csv("existing_ultra96_hls_b1024.csv")
              if row["fit"] == "True" and row["clock_pass"] == "True" and row["ms"]]
    if (ROOT / "results.csv").exists():
        points += [point(row) for row in read_csv("results.csv")
                   if row["fit_hls"] == "True" and row["clock_pass_hls"] == "True"
                   and row["hls_target_ms"]]
    save("contour_points.csv", points)
    budgets = []
    targets = []
    for device in sorted({row["device"] for row in points}):
        candidates = [row for row in points if row["device"] == device]
        for kind, levels in (("joint_DSP_LUT_pct", RESOURCE_BUDGETS),
                             ("point_read_floor_GBs", BANDWIDTH_BUDGETS)):
            for level in levels:
                eligible = [row for row in candidates
                            if (max(row["DSP_pct"], row["LUT_pct"])
                                if kind == "joint_DSP_LUT_pct"
                                else row["point_read_floor_GBs"]) <= level]
                out = dict(device=device, budget=kind, limit=level, qualifying_trials=len(eligible))
                if eligible:
                    out.update({k: v for k, v in min(eligible, key=lambda row: row["hls_ms"]).items()
                                if k != "device"})
                budgets.append(out)
        for target_ms in LATENCY_TARGETS_MS:
            eligible = [row for row in candidates if row["hls_ms"] <= target_ms]
            for metric in ("DSP_count", "LUT_count"):
                out = dict(device=device, latency_target_ms=target_ms, minimize=metric,
                           qualifying_trials=len(eligible))
                if eligible:
                    best = min(eligible, key=lambda row: (row[metric], row["hls_ms"]))
                    out.update({key: value for key, value in best.items() if key != "device"})
                targets.append(out)
    save("budget_summary.csv", budgets)
    save("latency_targets.csv", targets)
