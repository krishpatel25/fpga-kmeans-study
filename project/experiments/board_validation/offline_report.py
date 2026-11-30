"""Write a one-slide-per-page evidence report from the completed board trials."""
import csv
import math
from pathlib import Path
from statistics import median
import fitz
from controls import HERE, CACHE, STREAM, LARGE, OLD, ALT, HOLDOUT, read_csv
from report_data import board_table, e1_table, doubling, predictions

W,H = 960,540
INK=(.08,.16,.19); GREEN=(.06,.40,.36); MUTE=(.30,.37,.39); LINE=(.80,.84,.82)
doc=fitz.open()

def box(pg, xy, value, size=17, bold=False, color=INK):
    value=str(value).replace("–","-").replace("≥",">=")
    rect=fitz.Rect(*xy)
    room=pg.insert_textbox(rect,str(value),fontname="hebo" if bold else "helv",fontsize=size,color=color,lineheight=1.15)
    if room<0:raise ValueError((rect,str(value),room))

def slide(section,title,context=""):
    pg=doc.new_page(width=W,height=H)
    box(pg,(36,26,88,71),section,30,True,GREEN)
    box(pg,(88,27,930,100),title,28,True)
    if context:box(pg,(89,102,919,163),context,15,False,MUTE)
    return pg

def note(pg,text):
    pg.draw_line((88,469),(911,469),color=LINE,width=.9)
    box(pg,(89,481,914,532),text,12,False,MUTE)

def table(pg,headers,rows,widths,y=173,step=41,fs=16):
    x=89
    for field,w in zip(headers,widths):
        box(pg,(x,y,x+w-5,y+33),field,fs-2,True,GREEN)
        x+=w
    for i,row in enumerate(rows):
        top=y+34+i*step
        pg.draw_line((89,top-5),(89+sum(widths),top-5),color=LINE,width=.65)
        x=89
        for value,w in zip(row,widths):
            box(pg,(x,top+2,x+w-4,top+step-1),value,fs)
            x+=w

def blocks(pg,items):
    for i,(key,body) in enumerate(items):
        y=162+i*98
        box(pg,(90,y,295,y+71),key,19,True,GREEN)
        box(pg,(299,y,906,y+85),body,16)
        if i<len(items)-1:pg.draw_line((90,y+78),(906,y+78),color=LINE,width=.7)

def cfg(r):return f'{r["P"]}/{r["C"]}/{r["D"]}'

