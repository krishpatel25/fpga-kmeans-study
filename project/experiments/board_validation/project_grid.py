"""Project the fixed-buffer, full-reread designs using same-clock loader controls."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from controls import HERE,PROJECT,read_csv,save
from report_data import board_table,e1_table

source=PROJECT/'experiments/clock_buffer_grid/latest/point_lanes_1_to_8/results.csv'
best={}
for r in read_csv(source):
    if not (r["fit"]==r["clock_pass"]=="True" and r["buffer"]=="1024" and r["variant"]=="clock_buffer_grid"):
        continue
    key=tuple(int(r[k]) for k in ("point","centroid","dimension"))
    if key not in best or float(r["ms"])<float(best[key]["ms"]):
        best[key]=r
assert len(best)==75
wall={r["clock_MHz"]:r["median_ms"] for r in e1_table() if r["mode"]==0}
measured={(r["P"],r["C"],r["D"],r["clock_MHz"]):r for r in board_table() if r["variant"]=="frozen" and r["buffer_points"]==1024}
rows=[]
for key,r in sorted(best.items()):
    freq=int(r["MHz"]); raw=float(r["ms"]); baseline=.978*raw
    ddr=wall.get(freq)
    proj=max(ddr,baseline) if ddr is not None else None
    observed=measured.get(key+(freq,))
    rows.append(dict(P=key[0],C=key[1],D=key[2],clock_MHz=freq,hls_ms=raw,
                     calibrated_hls_ms=baseline,loader_reference_ms=ddr,projected_ms=proj,
                     hls_peak_percent=float(r["peak_percent"]),board_ms=observed["median_ms"] if observed else None,
                     peak_routed_user_budget_pct=observed["peak_user_pct"] if observed else None,
                     route_and_measurement=observed["session"] if observed else None))
for r in rows:
    if r["projected_ms"] is None:
        r["projected_frontier_at_calibrated_clocks"]=None
    else:
        r["projected_frontier_at_calibrated_clocks"]=not any(
            s["projected_ms"] is not None and s["projected_ms"]<=r["projected_ms"] and
            s["hls_peak_percent"]<=r["hls_peak_percent"] and
            (s["projected_ms"]<r["projected_ms"] or s["hls_peak_percent"]<r["hls_peak_percent"]) for s in rows)
save("fixed_buffer_projection.csv",rows)
print(f"{len(rows)} eligible tuples; {sum(r['projected_ms'] is not None for r in rows)} have same-clock controls; "
      f"{sum(r['board_ms'] is not None for r in rows)} measured")

lookup={(r["P"],r["C"],r["D"]):r for r in rows}
fig,axes=plt.subplots(1,4,figsize=(12,4.4),sharey=True)
for ax,point in zip(axes,(1,2,4,8)):
    matrix=[]
    for i,c in enumerate((1,2,4,8)):
        line=[]
        for j,d in enumerate((1,2,4,8,16)):
            r=lookup.get((point,c,d))
            status=0
            if r:
                same_slice=point==1 and d<16 and r["clock_MHz"]==300
                held=same_slice and c==8 and d==4
                status=4 if held else 3 if r["board_ms"] is not None else 2 if same_slice else 1
                r["coverage"]=["","projection","projection in tested P1 D<16 clock slice","measured","prospective validation"][status]
                r["slice_model_ms"]=(max(r["loader_reference_ms"],r["hls_ms"]-3.5*8192*1000/(point*r["clock_MHz"]*1000)) if same_slice else None)
            line.append(status)
            value=round(r["board_ms"]) if r and r["board_ms"] is not None else None
            if value is not None:
                ax.text(j,i,str(value),ha="center",va="center",fontsize=9,color="white",weight="bold")
        matrix.append(line)
    ax.imshow(matrix,vmin=0,vmax=4,cmap=ListedColormap(["#eeeeee","#e0eaf0","#91bccb","#375978","#168062"]))
    ax.set(xticks=range(5),xticklabels=[1,2,4,8,16],yticks=range(4),yticklabels=[1,2,4,8],title=f"{point} point lane"+("s" if point>1 else ""))
    ax.set_xlabel("Dimension lanes")
axes[0].set_ylabel("Centroid lanes")
from matplotlib.patches import Patch
fig.legend(handles=[Patch(color=color,label=label) for color,label in zip(["#375978","#168062","#91bccb","#e0eaf0","#eeeeee"],["Board median (ms)","Held-out board test (ms)","Untested, same model slice","Other HLS projection","No passing build"])],loc="lower center",ncol=3,frameon=False)
fig.subplots_adjust(bottom=.26,top=.9,wspace=.16)
fig.savefig(HERE/"prediction_coverage.png",dpi=180,bbox_inches="tight")
plt.close(fig)
observed_ratios=[r["board_ms"]/r["projected_ms"] for r in rows if r["board_ms"] is not None]
for r in rows:
    r["measured_or_estimated_ms"]=r["board_ms"] if r["board_ms"] is not None else r["projected_ms"]
    r["empirical_low_ms"]=r["projected_ms"]*min(observed_ratios)
    r["empirical_high_ms"]=r["projected_ms"]*max(observed_ratios)
save("fixed_buffer_projection.csv",rows)
