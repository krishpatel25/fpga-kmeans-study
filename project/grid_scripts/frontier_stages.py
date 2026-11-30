"""Attach per-pass loader, consumer and remaining cycles to a Pareto CSV."""
import argparse
import csv
from pathlib import Path
import xml.etree.ElementTree as ET


def cycles(reports, module):
    value = ET.parse(reports / (module + "_csynth.xml")).findtext(".//Worst-caseLatency")
    return int(value)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frontier", type=Path)
    parser.add_argument("runs", type=Path)
    parser.add_argument("--iterations", type=int, required=True)
    args = parser.parse_args()
    if args.iterations < 1:
        parser.error("iterations must be positive")
    with args.frontier.open() as stream:
        rows = list(csv.DictReader(stream))
    if not rows:
        parser.error("empty frontier")
    for row in rows:
        run = "p{point}_k{centroid}_d{dimension}_b{buffer}_f{MHz}".format(**row)
        variant = row.get("variant", "clock_buffer_grid")
        if variant not in {"clock_buffer_grid", "alternating_cluster_state", "alternating_sums"}:
            parser.error("Unknown kernel variant " + variant)
        runs = args.runs if variant == "clock_buffer_grid" else args.runs.parent.parent / variant / "runs"
        reports = runs / run / "reports"
        source = (runs.parent / "src" / "lloyds_algorithm_top.cpp").read_text().splitlines()
        update_start = next(i for i, line in enumerate(source) if "static void update_centres(" in line)
        cluster_loop = next(i + 1 for i in range(update_start, len(source)) if "for (unsigned int c=" in source[i])
        update_reports = list(reports.glob(f"lloyds_algorithm_top_Pipeline_VITIS_LOOP_{cluster_loop}_1*_csynth.xml"))
        update = cycles(reports, update_reports[0].name[:-len("_csynth.xml")]) if len(update_reports) == 1 else ""
        loader = cycles(reports, "produce_batches")
        compute = cycles(reports, "consume_batches")
        stage = cycles(reports, "process_iteration")
        total = cycles(reports, "lloyds_algorithm_top")
        if total != int(row["cycles"]):
            raise ValueError("Report and CSV disagree for " + run)
        residual = total / args.iterations - stage
        if residual < 0:
            raise ValueError("Unexpected iteration count for " + run)
        if residual > max(loader, compute):
            limiting = "outside load/compute; inspect reset and update schedule"
        elif loader == compute:
            limiting = "loader and compute tied"
        else:
            limiting = "loader" if loader > compute else "compute"
        row.update(centroid_update_pipeline_cycles=update, loader_cycles=loader, compute_cycles=compute, overlapped_cycles=stage,
                   remaining_cycles_per_iteration_including_setup=residual,
                   scheduled_limit=limiting)
    with args.frontier.with_name("frontier_stages.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
