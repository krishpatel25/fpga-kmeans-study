"""Export completed trials without changing the running experiment or earlier snapshots."""
import argparse
import csv
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    rows = []
    for variant in (args.study, args.study.parent / "alternating_sums",
                    args.study.parent / "alternating_cluster_state"):
        for report in sorted((variant / "runs").glob("*/result.json")):
            try:
                entry = json.loads(report.read_text())
            except json.JSONDecodeError:
                # Active workers may still be writing the JSON; the next snapshot picks it up.
                continue
            entry["variant"] = variant.name
            if entry.get("exit_code") == 124:
                entry["outcome"] = "timeout"
            elif entry.get("status") != "synthesized":
                entry["outcome"] = "synthesis error"
            else:
                failed = [label for key, label in (("fit", "resource"), ("clock_pass", "timing"))
                          if not entry[key]]
                entry["outcome"] = " and ".join(failed) + " limit" if failed else "passes HLS screens"
            rows.append(entry)
    if not rows:
        parser.error("No completed trials found")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_suffix(".tmp")
    with temp.open("w", newline="") as stream:
        fields = list(dict.fromkeys(field for row in rows for field in row))
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    temp.replace(args.output)
    print(f"Saved {len(rows)} trial records")


if __name__ == "__main__":
    main()
