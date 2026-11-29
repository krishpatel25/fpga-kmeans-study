# Pendigits point throughput study

The active study uses 1, 2, 4 or 8 point lanes. Centroid and dimension choices are unchanged. This gives 80 lane combinations, including 75 passing at the fixed 1,024-point buffer. [Reduced results](latest/point_lanes_1_to_8/results.csv) retain the original trials for these lane counts. Full-sweep totals below describe the archived experiment.


## Final sweep and routed finalist

All 2,100 grid combinations were attempted. The retry-aware CSV retains 83 synthesis timeouts with feasibility unknown. Five additional accumulator experiments are included separately. The combined frontier contains 39 designs. The fastest HLS estimate was 29.514 ms for 2/8/16, a 2,048-point buffer, alternating cluster state and 300 MHz. The finalist passed C simulation and routed timing with +0.002 ns setup slack and +0.010 ns hold slack. Its kernel uses 256 of 360 DSPs. The DDR traffic estimate below explains why board execution can take substantially longer. Board latency and sustained bandwidth remain unmeasured for this image.

[Results with retry](latest/results_with_retry.csv) · [Pareto plot](latest/frontier.png) · [Implementation evidence](latest/implementation/)

Use fixed inputs, initial centers, integer arithmetic, 1,000 iterations and the shared divider. Compare HLS schedules separately from routed timing and board measurements.

## Baseline at 150 MHz, 1,024 points per buffer

Source: current grid reports in runs/p1_k8_d16_b1024_f150 and runs/p2_k8_d16_b1024_f150 on ECE010. Times are HLS estimates. Loader and consumer cycles are per whole iteration; kernel cycles include all iterations.

|Point/centroid/dimension|Loader|Consumer|Point group II|Kernel cycles|DSP %|BRAM %|LUT %|FF %|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|1/8/16|8833|8281|1|9135171|35.56|15.51|35.83|18.82|
|2/8/16|8833|8273|2|9135171|71.11|15.74|53.18|30.25|

## Experiment order

1. Inspect the two-lane scheduling diagnostics for batch reads and cluster updates. Test bank changes only for an identified port conflict. Independently test alternating partial sums when the same cluster is updated in consecutive groups. Check all final centers and distortion against the integer reference including same-cluster and tail cases. Record achieved II, consumer cycles and resource changes.
2. With compute fixed, compare 256, 1024 and 2048 points per buffer. Compare loader cycles for the entire pass, burst lengths and batch-boundary gaps. Use RTL or hardware traces for gaps that static reports do not resolve.
3. Preserve the running frozen-source grid. Test all 100 lane triples at all three buffers and seven clock targets. Use a maximum of eight concurrent syntheses. Retain failures. Evaluate candidate changes separately before considering another grid.
4. Rank timing-screened resource-fitting designs by kernel cycles divided by target frequency. Plot latency against the maximum percentage of the four resources. Verify finalist bottlenecks from the producer, consumer and centroid update schedules.
5. For the chosen implementation, check routed timing and resource use. When hardware is available, measure sequential AXI read bandwidth through the same path and compare kernel event time and output against the reference.

The documented 32-bit, 1066 MT/s LPDDR4 has a theoretical peak of 4.264 GB/s. Two fresh 32-byte points per 150 MHz cycle require 9.6 GB/s. Local batch throughput and sustained external throughput are distinct measurements.

## Matched loader result, 1/8/16 at 150 MHz

|Buffer points|Batches per iteration|Scheduled loader cycles per iteration|Kernel estimate (ms)|BRAM %|
|---:|---:|---:|---:|---:|
|256|32|10753|73.70114|10.65|
|1024|8|8833|60.90114|15.51|
|2048|4|8513|58.76781|22.22|

Across these three reports the producer cycles equal 8192 + 80 × batches + 1. This identifies an 80-cycle modeled cost per batch. Physical burst gaps and bandwidth still require traces or measurements. The total gain from doubling 1024 to 2048 is 3.50% in the kernel estimate.

The baseline interface report lists 256-bit variable-length reads, maximum 16 beats per burst (512 bytes), 16 outstanding reads and a configured interface latency of 64 cycles. The two-slot channel is reported as RAM_AUTO_1R1W with 1024 words × 256 bits per bank and two banks. The two banks serve ping-pong slots. The report does not establish two independent point reads per cycle within a slot. Inspect that constraint alongside the explicit partial-sum recurrence when the candidate is synthesized.

