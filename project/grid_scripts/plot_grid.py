"""Plot a collected clock/buffer grid summary; retain exact settings in CSV."""
import argparse
import csv
from pathlib import Path

import matplotlib.pyplot as plt


def frontier(rows):
    best = float("inf")
    points = []
    # Evaluate exact objective ties together so all equivalent designs survive.
    from itertools import groupby
    for latency, group in groupby(sorted(rows, key=lambda r: r["ms"]), lambda r: r["ms"]):
        group = list(group)
        minimum = min(r["peak_percent"] for r in group)
        if minimum < best:
            points.extend(r for r in group if r["peak_percent"] == minimum)
            best = minimum
    return points


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("summary", type=Path)
    args = parser.parse_args()
    with args.summary.open() as f:
        rows = list(csv.DictReader(f))
    eligible = [r.copy() for r in rows if r["status"] == "synthesized"
                and r["fit"].lower() == "true" and r["clock_pass"].lower() == "true"]
    if not eligible:
        parser.error("No eligible synthesis results")
    for r in eligible:
        for field in ("ms", "peak_percent"):
            r[field] = float(r[field])
    points = frontier(eligible)
    directory = args.summary.parent
    with (directory / "frontier.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(points)
    fig, (ax, labels) = plt.subplots(1, 2, figsize=(14, max(5, len(points)*0.26)),
                                     gridspec_kw={"width_ratios": [2, 1]})
    ax.scatter([r["ms"] for r in eligible], [r["peak_percent"] for r in eligible],
               s=15, color="#aab7bd", alpha=0.6)
    ax.plot([r["ms"] for r in points], [r["peak_percent"] for r in points],
            "o--", color="#145775", markersize=5)
    ax.set(xscale="log", xlabel="Estimated kernel latency (ms)", ylabel="Maximum resource utilization (%)")
    # This frozen study streams the complete point array once per iteration.
    point_read_bytes = 8192 * 32 * 1000
    peak_ddr_bytes_per_second = 1066e6 * 4
    read_floor_ms = 1000 * point_read_bytes / peak_ddr_bytes_per_second
    ax.axvline(read_floor_ms, color="#925629", linestyle=":", linewidth=1.4,
               label=f"Theoretical DDR read floor ({read_floor_ms:.1f} ms)")
    ax.legend(loc="upper right", fontsize=8)
    ax.grid(alpha=0.2)
    labels.axis("off")
    labels.text(0, 1, "P/C/D       Buffer   MHz   Time (ms)   Max util.", va="top",
                fontfamily="monospace", fontsize=9, weight="bold")
    lines = [f"{r['point']}/{r['centroid']}/{r['dimension']:<3}     "
             f"{r['buffer']:>5}   {r['MHz']:>3}   {r['ms']:>9.2f}   {r['peak_percent']:>6.2f}%" for r in points]
    if any(r.get("variant", "clock_buffer_grid") != "clock_buffer_grid" for r in points):
        short = {"alternating_cluster_state": "alternate state", "alternating_sums": "alternate sums"}
        lines = [line + ("  " + short[r["variant"]] if r.get("variant") in short else "")
                 for line, r in zip(lines, points)]
    labels.text(0, 0.94, "\n".join(lines), va="top", fontfamily="monospace", fontsize=9)
    fig.suptitle(f"Pendigits HLS Pareto frontier · {len(eligible)} eligible of {len(rows)} trials")
    fig.tight_layout()
    fig.savefig(directory / "frontier.png", dpi=180, bbox_inches="tight")


if __name__ == "__main__":
    main()
