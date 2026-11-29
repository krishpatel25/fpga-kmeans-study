#!/usr/bin/env python3
"""Print actual HLS report estimates, never simulation wall time as FPGA latency."""
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

report = Path(sys.argv[1])
root = ET.parse(report).getroot()
def value(path):
    return root.findtext(path, default="unavailable")

print("\n========== K-means HLS synthesis summary ==========")
print("Device:", value("UserAssignments/Part"))
print("HLS target period:", value("UserAssignments/TargetClockPeriod"), "ns")
print("Estimated period:", value("PerformanceEstimates/SummaryOfTimingAnalysis/EstimatedClockPeriod"), "ns (not routed timing)")
prefix = "PerformanceEstimates/SummaryOfOverallLatency/"
lo, hi = value(prefix + "Best-caseLatency"), value(prefix + "Worst-caseLatency")
if lo.isdigit() and hi.isdigit():
    period = float(value("UserAssignments/TargetClockPeriod"))
    print(f"HLS latency range: {lo}–{hi} cycles")
    print("Range uses runtime-bound annotations; minimum may include early return, not a fixed-workload result.")
    print(f"At the HLS target period: {int(lo)*period/1000:.3f}–{int(hi)*period/1000:.3f} us")
else:
    print("Kernel latency: unavailable (runtime loop bounds; HLS reports undef)")
print("Resource           Used / Available   Utilization")
fractions = []
for name in ("DSP", "BRAM_18K", "LUT", "FF"):
    used = int(value("AreaEstimates/Resources/" + name))
    available = int(value("AreaEstimates/AvailableResources/" + name))
    if available: fractions.append(used / available)
    percent = f"{100*used/available:.1f}%" if available else "N/A"
    print(f"{name:<16} {used:>7} / {available:<9} {percent:>7}")
print(f"Mean normalized utilization (proposal metric): {100 * sum(fractions) / len(fractions):.1f}%")
print("BRAM counts are 18-Kbit units. Estimates cover the kernel, not the full platform.")
print("Board latency/throughput: not measured. Check synthesis warnings for missed II targets.")
print("Report:", report)
