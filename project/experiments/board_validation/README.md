# Ultra96 K-means study

The hardware question is how much parallel distance calculation helps when the FPGA must also read all the input points. Every main comparison uses the same 8,192 Pendigits samples, eight initial centers, 16 signed 16-bit coordinates and 1,000 full Lloyd passes. A configuration named `p2_c8_d16_b1024_f300` uses two point lanes, eight centroid lanes, sixteen dimension lanes, a 1,024-point stream buffer and a linked 300 MHz kernel clock.

## Experiments and evidence

| Question | Comparison | Evidence |
|---|---|---|
| Which streaming implementation finishes first? | Eight frozen designs, each at its own selected clock. Check the finalists on the same board. | `measured_grid.csv`, `measured_pareto.png` |
| Does delivering points explain the fastest designs' timing? | Separate read-only FPGA kernel with the same payload and three access patterns. Compare the batched reader directly with K-means at 200 and 300 MHz. The 100 and 150 MHz builds extend the clock comparison. | `ddr_same_board.csv`, `ddr_freshness.csv`, `ddr_scaling.csv` |
| Does reducing external traffic improve K-means? | Same 1/8/16 hardware settings at 200 MHz. Compare streaming all 8,192 points with keeping the first 2,048 on chip across passes. Also compare smaller identical input prefixes on both images. | `working_sets.csv`, `residency_contrasts.csv`, `residency_working_set.png` |
| Can the timing model predict a new design? | Forecast 1/8/4 at 300 MHz before measuring. Three forecasts predict 847.93, 829.28 and 752.36 ms. | `pre_board_contrasts.md`, `forecasts_vs_board.csv` |
| When do extra point lanes help? | At 300 MHz, hold centroid and dimension lanes at one. Change point lanes from one to two, four and eight. | `fixed_work_all.csv`, `matched_point_scaling.png` |
| Does a larger buffer help independently of a faster compute schedule? | At 2/8/16 and 300 MHz, compare frozen B1024 with frozen B2048, then compare frozen with alternating-state accumulators at B2048. | `controlled_builds.csv`, `pre_board_contrasts.md` |

## Reading the data

In the cached kernel, `preload_prefix` copies the first 2,048 packed points into BRAM once. On each pass, `produce_batches` fills the ordinary stream buffer from that BRAM for the first two blocks and from DDR for the remaining six. `consume_batches` processes all eight blocks in their original order. This saves exactly 65,470,464 bytes of logical DDR reads across 1,000 passes, and the FPGA still calculates the same distances. The full-stream baseline's buffer also holds points on chip, but only until its slot is reused.

- `fixed_work_all.csv` reports physical kernel and transfer-inclusive times in milliseconds. Each row identifies the board session behind the median, fastest and slowest of ten timed invocations. The host checks centers and distortion against the integer CPU reference. The warm-up has its own log.
- `fixed_buffer_projection.csv` covers eligible frozen B1024 designs. Each tuple uses its lowest estimated latency among passing builds. The model uses the larger of its calibrated compute estimate and its same-clock batched-reader time. An empty measured cell means the configuration at that clock has no board measurement. Selected configurations may run at different clocks.
- `hls_lane_doubling.csv` contains pairwise changes when only one lane setting changes, both at each tuple's selected clock and at a common 300 MHz. Board plots report peak routed resource use as the maximum of LUT, FF, BRAM and DSP percentages of the available kernel budget.
- A matching loader time is evidence about the input path. That path includes AXI, local memory, the scheduler and off-chip DDR. The experiment reports logical point bytes and elapsed time. Separating physical stall causes requires counters. Some DDR warm-ups returned the output sentinel. The raw failures and changing-checksum controls are both archived.

## Files and reproduction

The course project lives on ECE010 at `/scratch/643_vitis_krishp2/project`. Each teammate should use their own Andrew ID and authenticated SSH session. A control socket belongs to its creator's login session and is machine-local. For example, after an authorized course login:

```sh
ssh -M -S "${TMPDIR:-/tmp}/ece010-$USER.sock" -o ControlPersist=4h YOUR_ANDREW_ID@ece010.ece.local.cmu.edu
```

In another local terminal, pass the same `-S` value to SSH to reuse that connection. Course network access and Vitis 2023.2 are needed to rebuild. On ECE010 the new DDR clock builds are under `/scratch/643_vitis_krishp2/nov29_ddr_controls` and the cached implementation is under `/scratch/643_vitis_krishp2/residency25_nov29`. The frozen B2048 run was moved to `/scratch/643_vitis_krishp2/frozen2048_nov29` on ECE010. The completed P4/P8 and held-out 1/8/4 packages originated on ECE024 in `point_scaling_nov29` and `dimension_control_nov29` under the same scratch root. Their verified bundles are archived locally.

In the evidence ZIP, open the `project` directory. `all the runs/<configuration>/` contains the matching host, boot image, xclbin, inputs when required, launch script, raw sessions and routed evidence. `frozen_build/` is the source tree used for the original eight images. `experiments/alternating_cluster_state/src` and `experiments/board_validation/residency` contain the two alternative kernel implementations. `experiments/ddr_read_bench` contains the independent loader. The Pendigits metadata and row manifest are in `data/pendigits`.

To repeat a board measurement, stage one bundle on a matching Ultra96-V2 course SD image. Preserve the current boot image, boot using that bundle's `BOOT.BIN`, and run `sh run_board.sh` from its directory. The script verifies the bundle manifest and writes a fresh measurements folder. The kernel clock pin in the hardware handoff and the routed timing report establish the linked clock. The timer measures elapsed time independently.

To regenerate the tables and figures from the raw results, use Python 3 with NumPy, Matplotlib and PyMuPDF. Starting inside `project`, run these commands in order:

```sh
cd experiments/board_validation
python3 ddr_summary.py
python3 figures.py
python3 controls.py
python3 report_data.py
python3 report_charts.py
python3 project_grid.py
python3 offline_report.py
```

The project's original forecasts are in `all the runs/PREDICTIONS_remaining_five.md`. The follow-up predictions are in `pre_board_contrasts.md`. Both can be compared with their raw board logs. The final slide report and marked proposal are in this directory. The team's own Zoom cloud recording is a separate course deliverable.

The prediction coverage map (prediction_coverage.png) marks physical board medians for the frozen 1,024-point-buffer grid. The 64 unmeasured cells among 75 passing designs have projections only. In fixed_buffer_projection.csv, projected_ms is the calibrated HLS/loader estimate. The separate slice_model_ms column applies the 3.5-cycle correction only to single-point-lane designs below 16 dimension lanes at 300 MHz. One prospective measurement tested that correction.
