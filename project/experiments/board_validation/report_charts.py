"""Create report figures from checked same-board results and saved predictions."""
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
from controls import HERE, STREAM, CACHE, OLD, LARGE, ALT, HOLDOUT, read_csv, save
from report_data import board_table, e1_table

GREEN="#146b63"
BLUE="#426e9d"
RUST="#b55432"
GREY="#71818a"
plt.rcParams.update({"font.size":11,"axes.spines.top":False,"axes.spines.right":False,
                     "axes.titlelocation":"left","figure.facecolor":"white"})

def export(fig,name):
    fig.tight_layout()
    fig.savefig(HERE/name,dpi=180,bbox_inches="tight")
    plt.close(fig)

def loaders(rows):
    if not rows:return
    _,ax=plt.subplots(figsize=(8,4.45))
    for mode,letter,col,marker in [(0,"Batched, volatile",GREEN,"o"),(1,"Batched, ordinary read",BLUE,"s"),(2,"Flat stream",RUST,"^")]:
        m=[r for r in rows if r["mode"]==mode]
        ax.plot([r["clock_MHz"] for r in m],[r["GBps"] for r in m],
                marker=marker,mfc="white",color=col,label=letter,lw=1.6)
    ax.set(xticks=sorted({r["clock_MHz"] for r in rows}),ylabel="Measured read rate (GB/s)",xlabel="Linked kernel clock (MHz)",
           title="Sustained reads through the kernel memory interface")
    ax.grid(axis="y",alpha=.15);ax.legend(frameon=False,fontsize=9,loc="best")
    export(ax.figure,"ddr_clock_comparison.png")

def working_set():
    rows=read_csv(HERE/"working_sets.csv")
    curves={k:{int(r["points"]):float(r["median_ms"]) for r in rows if r["configuration"]==k}
            for k in (STREAM,CACHE)}
    if len(curves[CACHE])<3:return
    fig,ax=plt.subplots(figsize=(8.4,4.6))
    for k,label,color in ((STREAM,"Read each point every pass",GREY),(CACHE,"Keep first 2,048 points on chip",GREEN)):
        x=sorted(curves[k]); y=[curves[k][n] for n in x]
        ax.plot(x,y,marker="o",color=color,label=label,lw=2,ms=4.5)
    ax.axvline(2048,color="#9ca9a9",ls=":",lw=1)
    ax.set(title="Serving part of the dataset from on-chip memory",xlabel="Input points per pass",ylabel="Median kernel time for 1,000 passes (ms)")
    ax.legend(frameon=False);ax.grid(axis="y",alpha=.2)
    export(fig,"residency_working_set.png")
    checks=[]
    for key,vals in curves.items():
        for n in (2048,3072):
            if n in vals and n+1 in vals:
                checks.append(dict(configuration=key,contrast=f"{n} to {n+1} points",value=vals[n+1]-vals[n],unit="ms"))
        if all(n in vals for n in (3071,3072)):
            checks.append(dict(configuration=key,contrast="3071 to 3072 points",value=vals[3072]-vals[3071],unit="ms"))
    sub=curves[CACHE]; ns=[3072,4096,5120,6144,8192]
    if all(n in sub for n in ns+[2048]):
        slope,intercept=np.polyfit([(n-2048)/1024 for n in ns],[sub[n] for n in ns],1)
        for label,val,unit in (("uncached batch slope",slope,"ms per block across 1000 passes"),
                               ("cached intercept",intercept,"ms"),("intercept / all-resident time",intercept/sub[2048],"ratio")):
            checks.append(dict(configuration=CACHE,contrast=label,value=val,unit=unit))
    save("residency_contrasts.csv",checks)

