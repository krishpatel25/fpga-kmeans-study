# Stage-B predictions for the remaining five K-means designs

Written 2026-11-28 ~20:25 EST, BEFORE any of these five were run on the board and before E1 results exist.

Model (FINAL PLAN): board kernel time ≈ max(compute, traffic ÷ bandwidth). Compute = HLS estimate.
Traffic term: 262.144 MB ÷ 2.27 GB/s (lowest rate the finalists imply) = 115.5 ms; at the 4.264 GB/s peak = 61.5 ms.
Every design below has HLS compute above the larger traffic term, so the prediction does not depend on E1: all five should be compute-bound and track HLS.
Secondary (calibrated) prediction: the measured 1/1/1 baseline ran at 0.978 × HLS (4,329.53 / 4,425.08 ms).

| Design | HLS ms | Predicted board ms (= HLS) | Calibrated (×0.978) | Bound |
|---|---:|---:|---:|---|
| p2_c1_d1_b1024_f300 | 2254.20 | 2254.20 | 2205.54 | compute (HLS ≥ 115 ms traffic) |
| p1_c1_d16_b1024_f300 | 220.15 | 220.15 | 215.39 | compute (HLS ≥ 115 ms traffic) |
| p1_c2_d16_b1024_f150 | 221.51 | 221.51 | 216.73 | compute (HLS ≥ 115 ms traffic) |
| p1_c4_d16_b1024_f100 | 168.41 | 168.41 | 164.78 | compute (HLS ≥ 115 ms traffic) |
| p1_c8_d8_b1024_f300 | 711.40 | 711.40 | 696.04 | compute (HLS ≥ 115 ms traffic) |

Pass criterion stated in advance: within ±10% of HLS. A design more than 10% above HLS falsifies the compute-bound claim for it.
Closest to the traffic term: 1/4/16 @100 (168.41 ms vs 115.5 ms), so it is the most likely to show memory effects if the rate is lower than 2.27 GB/s at 100 MHz.
