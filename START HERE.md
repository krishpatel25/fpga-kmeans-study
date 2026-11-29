# FPGA K-means project handoff

## What we are studying

We are finding which hardware configurations reduce Lloyd K-means kernel latency on the Ultra96-V2 and how much FPGA capacity they use. The workload is a fixed Pendigits sample of 8,192 points with 16 signed 16-bit coordinates each, eight deterministic initial centroids, and 1,000 Lloyd iterations. The test compares final centroids and cluster distortion against an independent integer reference. The study measures accelerator performance on this fixed workload.

A label like 1/8/16 means one point lane, eight centroid lanes and sixteen dimension lanes. Point lanes process separate points concurrently. Centroid lanes compare a point with several centers concurrently. Dimension lanes calculate several squared coordinate differences concurrently. The buffer size controls how many points each on-chip buffer slot holds. Each iteration streams every point from DDR through the BRAM buffers. The consumer picks the nearest centroid, updates lane-private sums and counts, and the kernel then merges those sums and updates all centers before the next iteration.

## Where to read the live code and reports

The authoritative project on ECE010 is:

    /scratch/643_vitis_krishp2/project

Use this path on the course machine. Read the active source in src/kmeans_config.h and src/lloyds_algorithm_top.cpp, then the host in kmeans_host/main.cpp and the reference test in tb/test_kmeans.cpp. Follow lloyds_algorithm_top through process_iteration, produce_batches, consume_batches, compute_batch, process_point_group and update_centres. Inputs and dataset provenance are in data/pendigits. The clock and buffer study is in experiments/clock_buffer_grid. Read STUDY.md and latest, then check the remote per-run synthesis reports and build flags before making performance claims.

The final eight board builds used the frozen source verified from experiments/clock_buffer_grid/src on ECE010. Their isolated build root on ECE010 and ECE024 is:

    /scratch/643_vitis_krishp2/board_eight_20261127_v1

Each remote machine has its own scratch. Read work/<configuration>/correctness.log, export.log, link.log and the implementation reports under _x. Finished hardware bundles are under delivery/<configuration>. The build scripts pin source and parameters, select the platform clock ID, check timing and verify the kernel clock pin in the hardware handoff. The Vitis setup is /afs/ece.cmu.edu/class/ece643/software/xilinxVitis/Vitis/2023.2/settings64.sh. The part is xczu3eg-sbva484-1-i.

### SSH and the Mac sockets

Run these commands from Krish’s Mac. Check that the socket still has a live SSH master:

    ssh -S /private/tmp/ece010-krishp2.sock -O check krishp2@ece010.ece.local.cmu.edu
    ssh -S /private/tmp/ece010-krishp2.sock krishp2@ece010.ece.local.cmu.edu

If the master is gone, open a new authenticated session with a fresh socket name:

    ssh -M -o ControlPersist=30m -S /private/tmp/ece010-kmeans-new.sock krishp2@ece010.ece.local.cmu.edu

Then on ECE010:

    cd /scratch/643_vitis_krishp2/project
    ls src experiments/clock_buffer_grid data/pendigits

ECE024 used /private/tmp/ece024-codex-peak.sock and krishp2@ece024.ece.local.cmu.edu. Socket names are local, session-specific and tied to the authenticated user. A teammate should use their own course account and authorized access or the shared copies in this folder. From another chat, ask it to read this handoff, inspect the scratch source through a live socket if it has access, and compare the exact build reports with the CSVs before drawing conclusions.

## What we changed and learned

- Moving the shared centroid and dimension loops outside the per-lane arithmetic let HLS schedule multiple points together for compute-heavy configurations. We also blocked unintended outer centroid-group unrolling so each configured knob represents the intended hardware.
- Lane-private sums prevent two lanes from writing the same state. Consecutive groups within one lane can still update the same cluster. In an earlier matched 150 MHz report, one point lane at II=1 and two point lanes at II=2 each sustained one point per cycle on average inside the consumer. Check the exact loop and report before generalizing.
- Sharing the integer centroid divider substantially reduced LUT utilization with a small estimated latency penalty in the matched experiment. Double buffering lets a DDR producer fill one block while the consumer processes another. Larger buffers reduce batch overhead and can help loader-limited cases, with additional BRAM cost.
- The broader archived sweep attempted 2,100 clock, buffer and lane combinations. The reduced study keeps 1, 2, 4 and 8 point lanes and fixes the main board comparison at 1,024 points per buffer. Each board configuration uses one selected clock. A synthesis timeout leaves feasibility unknown. The Pareto resource score is the maximum of the DSP, BRAM, LUT and FF utilization percentages.
- The older handoff and optimization plots preserve intermediate results. Use the final-grid results and exact board manifest for current comparisons. The alternate-state 2,048-point routed experiment is separate from the eight packages and has no comparable board result in this bundle.

