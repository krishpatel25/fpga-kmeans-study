"""Produce the evidence tables for the fixed-work report. All times are ms."""
from collections import defaultdict
from pathlib import Path
import re
from statistics import median
from controls import HERE, PROJECT, RUNS, GRID, ALT, CACHE, LARGE, HOLDOUT, read_csv, save


def lane_counts(name):
    return tuple(map(int,re.search(r'p(\d+)_c(\d+)_d(\d+)_b(\d+)_f(\d+)',name).groups()))


def board_table():
    rows = []
    for r in read_csv(HERE / "measured_grid.csv"):
        rows.append(dict(configuration=r["configuration"],variant="frozen",session=r["session"],
                         hls_ms=float(r["hls_ms"]),median_ms=float(r["board_median_ms"]),
                         min_ms=float(r["board_min_ms"]),max_ms=float(r["board_max_ms"]),
                         total_median_ms=float(r["total_median_ms"]),LUT=int(r["LUT"]),FF=int(r["FF"]),
                         BRAM=int(r["BRAM"]),DSP=int(r["DSP"]),peak_user_pct=float(r["routed_peak_user_budget_pct"])))
    grid_names={r["configuration"] for r in rows}
    for r in read_csv(HERE / "controlled_builds.csv"):
        name=r["configuration"]
        if name in grid_names:
            continue
        variant="cached prefix" if name==CACHE else "alternating state" if name==ALT else "frozen"
        fields={k:float(r[k]) for k in ("hls_ms","median_ms","min_ms","max_ms","total_median_ms","peak_user_pct")}
        fields.update({k:int(r[k]) for k in ("LUT","FF","BRAM","DSP")})
        rows.append(dict(configuration=name,variant=variant,session=r["session"],**fields))
    for r in rows:
        name=r["configuration"]
        p,c,d,b,f=lane_counts(name)
        r.update(P=p,C=c,D=d,buffer_points=b,clock_MHz=f,iterations=1000,timed_runs=10)
        r["logical_point_bytes"]=32*(2048+(8192-2048)*1000) if name==CACHE else 262144000
        r["error_vs_hls_pct"]=100*(r["median_ms"]/r["hls_ms"]-1)
        r["pareto_among_measured"]=not any(
            s["peak_user_pct"]<=r["peak_user_pct"] and s["median_ms"]<=r["median_ms"] and
            (s["peak_user_pct"]<r["peak_user_pct"] or s["median_ms"]<r["median_ms"]) for s in rows)
    return sorted(rows,key=lambda r:r["median_ms"])


def predictions(rows):
    historical={}
    for line in (RUNS/"PREDICTIONS_remaining_five.md").read_text().splitlines():
        if line.startswith("| p"):
            name, _, raw, calibrated, _ = [s.strip() for s in line.strip("|").split("|")]
            historical[name]={"raw HLS":float(raw),"registered baseline calibration":float(calibrated)}
    assert len(historical)==5
    out = []
    for r in rows:
        name=r["configuration"]
        if name not in historical and name not in HOLDOUT:
            continue
        forecasts=historical.get(name,{"raw HLS":r["hls_ms"], "0.978 x HLS":.978*r["hls_ms"]})
        if name in HOLDOUT:
            points_per_group = r["P"]
            groups = (8192//points_per_group)*1000
            forecasts["3.5 cycles per point group"]=r["hls_ms"]-3.5*groups/(1000*r["clock_MHz"])
        for model,predicted in forecasts.items():
            out.append(dict(configuration=name,forecast_group="Nov 28 five" if name in historical else "Nov 29 held-out",
                            model=model,forecast_ms=predicted,observed_ms=r["median_ms"],
                            observed_minus_forecast_ms=r["median_ms"]-predicted,
                            error_pct_vs_forecast=100*(r["median_ms"]/predicted-1)))
    return out


def doubling():
    by_clock={}
    best={}
    path=PROJECT/"experiments/clock_buffer_grid/latest/point_lanes_1_to_8/results.csv"
    for r in read_csv(path):
        if r["variant"]!="clock_buffer_grid" or r["buffer"]!="1024" or r["fit"]!="True" or r["clock_pass"]!="True":
            continue
        key=tuple(map(int,[r["point"],r["centroid"],r["dimension"]]))
        clock=int(r["MHz"])
        entry=(float(r["ms"]),float(r["peak_percent"]))
        by_clock[key+(clock,)]=entry
        best[key]=min(best.get(key,entry),entry)
    output=[]
    for scope,table in [("fastest passing clock per tuple",best),("same clock 300 MHz",{k[:3]:v for k,v in by_clock.items() if k[3]==300})]:
        for i,knob in enumerate(("point","centroid","dimension")):
            diffs=[]
            for key,(ms,peak) in table.items():
                nxt=list(key); nxt[i]*=2
                if tuple(nxt) in table:
                    nms,npeak=table[tuple(nxt)]
                    diffs.append((100*(1-nms/ms),npeak-peak,100*(1-nms*npeak/(ms*peak))))
            output.append(dict(comparison=scope,knob=knob,pairs=len(diffs),
                               median_latency_reduction_pct=median(d[0] for d in diffs),
                               median_peak_increase_pp=median(d[1] for d in diffs),
                               median_latency_peak_product_reduction_pct=median(d[2] for d in diffs)))
    return output


def e1_table():
    grouped=defaultdict(list)
    for r in read_csv(HERE/"ddr_sessions.csv"):
        if (RUNS/r["package"]/r["session"]/"boot_id.txt").exists():
            assert r["hardware"]=="True" and r["session_timed_failures"]=="0"
            grouped[(int(r["clock_MHz"]),int(r["mode"]))].append(r)
    out=[]
    for (clock,mode),sessions in sorted(grouped.items()):
        ms=median(float(s["median_ms"]) for s in sessions)
        out.append(dict(clock_MHz=clock,mode=mode,median_ms=ms,GBps=262.144/ms,
                        session_count=len(sessions),session=sessions[0]["session"],
                        session_warmup_failures=int(sessions[0]["session_warmup_failures"])))
    return out


if __name__=="__main__":
    all_runs=board_table()
    save("fixed_work_all.csv",all_runs)
    save("forecasts_vs_board.csv",predictions(all_runs))
    save("hls_lane_doubling.csv",doubling())
    save("ddr_same_board.csv",e1_table())
    print(f"{len(all_runs)} physical designs; {len(e1_table())} clock/mode controls")
