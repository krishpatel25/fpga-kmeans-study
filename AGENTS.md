# Working with the K-means evidence

Start at the root README. Use the files under `project/` for final results. The original proposal and top-level handoff capture earlier expectations. Keep old predictions available when comparing them with measurements.

- For a board claim, read `project/experiments/board_validation/fixed_work_all.csv`, then follow the row's configuration and session to the raw log. Match variant, workload, buffer and clock before comparing two runs.
- For design-space coverage, join by point, centroid, dimension, buffer, clock and variant. Use the status, fit and clock-pass fields from the HLS sweep. An empty board measurement means unmeasured. Keep HLS, routed resources, projections and physical timings labeled separately.
- For reproduction, follow `project/experiments/board_validation/README.md`. Generate derived outputs in a working copy. Preserve the original measurements, manifests, preregistered predictions and board bundle contents. The course build scripts assume Vitis and the course platform on ECE010. Offline analysis requires no FPGA.
