# K-means sweep on a larger FPGA

Question: for the same workload, what absolute resources and external memory bandwidth are needed to reach each latency, and where does adding lanes stop helping?

## Frozen experiment

- Workload: Pendigits, 8,192 points, eight centroids, 16 coordinates, 1,000 fixed passes, 1,024-point streaming buffer. P/C/D are parallel lanes, not changed problem dimensions. The exact six source files are checked by `source.sha256`.
- Target: AMD Alveo U280, `xcu280-fsvh2892-2L-e`. Its device has 9,024 DSPs. A matched Ultra96 part control is also in the manifest. See [device part](https://docs.amd.com/r/en-US/ug1314-alveo-u280-reconfig-accel/UltraScale-Device) and [board resources](https://docs.amd.com/r/en-US/ds963-u280/Alveo-Product-Details).
- The first slice fixes 150 MHz, sweeps up to 16 point lanes, and tests several centroid/dimension splits at eight and 16 point lanes. A few 200/300 MHz trials test the effect of changing the schedule with the clock. Sixteen is the frozen source's point-lane limit. Going beyond it needs a separately labeled change and correctness checks.
- The published dataset contains 12 attempts: 10 completed syntheses and two original timeouts, both followed by successful retries. Result JSON, Tcl, available synthesis logs and the main kernel and stage reports are under `runs/<case>/attempt_*/`. The manifest also lists unexecuted candidates. The runner checks source identity, runs one synthesis at a time, retains failed attempts, and collects counts, estimated clock period and cycles in `results.csv`. A timeout is unknown feasibility. No HLS result supplies routed timing, shell fit, sustained memory throughput, or physical board latency.

## ECE010

`ssh krishp2@ece010.ece.local.cmu.edu` from the normal CMU network/VPN. This study has its own scratch directory. Use the course Vitis 2023.2 setup.

```bash
cd /scratch/643_vitis_krishp2/high_resource_20261202
base=/afs/ece.cmu.edu/class/ece643/software/xilinxVitis
source "$base/Vitis/2023.2/settings64.sh"
export LM_LICENSE_FILE="${LM_LICENSE_FILE:+$LM_LICENSE_FILE:}2101@xilinx-lic.ece.cmu.edu"
python3 sweep.py --list
nice -n 10 python3 sweep.py --run u280_p1_c8_d16_f150
```

Wait for the active runner before starting another. To add serial cases, pass more case names as arguments to `--run`. Use `python3 sweep.py --collect` to rebuild the CSV after synthesis stops. Compare achieved schedule and reports on matched trips before expanding the grid.

## Data and contour definitions

- `existing_ultra96_hls_b1024.csv` contains all 700 frozen B1024 attempts from the retry-aware grid, including 16 point lanes, oversize designs and timeouts. It is an archival Ultra96 export. Use the board study's `fixed_work_all.csv` for separately labeled physical results.
- Run `python3 summarize.py` locally after collecting results to regenerate `contour_points.csv` and `budget_summary.csv`. The original Ultra96 `DSP` and `LUT` columns are percentages, converted to counts against 360 DSPs and 70,560 LUTs. U280 percentages use full-part HLS capacity. Shell and cross-region routing may reduce the usable budget.
- Resource contours use 25/50/75/100% of a named device budget. A joint DSP/LUT contour should use the maximum of those two percentages and report FF/BRAM/URAM and timing as separate feasibility checks. Compare the devices in absolute counts when describing the hardware needed for a target latency. Do not compare chip percentages directly.
- Streaming point reads total 262,144,000 bytes, or 262.144 MB, across 1,000 passes. For a proposed latency of L milliseconds, the point-read requirement with ideal overlap is at least `262.144 / L GB/s`. At a bandwidth budget B GB/s, the point-traffic floor is `262.144 / B ms`. This is a lower bound, excluding protocol overhead, initial centers, writes, host transfer and imperfect overlap. If the second map is labeled arithmetic intensity, specify the operations counted and derive the bandwidth line as target operations/s divided by operations/byte.
- For the original streaming Ultra96 at 4.264 GB/s raw LPDDR4 peak, point reads alone take at least 61.48 ms. At 300 MHz the archived four-lane 4/8/16 design estimates 30.46 ms at 512 DSPs and needs at least 8.61 GB/s in point-read payload. The 8/8/16 and 16/8/16 trials use 1,024 and 2,048 DSPs for nearly the same latency. All three exceed the Ultra96 budget. These data place the observed compute scaling knee around four lanes at 300 MHz for this kernel shape. The U280's larger chip does not automatically give the existing single AXI port aggregate HBM bandwidth.
- For an ideal lane-scaling limit, use measured or estimated stage cycles to check where the producer, per-pass center update, and data dependencies become the floor. Compare `max(producer, consumer)` during streaming and include per-pass work outside that overlap. Additional compute lanes cannot remove those stages.

Keep holes in both maps for unknown or excluded cases. Label routed and physical data separately from estimated schedules and bandwidth bounds.

To collect completed remote reports and refresh both CSVs while a sweep runs, use `bash collect_ece010.sh` from a terminal that can access the signed-in control socket. The optional argument overrides its path.

## First U280 checkpoint

The 1/8/16 trial at 150 MHz synthesized at 128 DSPs, 26,235 LUTs, 9,134,171 cycles, and 4.867 ns estimated period. That is 60.89 ms at the target period, with 8,833 producer versus 8,265 consumer cycles per pass. Its synthesis log explicitly reports a variable-length 256-bit read burst in `load_batch`. That is evidence of burst inference, separate from realized throughput. A follow-on 300 MHz P1/P2/P4 slice tests the archived knee on the U280, whose critical path still needs screening.

The 8/4/16 trial at 150 MHz synthesized at 512 DSPs, 115,859 LUTs, and 214.41 ms HLS latency. The producer is unchanged at 8,833 cycles per pass, while the consumer is 31,777 cycles and `compute_batch_csynth.rpt` shows an unpipelined point-group loop. Lane product alone therefore cannot predict this result.

Both unrestricted 16/8/16 retries completed. The original 20-minute timeouts are preserved as attempt 001. At 150 MHz the successful retry took 4,974 seconds and returned 9,135,171 cycles, 60.90114 ms, 2,048 DSPs and 222,469 LUTs. At 300 MHz it took 4,818 seconds and returned 9,137,172 cycles, 30.45724 ms, 2,048 DSPs and 223,577 LUTs. Both pass the HLS fit and target-period screens. The 300 MHz synthesis log still reports unsatisfied loop constraints. The raw reports and refreshed CSVs are local and were shared with Claude.

At 300 MHz, increasing point lanes from 1 to 16 cuts the reported consumer schedule from 8,313 to 1,145 cycles per pass while the producer stays at 8,833 cycles. Total HLS time therefore remains about 30.45 ms, with DSP count rising from 128 to 2,048. At 150 MHz the same comparison stays near 60.90 ms. These comparisons use fixed C8/D16, the same workload and one streaming source per trial.

P16/C8/D16 at 300 MHz missed two loop initiation interval goals. The `point_groups` loop achieved II=2 versus 1 due to a carried partial-sum dependency. Fixing it would reduce compute time further, but the current producer already takes longer than the consumer. The final writeback loop `VITIS_LOOP_439_5` also achieved II=2 versus 1 due to writes sharing `gmem0`. The reported cycle count already reflects the achieved schedule.
