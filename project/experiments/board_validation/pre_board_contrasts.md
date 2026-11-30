# Board comparisons registered before the new images were available

November 29. The frozen eight designs and the E0 alternate design already have board results. The cached-prefix, matched frozen 2,048-point, and convergence images have no board results at registration.

## Does serving cached points take visible time?

Use the same 1/8/16 design at 200 MHz, 1,024-point stream blocks, and fixed initial centers. The existing control reads each point every pass. The variant serves the first 2,048 points from BRAM after one preload per invocation. Both run 1,000 passes.

- The baseline takes 110.91 ms on this board. A 200 MHz loader replica takes 108.22 ms. Caching a quarter of the points should reduce external point traffic by 24.975%.
- Claude's overlap prediction is 81–84 ms for all 8,192 points. The competing serialized-service prediction is 92–97 ms. The latter includes about 10–11.4 ms for serving the resident prefix. Measure both signs and any result outside the bands.
- Fit time versus the number of full uncached blocks for N = 3,072, 4,096, 5,120, 6,144, and 8,192. Divide the intercept by the independently measured all-resident time at N = 2,048. At most 0.3 supports substantial overlap, at least 0.7 supports serial service, and intermediate values support partial overlap. These are model checks. A regression intercept alone cannot reveal an RTL schedule.
- At N = 3,071, 3,072, 3,073, test whether crossing the extra batch boundary adds at least 1 ms per 1,000 passes and whether one extra point within the previous batch adds at most 0.1 ms. Inspect comparable control runs and their spread. A one-point partial batch does little payload work.
- Four subset trials per size comprise one warm-up and three timed invocations. Require matching centers and distortion at every size. Use ten timed trials at N = 8,192.

## Separate buffer capacity from the accumulator schedule

Use 2/8/16 at 300 MHz throughout. Compare frozen B1024 with frozen B2048 to isolate buffer size, then frozen B2048 with alternating B2048 to isolate the accumulator implementation. E0 already measured 116.32 ms. The matched frozen B2048 value is prospective. Claude forecast 112–113 ms for frozen B2048 and an E0 gap within 1%. Report both tests separately even if the forecasts conflict.

## Withdrawn before FPGA measurement

The team chose fixed work for the hardware study. The reference trace and the isolated C-simulation belong to an exploratory stopping-rule check. The convergence build was stopped before board measurement. All K-means results in the performance comparison use 1,000 passes.

## Four and eight point lanes
Hold centroid lanes and dimension lanes at one, buffer at 1,024 points, and linked clock at 300 MHz. Independent HLS estimates are 1,161.937 ms at P4 and 615.807 ms at P8. Extrapolating the retrospective 3.5-cycle difference per point group predicts 1,138.04 and 603.86 ms, respectively. Both are prospective for these two unmeasured images. Compare absolute prediction errors and report matched latency, routed resources, and correctness even if the raw HLS estimate wins.

At C=D=1 the 0.978 baseline correction and 3.5-cycles-per-group correction nearly coincide. Claude proposed a stronger held-out test, 1/8/4 at 300 MHz and B1024. Before routing, forecasts are 847.934 ms raw HLS, 829.28 ms using the baseline ratio, and 752.36 ms under the 3.5-cycle hypothesis. Define a ±1% band around each corrected forecast. If neither band contains the median, report neither as supported at that precision. More than one synthetic model can still match a measurement.