## Board results and remaining runs

The three complete measurement sets passed their warm-up and ten timed trials with zero mismatches. Board comparison.csv includes the exact estimates and measured medians.

- 1/1/1 at 300 MHz measured 4,329.53 ms versus 4,425.08 ms estimated, 2.16% below HLS.
- 1/8/16 at 200 MHz measured 110.85 ms versus 45.68 ms estimated, 2.43 times the estimate.
- 2/8/16 at 300 MHz measured 115.67 ms versus 42.79 ms estimated, 2.70 times the estimate.

The one-lane finalist is the fastest measured so far and gives a 39.1 times speedup over the baseline. HLS ranked the two-lane finalist first. The board ranking compares complete configurations at different clocks. Validation passed for the outputs. The linked clock is recorded in the hardware handoff and run logs. Live clock and DDR stalls were not measured. DDR stalls remain a hypothesis.

Krish runs p1_c1_d16_b1024_f300. It gives a same-clock dimension-lane comparison with the baseline. The teammate runs p1_c2_d16_b1024_f150, p1_c4_d16_b1024_f100, p1_c8_d8_b1024_f300 and p2_c1_d1_b1024_f300. The last one gives a same-clock point-lane comparison against the baseline. Check for incoming results before repeating a configuration.

## How to run each package

Open the desired configuration inside Board packages on the Mac. On the board use the matching course boot setup. Back up the current SD root BOOT.BIN once before replacing it. For Krish’s board the IP was 192.168.2.1. Change it if your board uses another address.

    ssh root@192.168.2.1 'cd /run/media/mmcblk0p1 && cp -n BOOT.BIN BOOT.BIN.backup'
    scp -r BOOT.BIN kmeans_host a.xclbin data run_board.sh configuration.txt SHA256SUMS root@192.168.2.1:/run/media/mmcblk0p1/
    ssh root@192.168.2.1 'sync && reboot'

After the reboot:

    ssh root@192.168.2.1 'cd /run/media/mmcblk0p1 && sh run_board.sh'

Save the entire measurements directory printed by the script into the matching package folder. Copy back with scp -r. Keep all trial logs, timing.csv and summary.txt. Verify 10 timed samples, hardware mode, matching configuration, and zero mismatches. Reuse the same workload and runner. Report the median, min and max kernel time and retain transfer-inclusive timings. Record the physical board used. A common reference build run on both boards can help quantify a board-to-board offset if needed.

## What to finish for the report

1. Collect the five outstanding board runs and update Board comparison.csv and the measured latency plot. Report the fastest measured design and the board versus HLS errors.
2. Confirm that HLS cycle counts match the exact exports for the eight images. Keep synthesis estimates, routed feasibility and FPGA event timings distinct. The 1/8/8 image required a timing-focused reroute at the same 300 MHz and passed with +0.048 ns setup slack.
3. Use same-clock matched pairs for individual knob effects where available. For the different-clock centroid packages, label both clock and latency. Nominal cycles derived from latency and linked frequency assume the linked frequency is active.
4. If time allows, measure sustained sequential DDR bandwidth through the same FPGA AXI path and check the live kernel clock. The read-only estimate is bytes read per iteration divided by sustained bandwidth. A full pass reads 262,144 bytes of points, or 262,144,000 bytes over 1,000 iterations. Compare the measured read bound with kernel time before attributing the gap to memory.
5. In the report, explain the shared divider, loop scheduling, double buffering, the area versus latency trade-off and where HLS rankings agree or disagree with the board. Include build versions, workload, chosen clocks and measurement protocol.

## What is in the Drive folder

- Board packages contains all eight matched boot, host, xclbin and input bundles, build evidence and confirmed measurements.
- Board comparison.csv is the hardware and HLS comparison for those eight configurations.
- HLS/final grid contains the retry-aware sweep tables, Pareto plots and historical implementation evidence. Open max_clock for the fixed-buffer latency heatmap, resource rows and clock/buffer comparison. Open point_lanes_1_to_8 for matched lane effects, resource analysis and prediction validation plots. Those plots analyze HLS data.
- Code contains local source snapshots and build, synthesis and analysis scripts. Use the ECE010 frozen source and hashes for exact build reproduction.
- Pendigits contains the processed dataset, initial centers and provenance. History contains the older handoff and before/after divider and buffer results.