def presentation(rows, ddr):
    """Produce the distinct class talk with the matched intervention as its deep dive."""
    global doc
    doc=fitz.open()
    by={r["configuration"]:r for r in rows}
    b,other,cache=by[STREAM],by[OLD],by[CACHE]
    p=slide("1","How much parallelism can a K-means accelerator use?","Ultra96-V2  |  Fixed-work Pendigits clustering  |  8,192 points, eight centroids and 16 coordinates")
    blocks(p,[("Goal","Find which combination of point, centroid and dimension lanes gives the shortest measured kernel time within the FPGA's resource budget."),
              ("Work held fixed","One point occupies 32 bytes. The baseline reads every point once per pass and updates the centers after all 8,192 points. Each design runs 1,000 passes."),
              ("The experiment","Choose promising designs in synthesis, measure them on the same board, then change where the data comes from to test the timing explanation.")])
    note(p,"Our measurements include the kernel's off-chip reads and centroid updates. Time to convergence is a different performance question.")
    p=slide("2","The FPGA reverses the predicted finalist ranking","Both designs use eight centroid lanes and 16 dimension lanes. The point count and linked clock differ.")
    table(p,["Point lanes","Clock","HLS estimate","FPGA median","Routed DSPs"],[
       [r["P"],f'{r["clock_MHz"]} MHz',f'{r["hls_ms"]:.2f} ms',f'{r["median_ms"]:.2f} ms',r["DSP"]] for r in (b,other)],
       [137,144,173,175,176],190,57)
    box(p,(90,363,902,446),f'The one-lane design finishes {other["median_ms"]-b["median_ms"]:.2f} ms sooner and uses half as many DSPs. What do both designs still have to wait for?',20,True)
    note(p,"Median of ten timed invocations after a warm-up. Both images passed the CPU reference checks on the same board.")
    p=slide("3","How we compared the designs","Point lanes handle independent samples. Each point lane compares centroids, and each distance engine compares coordinates.")
    blocks(p,[("Explore","Sweep lane counts, stream buffer capacities and target clocks. For each tuple, compare passing synthesis results in milliseconds."),
              ("Implement","Check routed resource use, timing and the linked kernel clock. Use the corresponding boot image, host and xclbin for every board test."),
              ("Validate","Compare final centers and distortion with the integer CPU reference on every measured launch. Save both kernel-only and transfer-inclusive time.")])
    note(p,"The 1,024-point buffer is a staging area for DDR reads. Data held in an ordinary stream buffer is fetched again on the next pass.")
    p=slide("4","Reading the data takes almost as long as K-means","A separate FPGA kernel reads exactly the same logical point payload, in the same batch structure, and checks its result.")
    table(p,["Kernel clock","K-means","Reader only","Read rate"],[
       [f'{f} MHz',f'{r["median_ms"]:.2f} ms',f'{ddr[f,0]["median_ms"]:.2f} ms',f'{ddr[f,0]["GBps"]:.2f} GB/s'] for f,r in [(200,b),(300,other)]],
       [195,196,196,210],187,56)
    box(p,(90,365,901,450),"This suggests a direct test. Keep the arithmetic and clock fixed, then reduce the number of bytes crossing the memory interface.",19)
    note(p,"Timed reads passed checksum checks. Some untimed first launches returned the original sentinel. A separate changing-checksum probe verified fresh timed outputs.")
    p=slide("4","What changes when a quarter of the points stay on chip?","Same 1/8/16 design, same 200 MHz clock and same 1,000 passes. The new design preloads the first 2,048 points once.")
    p.insert_image(fitz.Rect(89,145,620,449),filename=str(HERE/"residency_working_set.png"),keep_proportion=True)
    box(p,(643,173,915,206),"Full dataset",18,True,GREEN)
    box(p,(643,217,918,300),f'{b["median_ms"]:.2f} ms streaming\n{cache["median_ms"]:.2f} ms with the cache',18)
    box(p,(643,306,915,449),f'Logical traffic falls by 24.975%. The measured time changes by {100*(cache["median_ms"]/b["median_ms"]-1):+.1f}%.',16)
    note(p,"At 2,048 points the entire subset is resident in the cached design. Larger subsets add streamed points. Each marker represents repeated board runs on identical input prefixes.")
    p=slide("5","What can we conclude?","The board and workload define the scope of the ranking.")
    blocks(p,[("Measured winner",f'{cfg(rows[0])} at {rows[0]["clock_MHz"]} MHz, {rows[0]["variant"]}, B{rows[0]["buffer_points"]}: {rows[0]["median_ms"]:.2f} ms per run.'),
              ("Where to add hardware","Extra point lanes can help on the arithmetic-heavy slice. On the fast streaming slice, measure the rate at which points reach the kernel before adding more distance engines."),
              ("Evidence limits","One board and one fixed input set. The loader benchmark and resident-data experiment test the input path. Individual AXI or DDR stall cycles would need performance counters.")])
    note(p,"Full study data, routed evidence and the preregistered forecast comparisons are in the project report.")
    dest=HERE/"FPGA_Kmeans_class_presentation.pdf"
    doc.save(dest,garbage=4,deflate=True)
    with fitz.open(dest) as actual:
        assert len(actual)==6 and all(page.get_text().strip() for page in actual)
    print(dest,len(doc),"slides")