def absolute_latency(rows):
    fig,ax=plt.subplots(figsize=(9.7, max(4.6,len(rows)*.38+1.25)))
    for i,r in enumerate(rows):
        predicted=r["hls_ms"]; observed=r["median_ms"]
        ax.plot([predicted,observed],[i,i],color="#b9c3c4",lw=2)
        ax.scatter(predicted,i,facecolor="white",edgecolor=BLUE,marker="s",s=36,zorder=3)
        ax.scatter(observed,i,color=GREEN,s=38,zorder=4)
        ax.text(max(predicted,observed)*1.06,i,f'{observed:,.1f}',va="center",fontsize=9)
    ax.scatter([],[],facecolor="white",edgecolor=BLUE,marker="s",s=36,label="HLS estimate")
    ax.scatter([],[],color=GREEN,s=38,label="FPGA median")
    def label(r):
        variant=" · cache" if r["configuration"]==CACHE else " · alternating" if r["configuration"]==ALT else ""
        buf=" · B2048" if r["buffer_points"]==2048 else ""
        return f'{r["P"]}/{r["C"]}/{r["D"]} · {r["clock_MHz"]} MHz{buf}{variant}'
    ax.set_yticks(range(len(rows)),[label(r) for r in rows]);ax.invert_yaxis()
    ax.set_xscale("log");ax.set_xlim(24,7500)
    ax.set_xticks([30,50,100,200,500,1000,2000,5000]);ax.xaxis.set_major_formatter(FuncFormatter(lambda x,pos:f"{x:,.0f}"))
    ax.set(xlabel="Kernel time in milliseconds (log scale)",title="Measured latency, fastest to slowest")
    ax.grid(axis="x",alpha=.15);ax.legend(loc="lower right",frameon=False,fontsize=9)
    export(fig,"all_measured_latency.png")

def point_scaling(rows):
    sub=sorted((r for r in rows if r["variant"]=="frozen" and r["C"]==r["D"]==1 and r["clock_MHz"]==300),key=lambda r:r["P"])
    if len(sub)<3:return
    fig,(left,right)=plt.subplots(1,2,figsize=(9,4.1))
    x=[r["P"] for r in sub]
    left.plot(x,[r["median_ms"]/1000 for r in sub],"o-",color=GREEN,label="FPGA median")
    left.plot(x,[r["hls_ms"]/1000 for r in sub],"s--",mfc="white",color=BLUE,label="HLS estimate")
    base=sub[0]["median_ms"]
    for r in sub:
        if r["P"]>1:left.annotate(f'{base/r["median_ms"]:.2f}×',(r["P"],r["median_ms"]/1000),xytext=(4,9),textcoords="offset points",fontsize=9)
    left.set(ylabel="Kernel time (s)",title="Same-clock point scaling")
    left.legend(frameon=False);right.bar(x,[r["peak_user_pct"] for r in sub],width=.52,color=GREEN)
    right.set(ylabel="Peak routed resource use (%)",title="Hardware cost")
    for ax in (left,right):ax.set(xlabel="Point lanes",xticks=x);ax.grid(axis="y",alpha=.15)
    export(fig,"matched_point_scaling.png")

def board_frontier(rows):
    frontier = sorted((r for r in rows if r["pareto_among_measured"]), key=lambda r:r["median_ms"])
    fig,(ax,key)=plt.subplots(1,2,figsize=(10.5,4.7),gridspec_kw={"width_ratios":[1.65,1]})
    for r in rows:
        ax.scatter(r["median_ms"],r["peak_user_pct"],s=27,color="#a5adb0")
    x=[r["median_ms"] for r in frontier]
    y=[r["peak_user_pct"] for r in frontier]
    ax.plot(x,y,"--",color=GREEN,alpha=.7,lw=1)
    ax.scatter(x,y,s=66,color=GREEN,zorder=3)
    key.axis("off")
    key.text(0,1,"Measured Pareto configurations",weight="bold",va="top",transform=key.transAxes)
    for i,r in enumerate(frontier):
        label=str(i+1)
        ax.annotate(label,(x[i],y[i]),xytext=(4,7),textcoords="offset points",color=GREEN,fontsize=9)
        config=f'{r["P"]}/{r["C"]}/{r["D"]} at {r["clock_MHz"]} MHz'
        if r["configuration"]==CACHE:config+=" · cache"
        key.text(0,.88-i*.135,f'{label}.  {config}\n     {x[i]:,.2f} ms   |   {y[i]:.2f}%',va="top",transform=key.transAxes,fontsize=10)
    ax.set_xscale("log")
    ax.set(xlabel="Median board time (ms, log scale)",ylabel="Peak routed use (% of kernel budget)",title="Latency and hardware cost")
    ax.grid(alpha=.15)
    export(fig,"all_measured_pareto.png")

if __name__=="__main__":
    rows=board_table()
    loaders(e1_table());absolute_latency(rows);point_scaling(rows);working_set();board_frontier(rows)
