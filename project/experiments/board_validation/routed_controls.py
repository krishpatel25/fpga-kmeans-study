"""Export routed area even when the physical board is unavailable."""
import ast
import csv
import re
from controls import ALT, CACHE, HERE, HOLDOUT, LARGE, RUNS, read_csv, save

def extract(name):
    evidence = RUNS / name / "evidence"
    clock = ast.literal_eval((evidence / "kernel_clock_pin.txt").read_text())
    mhz = int(clock["CLKFREQUENCY"]) / 1_000_000
    assert clock["NAME"] == "ap_clk" and mhz == int(name.split("_f")[-1])
    timing = next(evidence.glob("*timing_summary_routed.rpt")).read_text()
    assert "All user specified timing constraints are met." in timing
    util = next(evidence.glob("*kernel_util_routed.rpt")).read_text().splitlines()
    row = next(s for s in util if s.startswith("| lloyds_algorithm_top "))
    values = re.findall(r"(\d+)\s*\[\s*([\d.]+)%\]", row)
    out = dict(configuration=name, clock_MHz=int(mhz))
    for i, label in [(0, "LUT"), (2, "FF"), (3, "BRAM"), (4, "DSP")]:
        count, pct = values[i]
        out[label] = int(count)
        out[label+"_pct_user_budget"] = float(pct)
    out["peak_pct_user_budget"] = max(float(values[i][1]) for i in [0,2,3,4])
    return out

if __name__ == "__main__":
    names = [r["configuration"] for r in read_csv(RUNS/"build_manifest.csv")]
    names.extend([ALT,CACHE,LARGE,*HOLDOUT])
    rows = [extract(n) for n in names if (RUNS/n/"SHA256SUMS").is_file()]
    save("routed_controls.csv",rows)
    print(f"Checked routed timing, clock pin and resource use for {len(rows)} K-means packages")