def main():
    rows=board_table(); by={r["configuration"]:r for r in rows}
    required={CACHE,STREAM,LARGE,OLD,ALT,*HOLDOUT}
    assert required<=by.keys(),f"board results pending: {required-by.keys()}"
    ddr={(r["clock_MHz"],r["mode"]):r for r in e1_table()}
    assert all((f,m) in ddr for f in (100,150,200,300) for m in range(3))
    frozen=[r for r in rows if r["variant"]=="frozen" and r["buffer_points"]==1024]
    hls=doubling()[:3]; b=by[STREAM]; cache=by[CACHE]; slow=by["p1_c1_d1_b1024_f300"]; fast=rows[0]
    p=slide("1","How does parallel hardware change K-means latency?","CMU 18-643  |  Pendigits clustering on an Ultra96-V2  |  Vitis HLS 2023.2")
    blocks(p,[("Workload","8,192 points, 16 signed 16-bit coordinates and eight fixed initial cluster centers. Each pass compares every point with all centers, then updates their means."),
              ("Performance metric","Median FPGA kernel time for 1,000 full Lloyd passes, including the kernel's DDR reads. Fixed passes keep the work identical across designs. The proposal originally specified convergence."),
              ("Design choices","Point lanes process different samples. Centroid lanes compare different centers. Dimension lanes evaluate more terms in one squared distance. We also test buffer capacity and routed clock.")])
    note(p,"Each packed point is 32 bytes. A full-streaming run requests 262.144 MB of point payload. Routed peak use is the maximum LUT, FF, BRAM or DSP percentage of the remaining user budget.")
    p=slide("1","What changed after the proposal?","We kept the assignment and centroid-update math. Three changes made it easier to compare implementations and test the predicted bottleneck.")
    blocks(p,[("Fixed work","The proposal timed clustering until termination. We fixed the workload at 1,000 passes so that every configuration reads and processes the same points the same number of times."),
              ("Integer reference","The proposal named scikit-learn. The measured host checks centers and distortion against an integer CPU implementation using the kernel arithmetic. That checks agreement at the implemented precision."),
              ("Clock and traffic","We screened multiple clock targets to capture timing differences across designs. Independent DDR reads and a cached-prefix control let us test why a fast HLS estimate can lose on the board.")])
    note(p,"Pendigits input and starting centers are identical across full-workload comparisons. The annotated proposal records the original plan alongside the implementation changes.")
    p=slide("2","From the design grid to physical measurements","Use the sweep to select candidates. Use the FPGA to check their predicted ranking and performance.")
    blocks(p,[("Sweep","2,100 original combinations = 100 lane tuples x 3 buffers x 7 clock targets. The archive contains 83 timeouts. The focused grid limits point lanes to 1, 2, 4 or 8; 75 of 80 tuples passed at B1024."),
              ("Select and route","For each tuple, select the lowest HLS latency among passing resource and clock screens. Verify the routed timing report and the hardware handoff signal at the kernel clock pin."),
              ("Time and verify","Use one warm-up plus ten timed invocations on the same board. Check every final center coordinate and cluster distortion against the integer CPU reference. Save kernel and transfer-inclusive time.")])
    note(p,"The host's transfer-inclusive timer covers input writes, kernel execution and readback. Both timers exclude reference computation and runtime setup. Configuration names list point/centroid/dimension lanes.")
    p=slide("3","How the three parallelism choices behave","HLS matched pairs at a 1,024-point buffer. The other two lane counts are fixed; each tuple uses its lowest-latency passing clock.")
    table(p,["Lane count doubled","Matched pairs","Median latency reduction","Median peak-use increase"],
          [[r["knob"].capitalize(),r["pairs"],f'{r["median_latency_reduction_pct"]:.1f}%',f'{r["median_peak_increase_pp"]:.1f} pp'] for r in hls],[195,135,238,240],183,50)
    box(p,(90,383,901,452),"Point lanes offer the largest typical latency reduction. Dimension lanes deliver a smaller typical reduction with less added hardware. The effect depends on the other two lane counts.",18)
    note(p,"pp means percentage points. Resource percentages on this slide are HLS device estimates. Board Pareto results use the routed kernel's resource percentages.")
    p=slide("3","Did the results support our proposal hypothesis?","We expected more lanes to reduce latency until memory access or hardware limits took over. The data support that prediction conditionally.")
    blocks(p,[("Point lanes: supported","At 300 MHz with one centroid and one dimension lane, eight point lanes delivered 7.04x the throughput of one. Among the fast streaming finalists, independent reader times were already close to kernel times."),
              ("Centroid lanes: partial","We expected point reuse to shorten latency. Doubling centroid lanes saved 7.4% at the median under clock selection, but 0% in the nine matched 300 MHz HLS pairs. BRAM-port contention was not directly measured."),
              ("Dimension lanes: supported","Doubling dimension lanes at 300 MHz reduced estimated latency by 29.6% at the median, for 4.6 percentage points more peak use. At 1/1, the 300 MHz board time fell from 4,330 to 233 ms going from D1 to D16.")])
    note(p,"Proposal slide 14 states the predictions. See the matched HLS pairs, measured point-scaling series, and same-board reader and residency controls. Routing complexity was proposed but not independently quantified.")
    p=slide("3","Which resource would buy more performance?","Two ways to answer: screen existing HLS schedules against a larger hypothetical device, then check what helped on the actual FPGA.")
    blocks(p,[("DSP capacity","At B1024, relaxing only the DSP budget to 512 slices admits 4/8/16 at 300 MHz. Its HLS estimate is 30.46 ms versus 42.79 ms for the fastest passing frozen build. The Ultra96-V2 has 360 DSPs."),
              ("Other budgets","Doubling only LUT, FF or BRAM capacity leaves the best frozen HLS estimate at 42.79 ms. These figures reuse existing synthesis schedules and cannot predict routing on another device."),
              ("Measured choice",f'On the existing board, using 15 available BRAM blocks to cache points reduced elapsed time from {b["median_ms"]:.2f} to {cache["median_ms"]:.2f} ms. A design can benefit from using spare BRAM without requiring a larger FPGA.')])
    note(p,"The 300 MHz batched reader alone takes 112.53 ms for the same payload. Adding DSPs shortens the HLS compute estimate; with this input path, we expect little benefit on the FPGA.")
    p=slide("3","Measured latency across the frozen configurations","Same 8,192 points and 1,000 passes. Values are physical board medians unless marked HLS.")
    initial=read_csv(HERE/"measured_grid.csv")
    table(p,["P/C/D","MHz","HLS (ms)","FPGA (ms)","Total (ms)","Peak use"],[
       [cfg(by[r["configuration"]]),r["clock_MHz"],f'{float(r["hls_ms"]):,.1f}',f'{float(r["board_median_ms"]):,.2f}',f'{float(r["total_median_ms"]):,.2f}',f'{float(r["routed_peak_user_budget_pct"]):.1f}%'] for r in initial],
       [139,95,150,150,150,125],148,31,15)
    note(p,"The one-point-lane finalist wins the head-to-head despite its slower linked clock. The best measured configuration in the expanded experiment is reported separately.")
    p=slide("3","Which measured designs trade speed for hardware?","Moving left reduces measured latency. Moving down reduces the highest routed resource percentage. Green points are Pareto-optimal among the measured designs.")
    p.insert_image(fitz.Rect(87,147,914,460),filename=str(HERE/"all_measured_pareto.png"),keep_proportion=True)
    note(p,"The cache and streaming 1/8/16 designs both peak at 35.56% DSP use. The cache is faster and uses 15 more BRAM blocks, an increase that the maximum-percentage metric hides.")
    p=slide("4","What limits the two streaming finalists?","Independent FPGA reader. Mode 0 copies the K-means loader, mode 1 removes volatile, mode 2 streams a flat read loop and computes the same checksum.")
    table(p,["Clock","Batched volatile","Batched ordinary","Flat stream","K-means"],[
       [f"{f} MHz",f'{ddr[f,0]["median_ms"]:.2f} ms',f'{ddr[f,1]["median_ms"]:.2f} ms',f'{ddr[f,2]["median_ms"]:.2f} ms',f'{by[STREAM if f==200 else OLD]["median_ms"]:.2f} ms' if f in (200,300) else ""] for f in (100,150,200,300)],
       [138,190,185,166,141],170,44)
    box(p,(90,390,909,458),"The 200 and 300 MHz comparisons support a limit along the off-chip input path. The read-only benchmark includes its own local scheduling and checksum work.",16)
    note(p,"Every timed read was checked. Some untimed first launches left the result sentinel unchanged. A changing-checksum probe verified fresh outputs on later launches. Hardware counters would be needed to locate individual stalls.")
    p=slide("4","Reducing off-chip traffic with resident points","Hold 1/8/16, B1024, 200 MHz, input order, arithmetic and iteration count fixed. Keep the first 2,048 points on chip across passes.")
    table(p,["Design","Point traffic","HLS","FPGA","Routed BRAM"],[
      [label,f'{r["logical_point_bytes"]/1e6:.3f} MB',f'{r["hls_ms"]:.2f} ms',f'{r["median_ms"]:.2f} ms',r["BRAM"]] for label,r in [("Stream all",b),("Cache prefix",cache)]],
      [166,180,148,148,169],182,49)
    observed=cache["median_ms"]; interpretation=("falls in the overlap range" if 81<=observed<=84 else "falls in the serial-service range" if 92<=observed<=97 else "falls outside both ranges")
    box(p,(90,346,904,452),f'A 24.975% drop in logical DDR point traffic changes kernel time by {100*(observed/b["median_ms"]-1):+.1f}%. We predicted 81-84 ms with substantial overlap or 92-97 ms with serialized service. The measured median {interpretation}.',18)
    extra_bram=cache["BRAM"]-b["BRAM"]
    note(p,f'The cache adds {extra_bram} BRAM blocks. Both designs peak at 35.56% DSP utilization. The measured time saving per added BRAM is {(b["median_ms"]-observed)/extra_bram:+.2f} ms over 1,000 passes. Traffic counts represent logical input payload.')
    p=slide("4","How much time does the on-chip part take?","Matched input prefixes on both images. The cached image keeps up to 2,048 points resident throughout the 1,000 passes.")
    p.insert_image(fitz.Rect(88,145,630,450),filename=str(HERE/"residency_working_set.png"),keep_proportion=True)
    contrast={r["contrast"]:float(r["value"]) for r in read_csv(HERE/"residency_contrasts.csv") if r["configuration"]==CACHE}
    resident=next(float(r["median_ms"]) for r in read_csv(HERE/"working_sets.csv") if r["configuration"]==CACHE and r["points"]=="2048")
    box(p,(646,174,905,310),f'All-resident prefix: {resident:.2f} ms.\nFitted intercept: {contrast["cached intercept"]:.2f} ms.\nEach extra 1,024 streamed points adds {contrast["uncached batch slope"]:.2f} ms.',16)
    box(p,(646,320,905,451),"The intercept matches the measured prefix. The 10-14 ms prediction for that prefix alone was too low.",15)
    note(p,f'Crossing 3,072 to 3,073 points changed the cached median by {contrast["3072 to 3073 points"]:+.3f} ms. The predicted 1 ms batch-boundary penalty did not appear. Each subset has three timed repeats.')
    p=slide("4","Does point-level parallelism scale on its own?","Hold centroid lanes = 1, dimension lanes = 1, B1024 and the linked 300 MHz clock fixed.")
    line=sorted((r for r in frozen if r["C"]==r["D"]==1),key=lambda r:r["P"])
    table(p,["Point lanes","FPGA median","Speedup","Peak use","Routed LUTs"],[
      [r["P"],f'{r["median_ms"]:,.2f} ms',f'{slow["median_ms"]/r["median_ms"]:.2f}x',f'{r["peak_user_pct"]:.2f}%',f'{r["LUT"]:,}'] for r in line],[145,190,145,155,165],175,46)
    note(p,"This isolates the point-lane choice. The separate 1/8/16 versus 2/8/16 finalist comparison changes both point lanes and clock and is interpreted as a design-level ranking.")
    p=slide("4","Can we predict an unmeasured configuration?","We registered three forecasts for 1/8/4 at 300 MHz before the bitstream ran. The two corrected forecasts differ by about 77 ms.")
    pred=[r for r in predictions(rows) if r["configuration"]==HOLDOUT[2]]
    table(p,["Forecast","Predicted time","Measured time","Measured minus predicted"],[[r["model"],f'{r["forecast_ms"]:.2f} ms',f'{r["observed_ms"]:.2f} ms',f'{r["observed_minus_forecast_ms"]:+.2f} ms'] for r in pred],[247,155,155,258],175,47)
    box(p,(90,369,909,456),"The 3.5-cycle correction missed by 0.09 ms here. It also describes the measured 1/1/1 and 1/8/8 cases at 300 MHz. On 8/1/1, raw HLS came closer, missing by only 0.28 ms.",16)
    note(p,"Earlier test: four of five preregistered configurations were within 10% of raw HLS. The exception was 1/8/8, which ran 13.5% faster. Its matching routed build's HLS report gives 26 cycles per point group.")
    p=slide("4","Where have predictions been tested?","Frozen kernel, 1,024-point buffer. Each square represents one lane configuration at its lowest-latency passing HLS build.")
    p.insert_image(fitz.Rect(55,146,920,457),filename=str(HERE/"prediction_coverage.png"),keep_proportion=True)
    note(p,"11 of 75 eligible configurations have direct board measurements. The 1/8/4 prospective test supports the correction within a narrow design slice. Accuracy across the 64 unmeasured designs remains open.")
    p=slide("4","Could an unmeasured streaming design win?","Use physical medians wherever a configuration was measured. For the other 64 passing frozen designs, compare same-clock loader and calibrated HLS estimates.")
    grid=read_csv(HERE/"fixed_buffer_projection.csv")
    candidate=min((r for r in grid if not r["board_ms"]),key=lambda r:float(r["projected_ms"]))
    blocks(p,[("Measured winners",f'The frozen 1/8/16 design took {b["median_ms"]:.2f} ms at 200 MHz. Its separately measured cached-prefix variant took {cache["median_ms"]:.2f} ms and appears on the all-design measured frontier.'),
              ("Fastest untested estimate",f'{candidate["P"]}/{candidate["C"]}/{candidate["D"]} at {candidate["clock_MHz"]} MHz projects to {float(candidate["projected_ms"]):.1f} ms. Scaling by the full observed board/model ratio range gives {float(candidate["empirical_low_ms"]):.1f} to {float(candidate["empirical_high_ms"]):.1f} ms.'),
              ("What is still possible","That range is a sensitivity check from 11 selected designs. An untested design can fall outside it. Routing failures and unfamiliar schedules also limit extrapolation.")])
    note(p,"Selection used the fastest passing HLS build per tuple. This ranks candidates under that policy; it cannot certify a global FPGA optimum. The CSV retains the original forecasts even where board measurements supersede them.")
    p=slide("4","Separating buffer size from accumulator scheduling","Hold 2/8/16 and the 300 MHz clock fixed. Each comparison changes one design choice.")
    table(p,["Implementation","Buffer","HLS","FPGA","Routed LUTs","Routed BRAM"],[
      [label,r["buffer_points"],f'{r["hls_ms"]:.2f} ms',f'{r["median_ms"]:.2f} ms',f'{r["LUT"]:,}',r["BRAM"]] for label,r in [("Frozen",by[OLD]),("Frozen",by[LARGE]),("Alternating",by[ALT])]],
       [163,91,137,133,150,137],177,50)
    box(p,(90,359,907,457),f'Doubling the frozen buffer changes measured kernel time by {100*(by[LARGE]["median_ms"]/by[OLD]["median_ms"]-1):+.2f}%. At the same B2048 size, alternating accumulators change measured time by {100*(by[ALT]["median_ms"]/by[LARGE]["median_ms"]-1):+.2f}%. The HLS schedule improvement alone does not predict the board gain.' ,16)
    buffer_in_range=112 <= by[LARGE]["median_ms"] <= 113
    schedule_within=abs(by[ALT]["median_ms"]/by[LARGE]["median_ms"]-1)<=.01
    note(p,f'Prospective tests: frozen B2048 {"met" if buffer_in_range else "missed"} the 112–113 ms forecast. The alternating variant {"fell within" if schedule_within else "exceeded"} the predicted 1% difference from that matched control.')
    p=slide("4","Which predictions missed?","These predictions were registered before their corresponding tests. The archive preserves the competing predictions, input sizes and raw timing logs.")
    table(p,["Test","Forecast","Board result"],[
      ["Cache 25%, full workload","81–84 ms or 92–97 ms","94.70 ms; second range held"],
      ["Fully cached 2,048 points","10–14 ms","17.28 ms"],
      ["Cross 3,072 to 3,073 points","At least 1 ms slower","0.006 ms faster"],
      ["1/8/4 at 300 MHz","829.28 or 752.36 ms","752.27 ms; second forecast held"],
      ["Frozen B2048 at 300 MHz","112–113 ms",f'{by[LARGE]["median_ms"]:.2f} ms'],
      ["Alternating vs frozen B2048","Within 1%",f'{100*(1-by[ALT]["median_ms"]/by[LARGE]["median_ms"]):.2f}% faster']
      ],[285,233,304],155,41,15)
    note(p,"Negative results distinguish the models. The smaller working-set comparisons used three timed trials per image and size. Full-workload comparisons used ten.")
    p=slide("4","Which effects still need an explanation?","Three observations can guide future tests. This study establishes their magnitudes on one board.")
    blocks(p,[("Compute timing","At D=16, three compute-limited board runs exceeded raw HLS by 13.2–13.9 ms over 1,000 passes. At C=D=1, the HLS excess cycles per point group declined as point lanes increased. The cause remains open."),
              ("Buffer timing","A larger buffer can expose more initial fill or final drain time each pass. The matched 3.29% slowdown is measured. Attributing that change to fill and drain would require hardware counters."),
              ("Repeatability","Three initial DDR warm-ups returned the sentinel. Every timed read later passed. The headline comparisons use a single primary session per image; ten launches measure within-session spread only.")])
    note(p,"The 200 and 300 MHz K-means finalists use different lane counts. Same-clock loader controls support an input-path explanation. Independent boot sessions would test whether their ranking persists.")
    p=slide("5","What these measurements establish","The physical winner is the fastest measured design on this workload. Unrouted candidates remain estimates.")
    blocks(p,[("Best observed",f'{fast["configuration"]} took {fast["median_ms"]:.2f} ms kernel time and {fast["total_median_ms"]:.2f} ms with transfers and readback. Its peak user-resource utilization was {fast["peak_user_pct"]:.2f}%.'),
              ("Evidence limits","One Ultra96-V2 board and one quantized Pendigits subset. Ten repeated launches estimate within-session variability. Handoff clock values are verified design connections, not direct frequency-counter readings."),
              ("What to test next","To distinguish DDR devices from the PL-to-PS path, profile transaction and stall counters. More datasets and a second board would test how broadly the measured ranking generalizes.")])
    note(p,"The fixed-work metric measures repeated assignment and update latency. The study does not measure clustering quality, time to convergence, board power or an optimum over every possible implementation.")
    p=slide("6","Artifacts and reproduction","Archived source and run bundles are sufficient to identify the software, hardware, inputs and measurements.")
    blocks(p,[("Hardware","Frozen Vitis kernel, private partial sums, shared divider, two-slot input loader, alternating-state variant, cached-prefix variant and an independent read-only FPGA benchmark."),
              ("Board bundles","Each configuration folder contains its matching BOOT.BIN, a.xclbin, host executable, data when needed, checksum manifest and run script. Keep the host and boot file paired with the image."),
              ("Raw evidence","Per-launch correctness and kernel timings, transfer-inclusive timings, routed utilization and timing, Linux boot IDs, linked-clock handoffs, registered predictions and analysis scripts.")])
    note(p,"Main ECE010 project: /scratch/643_vitis_krishp2/project. The local report CSVs and figures live under project/experiments/board_validation. Read the evidence bundle's README for the folder map.")
    p=slide("7","How to audit the conclusions","Each headline can be traced to a saved artifact. Predictions and measured results are labeled separately.")
    blocks(p,[("Ranking and cost","fixed_work_all.csv gives each median, min, max, transfer-inclusive time and routed resources. measured_grid.csv retains the original eight-design comparison."),
              ("Memory mechanism","ddr_same_board.csv, ddr_scaling.csv, ddr_freshness.csv, working_sets.csv and residency_contrasts.csv cover the bandwidth, verification and residency controls."),
              ("Prediction audit","The original five forecasts and the later prospective controls were saved before their respective board runs. forecasts_vs_board.csv reports the observed minus predicted value for every available forecast.")])
    note(p,"All values belong to this experiment and configuration selection. The marked-up proposal records changes to the baseline, workload, resource metric and measurement plan.")
    dest=HERE/"FPGA_Kmeans_board_report.pdf"
    doc.save(dest,garbage=4,deflate=True)
    with fitz.open(dest) as loaded:
        assert len(loaded)==len(doc) and all(p.get_text().strip() for p in loaded)
    print(dest,len(doc),"slides")
    presentation(rows,ddr)

if __name__=="__main__":main()
