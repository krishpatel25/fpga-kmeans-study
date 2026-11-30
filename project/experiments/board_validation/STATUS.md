## Final board checkpoint

All 14 K-means images passed one warm-up and ten timed comparisons with the CPU reference at 1,000 fixed passes. The fastest measured design, x1_resident25_p1_c8_d16_b1024_f200, took 94.701 ms in the kernel and 97.144 ms with transfers and readback. Physical timings cover 11 of the 75 passing frozen B1024 grid points. The cached-prefix, alternating-state and frozen B2048 experiments are separate controls.

At 2/8/16 and 300 MHz the frozen B1024 median was 115.683 ms; B2048 was 119.489 ms (+3.29%). The alternating-state B2048 median was 116.322 ms (-2.65% versus the matched frozen design). Frozen B2048 missed its 112–113 ms forecast. The schedule difference missed the within-1% forecast.

Across the four primary DDR clock sessions, all 120 timed checks passed. Three first warm-ups failed. The separate output-freshness probes and raw logs are included. The 1/8/4 prospective test measured 752.269 ms against a 752.361 ms forecast. This is one held-out measurement. The fixed-work results establish no claims about time to convergence.

original and restored BOOT.BIN SHA256 60d4d11cbc0cb7eef380caf8643f44a0d37d354a2768ca100e2a7a3d4f8cf13f
boot ID 527e9ea8-0099-4e35-807f-8582ef8b7b55

## Earlier checkpoints
# Ultra96 board validation on November 29
The board is reachable at mpv.wifi.local.cmu.edu using the lab SSH key. Wi-Fi settings remain as supplied. Board bundles are staged separately under validation_nov29 on the SD boot partition and hashes are checked before boot. The session records the changed Linux boot ID, clock tree and all unfiltered run logs. The original boot file is preserved in validation_nov29/original-boot.bin.

Claude reviewed the plan and advised running the DDR host with multiple iteration counts. Four previously completed fixed-buffer sessions were found locally, then 1/1/16 at 300 MHz passed at 233.344 ms. Remaining frozen runs are being collected. Independent controls include the routed alternating-state 2/8/16 at buffer 2048, DDR clocks, per-launch checksum freshness and the separately registered residency test. The original prediction file is in all the runs/PREDICTIONS_remaining_five.md.

New builds on ECE010 are under /scratch/643_vitis_krishp2/residency25_nov29 and /scratch/643_vitis_krishp2/nov29_ddr_controls. CPU reference tests precede linking. Derived results and model validation will use saved sessions and routed reports.

1/1/16@300 passed (233.344 ms), 2/1/1@300 passed (2,211.170 ms), 1/2/16@150 passed (235.360 ms). Fresh ECE010 access restored. E0 and both DDR v2 controls are local. The X1 cached-prefix variant passed C checks; its HLS cycle estimate is 9,137,296 cycles versus 9,135,172 for the frozen baseline. Route and physical comparisons are pending. The 100/150 MHz DDR controls are in build. The baseline/variant working-set test holds 1,000 iterations and uses runtime point counts 1,024, 2,048, 2,049 and 4,096.

All eight frozen images have passed the physical-board reference checks. Both finalists were repeated on the same MPV board, at 110.907 and 115.683 ms. E0 (2/8/16, B2048 alternating, 300 MHz) passed at 116.322 ms. Experiments remain active. Every frozen finalist comparison includes a separate start-up/DDR control. The first-launch DDR checksum anomaly persisted on some processes under the v2 host; timed fresh-checksum trials have matched the current launch. The original boot image remains available for restoration at campaign end.
 
The strongest missing metric from the original proposal was time to unchanged assignments. The numpy trace converged at pass 54. A selectable fixed/early-stop RTL build on ECE024 passed the ten C tests, independently reporting exactly 54 on the full dataset. Matched frozen B2048, P4/P8 at C=D=1, and a discriminating 1/8/4 held-out test are also being built on ECE024. Their forecasts are in pre_board_contrasts.md. Claude reviewed the alternatives and the stopping-rule design.

Final scope from Krish: use 1,000 fixed passes. Convergence was withdrawn before a board run and its isolated ECE024 process tree was stopped. The main report comparisons agreed with Claude are the eight frozen designs, 200/300 MHz loader replicas, matched B1024 residency intervention, and the prospective 1/8/4 @300 prediction. Buffer versus scheduling, P=1,2,4,8, and the two additional DDR clocks are supporting experiments. Skip the shuffled/identical data proposal. Similar loader and kernel timings do not identify a physical DDR component or measure the fraction of time stalled.

The resident-prefix image met routed timing at 200 MHz. Its kernel uses 15,277 LUTs, 16,404 FFs, 37 BRAM blocks and 128 DSPs. The same-clock streaming control uses 14,948 LUTs, 15,926 FFs, 22 BRAM blocks and 128 DSPs. The two extra DDR clock images also packaged successfully. The first new upload was interrupted while staging the 100 MHz control, before installing its boot image. The serial recovery worker waits for SSH and verifies the bundle anew before reboot. A routing result or a package alone supplies no board latency.

ECE024 was released for Krish after the P4, P8 and held-out 1/8/4 bundles finished. The frozen B2048 control restarted on ECE010 under the same scratch path. Its earlier ECE024 route was interrupted. The two 300 MHz point-scaling packages hold C=D=1. Four lanes use 8,538 LUTs, 12,186 FFs, 23 BRAMs and four DSPs; eight use 11,302 LUTs, 16,371 FFs, 23 BRAMs and eight DSPs. Both meet routed timing; their physical latency remains pending. The held-out 1/8/4 design meets 300 MHz and has peak BRAM use of 17.92% of the kernel budget.

For the two existing streaming finalists, the independent batched-reader model predicts within 2.4% (one point lane) and 2.7% (two point lanes) of board time, with observed time as the denominator. This comparison is retrospective. At 1/8/8 the same model overpredicts by 13.1%, so fitting the finalist gap does not establish accuracy across the full space.

The board reconnected and booted the verified cached image. Physical session measurements_GGFr7A passed the warm-up and ten timed invocations. Median FPGA time was 94.701014 ms (range 94.663759–94.759150), with transfers and readback 97.143756 ms. The matched same-board streaming control was 110.906870 ms. Keeping 2,048 points resident cut latency 14.61% at +15 BRAM blocks. Claude reviewed the result against both registered forecast bands. The median falls inside 92–97 ms and above 81–84 ms. Producer ordering and stream back-pressure can both contribute; the full-dataset measurement does not apportion their costs. The cached producer handles blocks in input order, fills each block from one source using a write lock and shares a two-slot channel with the consumer. Subset timings are being collected.