## Point lanes depend on the rest of the schedule

Matched 150 MHz results: at 8 centroid and 16 dimension lanes, 1 and 2 point lanes tie at all three buffer sizes (73.701, 60.901 and 58.768 ms for 256, 1024 and 2048 points). At a 1024-point buffer, going from 1/1/1 to 2/1/1 reduces the kernel estimate from 8467.855 to 4262.628 ms (1.99×). Going from 1/4/16 to 2/4/16 increases it from 221.561 to 467.001 ms. All of these matched designs pass the resource and clock screens.

In the 4-centroid case, csynth.rpt shows one lane flattened point and centroid groups into a pipelined 4101-cycle batch loop. With two lanes, the outer point_groups loop is unpipelined, with 512 groups × 17 cycles = 8704 cycles per batch; the inner centroid grouping remains pipelined. This is a different schedule from the 8-centroid case.

## Two-point intervention at 2/8/16, buffer 1024, 150 MHz

|Variant|Point-group II|Consumer cycles per iteration|Full kernel ms|LUT %|
|---|---:|---:|---:|---:|
|Baseline|2|8273|60.90114|53.18|
|Alternate coordinate sums|2|8273|60.90781|56.15|
|Alternate sums, counts, distortion; fully partition count and distortion arrays|1|4185|61.15447|60.03|

Both variants passed all ten C reference cases including full Pendigits, consecutive same-cluster updates and partial batches. The last variant meets the local two-points-per-cycle target in the HLS schedule using the existing point buffer. Its producer still takes 8833 cycles per pass. The full kernel adds 38000 cycles across 1000 iterations. Preserve the baseline for the sweep; the isolated candidate demonstrates local throughput at a higher end-to-end cost.

## Matched clocks for 1/8/16 and a 2048-point buffer

|MHz|Point II|Loader cycles/pass|Consumer cycles/pass|Eligible kernel estimate (ms)|
|---:|---:|---:|---:|---:|
|75|1|8513|8229|117.52|
|100|1|8513|8229|88.14|
|150|1|8513|8237|58.77|
|200|1|8513|8249|44.08|
|300|2|8513|16461|56.16|
|400|2|8517|16489|Timing miss|
|600|2|8525|16525|Timing miss|

200 MHz is the best passing clock for this lane/buffer combination. At 300 MHz the scheduled bottleneck shifts from load to compute; this justifies paired baseline/alternating-state tests at 200 and 300 MHz with the same two lanes and larger buffer.

The 1/1/1 baseline with buffer 1024 passed 75, 100, 150, 200 and 300 MHz in HLS. Its corresponding kernel estimates were 16935.70, 12701.77, 8467.85, 6473.77 and 4425.08 ms. The 400 and 600 MHz trials missed timing. Thus 300 MHz minimized eligible estimated latency for this small baseline, versus 200 MHz for 1/8/16 with buffer 2048. These are within-design comparisons; the two designs also differ in buffer size.

## End-to-end HLS comparison for alternating cluster state, 2/8/16, buffer 2048

All four trials pass HLS fit and target-period screens. At 200 MHz the baseline is 44.08086 ms and alternating state 44.26586 ms. At 300 MHz the baseline is 42.52057 ms and alternating state 29.51391 ms, a 30.6% reduction at the same clock. At 300 MHz LUT rises from 53.30% to 60.28%, FF from 40.67% to 43.18%, while DSP stays 71.11% and BRAM stays 22.22%.

Bandwidth sanity check: 8192 × 32 bytes × 1000 passes is 262144000 bytes. At the documented raw 4.264 GB/s DDR peak, rereading all points places an optimistic physical floor of about 61.48 ms on that traffic alone. A 29.51 ms HLS kernel estimate would require 8.88 GB/s of point reads. This exposes an idealized HLS memory model. Rank HLS designs under that model separately from any board-latency claim. Include this candidate in finalist comparison once its 2048-buffer reference check is complete.

The two-point compute_batch RTL interface exposes both batch_address0/batch_q0 and batch_address1/batch_q1, each data input 256 bits. These two read interfaces exist in the original and optimized two-lane reports. Combined with the optimized point loop achieving II=1, this establishes that the existing local buffer interface supports the scheduled pair of reads. A separate even/odd banking change is unnecessary for this configuration.

