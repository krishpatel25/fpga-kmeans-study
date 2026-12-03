# FPGA K-means on the Ultra96-V2

We studied how point, centroid and dimension parallelism change Lloyd K-means latency when the accelerator must also read its input from DDR. The fastest design we measured took **94.70 ms** for 1,000 complete passes over 8,192 Pendigits samples. It kept 2,048 points on chip between passes. The matching streaming design took **110.91 ms**.

**Start with the [final report](project/experiments/board_validation/FPGA_Kmeans_board_report.pdf), [six-slide class presentation](project/experiments/board_validation/FPGA_Kmeans_class_presentation.pdf), or [14 measured designs in one CSV](project/experiments/board_validation/fixed_work_all.csv).** The final evidence is under `project/`. Older top-level folders preserve the November 28 handoff and its original predictions.

## Larger-device synthesis follow-up

We retargeted the frozen streaming kernel to an Alveo U280 to see where additional parallelism stops helping. At 300 MHz with eight centroid lanes and 16 dimension lanes, going from one to 16 point lanes cut the compute stage from **8,313 to 1,145 cycles per pass**, while loading stayed at **8,833 cycles**. Estimated latency stayed near **30.45 ms** as DSP use rose from **128 to 2,048**. Sustaining that latency requires at least **8.61 GB/s** of point-read payload. These are HLS estimates. The U280 study does not include routed timing, board measurements or a measured external bandwidth.

See the [follow-up findings and reproduction steps](project/experiments/high_resource_20261202/README.md), [all synthesis attempts](project/experiments/high_resource_20261202/results.csv), [resource and bandwidth contour inputs](project/experiments/high_resource_20261202/contour_points.csv), and [hardware by latency target](project/experiments/high_resource_20261202/latency_targets.csv).

## Questions the experiments answer

| Question | Board result | Evidence |
|---|---|---|
| When do point lanes help? | With centroid and dimension lanes fixed at one and the clock at 300 MHz, going from one to eight point lanes reduced time from 4,330 to 616 ms. | [Matched comparison](project/experiments/board_validation/matched_point_scaling.png) |
| Did HLS rank the streaming finalists correctly? | HLS favored 2/8/16 at 300 MHz. On the board, 1/8/16 at 200 MHz finished in 110.91 ms versus 115.68 ms. The corresponding batched readers took 108.22 and 112.53 ms. | [Board timings](project/experiments/board_validation/fixed_work_all.csv) · [DDR clocks and access patterns](project/experiments/board_validation/ddr_same_board.csv) |
| Does a larger batch help? | At 2/8/16 and 300 MHz, changing the buffer from 1,024 to 2,048 points increased time by 3.29%. Changing only the accumulator schedule at the larger size recovered 2.65%. | [Matched controls](project/experiments/board_validation/controlled_builds.csv) |
| Does reducing DDR traffic help? | Caching the first quarter of the dataset across passes reduced full-workload latency by 14.6% at a cost of 15 additional BRAM blocks. | [Working-set measurements](project/experiments/board_validation/working_sets.csv) · [Working-set plot](project/experiments/board_validation/residency_working_set.png) |
| Can the model predict a new configuration? | For 1/8/4 at 300 MHz, a forecast recorded before the run was 752.36 ms. The board measured 752.27 ms. The report also lists the predictions that missed. | [Registered comparisons](project/experiments/board_validation/pre_board_contrasts.md) · [Forecast errors](project/experiments/board_validation/forecasts_vs_board.csv) |
| Which designs trade latency for FPGA area? | The measured frontier compares kernel latency with the highest routed resource percentage. The separate design-grid projection covers 75 eligible frozen configurations, including 11 with direct measurements at the selected clock. | [Measured Pareto plot](project/experiments/board_validation/all_measured_pareto.png) · [Projection and coverage](project/experiments/board_validation/fixed_buffer_projection.csv) |

## How we ran it

1. **Fix the workload.** Each point has 16 signed 16-bit coordinates (32 bytes). Every full run uses the same 8,192 points, eight initial centroids and 1,000 Lloyd passes. See the [input data and selection manifest](project/data/pendigits).
2. **Sweep in Vitis HLS 2023.2.** The original grid contains 100 lane tuples, three buffer sizes and seven clock targets. The CSV retains failures/timeouts and five supplemental variant rows. For each tuple in the focused grid, choose the lowest *estimated latency* among passing builds. [Sweep data](project/experiments/clock_buffer_grid/latest/results.csv) · [Sweep scripts](project/grid_scripts)
3. **Build and time selected images.** Verify routed timing and the linked clock in the hardware handoff. Use the host, boot image, xclbin and input files from the same bundle. Run one warm-up followed by ten timed launches. Each full K-means launch checks final centers and distortion against the integer CPU reference. The study holds iteration count fixed. [Frozen build source, host and testbench](project/frozen_build) · [Board bundles and raw sessions](project/all%20the%20runs)
4. **Trace a reported number.** Take the configuration and session from a row of the board CSV. Open `project/all the runs/<configuration>/<session>/timing.csv`. The raw host times are microseconds; dividing by 1,000 gives milliseconds. The summary uses the median of runs 1 through 10. Run 0 is the warm-up. For example, [these ten timings](project/all%20the%20runs/x1_resident25_p1_c8_d16_b1024_f200/measurements_GGFr7A/timing.csv) give the 94.70 ms cache result.
5. **Reproduce the tables and plots.** Start at the [experiment guide](project/experiments/board_validation/README.md) for the ordered Python commands and course-machine location. The [frozen kernel](project/frozen_build/experiments/clock_buffer_grid/src), [cached kernel](project/experiments/board_validation/residency), [alternating accumulator](project/experiments/alternating_cluster_state/src), and [DDR benchmark](project/experiments/ddr_read_bench) are separate implementations.

## Reading the results correctly

- A name such as `p2_c8_d16_b1024_f300` means 2 point lanes, 8 centroid lanes, 16 dimension lanes, a 1,024-point buffer and a linked clock of 300 MHz. Prefixes `x1_resident25` and `e0` identify the cached-prefix and alternating-accumulator variants.
- Use `median_ms` for board kernel time, `total_median_ms` for transfers plus kernel plus readback, and `hls_ms` for the synthesis estimate. The linked clock comes from the build handoff. Routed peak utilization is the maximum of the LUT, FF, BRAM and DSP percentages of the available kernel budget.
- The study has **14 physical K-means designs and 140 correct timed full-workload launches**. Smaller working-set trials have their own repeat counts. DDR microbenchmarks have separate sessions. All 120 primary timed DDR checks passed; three first warm-ups returned the sentinel. [Checksum controls](project/experiments/board_validation/ddr_freshness.csv)
- One primary session per K-means image establishes within-session variability. Similar reader and kernel timings support an input-path limitation. Hardware stall counters, convergence time and a global optimum across unmeasured designs remain open.