For the three matched 150 MHz buffers, load_point_batch takes 332, 1100 and 2124 cycles respectively: batch capacity + 76 in every case. The producer total equals 1 + number_of_batches × (load_point_batch_cycles + 4). All three interface reports retain a 256-bit bus, 16-beat maximum read burst and 16 outstanding reads. This localizes the observed larger-buffer benefit to fewer scheduled loader invocations; actual AXI burst lengths and idle gaps require a transaction trace.

## Checkpoint while the grid runs

The 2/8/16 alternating-state design passed all 10 reference cases with the 2048-point buffer, including 2047, 2048, 2049 and 4097 points and the 8192-point Pendigits case. See ../alternating_cluster_state/check_b2048.log.

For 1, 2, 4 and 8 point lanes the complete 150 MHz slices contained 60 trials each. Respectively 48, 48, 45 and 36 passed both screens. At fixed centroid=dimension=1 and buffer 256, all five point counts passed both screens, and increasing point lanes from 1 to 16 reduced the HLS estimate from 8468.49 to 607.59 ms.

Remote study root: /scratch/643_vitis_krishp2/project/experiments/clock_buffer_grid on ECE010. run.py records the full grid and extra_workers.py publishes additional completed trials. The finalist build waits for the grid, checks coverage and compares the baseline with eligible alternating-state reports. It repeats correctness on the selected source, exports its XO and links the matching platform clock ID. Routed timing, sustained point-read bandwidth and physical board timing remain unverified.

## Four-centroid timing failures at 150 MHz

In the 272-result baseline snapshot, 54 configurations fit the resource limits and missed the 150 MHz timing screen. All 54 used four centroid lanes. Each synthesis log identified the nearest-centroid comparison at frozen kernel line 251 in a critical-path warning. For 1/4/4 with a 1,024-point buffer, the log lists successive compare, AND and select operations and estimates an 8.761 ns period against a 6.667 ns target. This is HLS timing evidence. A balanced comparison tree preserving the lowest-index tie rule is an untested follow-up.

### Why the baseline slows down at 300 MHz

For 1/8/16 with a 2,048-point buffer, the 200 and 300 MHz synthesis logs report point_groups II of 1 and 2 respectively. At 300 MHz, HLS 200-880 identifies the carried store/load dependence on partial_sums at frozen source line 265. The scheduled assignment throughput falls from 200 to 150 million points per second. The loader remains at 8,513 cycles per iteration, while compute rises from 8,249 to 16,461 cycles. Total estimated kernel latency increases from 44.08 to 56.16 ms. Evidence on ECE010 is in runs/p1_k8_d16_b2048_f{200,300}/synthesis.log and their consume_batches and produce_batches synthesis reports.

### Remote access checkpoint

The matched 1/8/16 alternating-state run at 300 MHz and buffer 2048 completed with 16,885,172 cycles and a 3.213 ns estimated period. Its point_groups II remained 2. The verified trial is included in the 351-row local snapshot. The last independently observed count in the remote baseline runs directory was 353; the local snapshot also includes separate experimental variants and predates a full remote sync. SSH subsequently timed out on port 22. On reconnection, check the existing sweep workers (last observed PIDs 722909 and 761978) and extended retry (808190), recollect completed reports, and compare canonical configuration keys before resuming missing work.

### Sweep resumed on November 23

ECE010 access recovered. Both original sweep workers were live at 444 of 2,100 baseline outcomes (427 synthesized, 17 errors), including 291 of the 300 trials at 150 MHz. The extended 16/8/16 retry at 300 MHz was still running. The local 445-row snapshot contains 440 baseline outcomes and five separate accumulator trials. Its 23 Pareto designs have matching stage reports: compute took more cycles for 20 designs and loading took more cycles for three. The fastest HLS estimate remains 29.51 ms for 2/8/16 with alternating state, 2,048 buffered points and a 300 MHz clock. Routed timing and board latency remain pending.

The runner now creates a process group for each synthesis invocation and terminates that group on timeout. Existing workers retain the previously loaded runner. Preserve timeout records and check for leftover engines under deleted trial directories before reusing capacity.
