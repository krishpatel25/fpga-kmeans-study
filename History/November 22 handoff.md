# FPGA K-means project handoff · November 22, 2026

**Start with [study.csv](experiments/lane_blocks/study.csv).** It is the final 65-design sweep with the corrected lane constraints, shared integer divider and double buffering. Earlier sweeps answer specific before/after questions. Their latency numbers describe different kernels.

## Where everything lives

| Item | Location |
|---|---|
| Local project | `/Users/apple/Documents/ChatGPT/18643/project` |
| ECE010 login | `krishp2@ece010.ece.local.cmu.edu` |
| **ECE010 project** | **`/scratch/643_vitis_krishp2/project`** |
| **Active ECE010 kernel file** | **`/scratch/643_vitis_krishp2/project/src/lloyds_algorithm_top.cpp`** |
| ECE010 parameter header | `/scratch/643_vitis_krishp2/project/src/kmeans_config.h` |
| ECE010 final experiment, frozen source, runner and individual reports | `/scratch/643_vitis_krishp2/project/experiments/lane_blocks/` |
| ECE010 Pendigits points and initial centers | `/scratch/643_vitis_krishp2/project/data/pendigits/` |
| Local derived CSVs, plots and downloaded evidence | [experiments/lane_blocks/](experiments/lane_blocks/) |

From a Mac terminal, connect with `ssh krishp2@ece010.ece.local.cmu.edu`, then run `cd /scratch/643_vitis_krishp2/project`. The SSH control socket used during the study was `/tmp/ece010-codex-peak.sock`; it is session-specific.

## Question, workload and evidence

How much do point, centroid and dimension parallelism reduce complete kernel latency, and how much Ultra96-V2 hardware do they cost? A configuration such as **1/8/16** means one point lane, eight centroid lanes and sixteen coordinate lanes. These knobs control simultaneous work. The workload itself stays fixed at 8,192 points, eight centroids and sixteen coordinates.

- Pendigits uses eight pairs of pen coordinates flattened into 16 features, a fixed-seed sample, scaled 16-bit fixed-point inputs and deterministic initial centers. See the [dataset README](data/pendigits/README.md) for provenance, sampling, rounding and initialization. K-means uses no digit labels.
- Final study: 1,000 fixed Lloyd iterations, 1,024 points per buffer slot, two slots. Vitis HLS 2023.2 targets the Ultra96-V2 ZU3EG. Synthesis uses a 6.6 ns constraint; reported milliseconds use the system target of 150 MHz.
- The 65 designs are the previously selected resource-fitting subset of a 100-point grid. Eight synthesis **jobs** could run concurrently; that is independent of the lane count synthesized inside each job.
- **Functional evidence:** all 65 C implementations matched the independent integer reference on every final centroid coordinate and cluster distortion, including the full Pendigits run and edge cases around batch boundaries.
- **Architecture evidence:** all 65 passed checks of inner-loop unroll factors, coordinate arithmetic allocation, absence of unintended outer-group expansion, one signed divider, and inferred producer/consumer dataflow with ping-pong storage.
- **Performance evidence:** all 65 fit the HLS resource estimates; 52 also passed the 150 MHz estimated-clock screen. Latencies are HLS estimates. The earlier physical-board run used an older kernel and 100 iterations; no board timing is claimed for this final sweep.

## Read the code in this order

1. [Active parameter header](src/kmeans_config.h) — lane defaults and workload sizes. Per-run compile flags select the actual lane counts.
2. [Active top-level kernel](src/lloyds_algorithm_top.cpp) — start at `lloyds_algorithm_top`. Each iteration clears partial sums, calls `process_iteration`, then calls `update_centres`. Input points stay in DDR; centers stay fixed throughout one assignment pass.
3. In `process_iteration`, `produce_batches` fills the next block from DDR while `consume_batches` reads the current block. The depth-two block stream handles first, last and partial batches with one consumer. At 16 coordinates × 2 bytes, one slot holds 32 KiB of point data.
4. `compute_batch → process_point_group` is the active distance/assignment path. It subtracts matching coordinates, squares and reduces the differences, chooses the nearest centroid, and updates lane-private sums, counts and distortion. Strict comparison preserves ascending-index tie breaking. Some older single-point helpers remain as math references.
5. `update_centres` merges partials, divides each coordinate sum by its cluster count and writes new centers. The shared divider preserves integer truncation; empty clusters follow the reference policy. [Testbench](tb/test_kmeans.cpp) checks final coordinates and distortions.
6. To trace synthesis line numbers, use the [frozen source](experiments/lane_blocks/src/lloyds_algorithm_top.cpp) and [hash manifest](experiments/lane_blocks/source_sha256.json). The promoted source has explanatory comment edits and the study buffer default. The frozen build used compile flags.

## What changed and why

| Experiment | Finding |
|---|---|
| [Point-lane loop restructuring](experiments/point_lane_schedule_20261121/) | Nesting complete distance loops inside each point lane let HLS serialize work. Moving the shared centroid/dimension loops outside the unrolled lane arithmetic improved point scaling on compute-heavy designs. |
| [Buffer-size sensitivity](reports/buffer_check/comparison.csv) | At 1/8/16, increasing the single buffer from 256 to 1,024 points lowered the estimate from 128.98 to 115.06 ms. At 4/1/1 the reduction was only 0.6%. The larger buffer reduced batch overhead. |
| [Shared-divider sweep](reports/shared_b1024/comparison.csv) | At 1/8/16 and buffer 1,024, sharing one divider reduced LUTs from 47,807 to 24,877. Latency increased from 115.06 to 115.87 ms. All 65 shared-divider builds used one divider. |
| [Lane audit](experiments/lane_contract/before.csv) | Six old builds used more arithmetic lanes than requested: point lanes 1 or 2, centroid lanes 1, 2 or 4, dimension lanes 16. HLS unrolled the outer centroid-group loop. The final kernel explicitly preserves reuse between groups. [Original log evidence](experiments/lane_blocks/old_centroid_unroll.log) |
| Double buffering | The first prototype duplicated compute hardware for the drain batch. The final depth-two stream uses a single producer and consumer. At matched 1/8/16 settings, estimated latency fell from **115.87 to 60.90 ms**. |

## How to interpret the final sweep

**1/8/16 is the fastest eligible design**, at 9,135,171 estimated cycles (60.90 ms). It uses 128 DSPs, 67 BRAM18Ks, 25,217 LUTs and 26,416 FFs. Its peak utilization is 35.74% (LUTs).

- **Point lanes help when compute dominates.** With one centroid lane and one dimension lane, going from one to sixteen point lanes reduced the cycles to compute a 1,024-point batch from 158,720 to 11,328. The inner distance loop achieved II=1 across those designs; the outer point-group loop was unpipelined. II always belongs to a specific loop.
- **The fastest pair is loader-limited in the HLS schedule.** At 1/8/16 and 2/8/16, the estimated producer time is 8,833 cycles per iteration. The consumer takes 8,281 and 8,273 cycles respectively. The combined stage takes 8,833 cycles in both. At two point lanes, HLS reports a carried read/write dependency on the cluster sum: two points start every two cycles. This does not establish physical DDR bandwidth saturation.
- **Correct hardware can still tie.** With one point lane and 16 dimension lanes, two centroid lanes use 32 DSPs and four use 64. They take 221.51 and 221.56 ms: 4,096 group steps at II=1 versus 2,048 at II=2 per batch. The four-lane report flags a compare/select dependency in the running nearest-centroid decision.
- **Pareto metric:** minimize latency and the **maximum** of DSP%, BRAM%, LUT% and FF%, among designs passing correctness, architecture, fit and clock checks. Eight designs survive; all eight use one point lane. This describes the sampled designs and chosen metrics, not a universal optimum. [Labeled frontier](experiments/lane_blocks/pareto_points.png) · [Frontier coordinates](experiments/lane_blocks/pareto_points.csv) · [Resource plots](experiments/lane_blocks/resources.png).

## Scripts and records

| Task | Script or artifact |
|---|---|
| Prepare/verify Pendigits | [prepare_pendigits.py](scripts/prepare_pendigits.py), [check_pendigits.py](scripts/check_pendigits.py). The latter is the earlier bounded validation, not the 65-run matrix. |
| Build one kernel, host or system | [run_hls.sh](scripts/run_hls.sh), [build_host.sh](scripts/build_host.sh), [run_system.sh](scripts/run_system.sh), [parameters.sh](scripts/parameters.sh). Use isolated sweep directories for concurrent runs. |
| Synthesize parameter sets | [sweep_synthesis.py](scripts/sweep_synthesis.py) is the general runner; the exact selected 65-config runner is `experiments/lane_blocks/run.py` on ECE010. Completed results may be reused by the runner: use a fresh output directory for a changed kernel. |
| Validate every config | [check_all.py](experiments/lane_blocks/check_all.py) plus [per-run C logs](experiments/lane_blocks/tests/). It compiles each configuration and checks it against the reference. |
| Retrieve and audit synthesis reports | [fetch.sh](experiments/lane_blocks/fetch.sh), [audit.py](experiments/lane_blocks/audit.py), [raw evidence archive](experiments/lane_blocks/evidence.tgz). The audit's source-line match refers to the frozen kernel; revisit it after editing that source. |
| Recreate final figures | [study_plot.py](experiments/lane_blocks/study_plot.py) and [resource_plot.py](experiments/lane_blocks/resource_plot.py). From `experiments/lane_blocks/`, run `python3 study_plot.py` then `python3 resource_plot.py`. |
| Inspect results without rerunning | [Synthesis summary](experiments/lane_blocks/summary.csv), [audit](experiments/lane_blocks/audit.csv), [final study with eligibility/Pareto flags](experiments/lane_blocks/study.csv). A row includes group schedule, per-resource use, clock estimate, and producer, consumer and dataflow cycles. |

## Short chat log · Nov 22 (paraphrased)

- **Why did four and eight centroid lanes originally tie?** The log showed that Vitis replicated the remaining centroid groups. We added an architecture check alongside the mathematical reference check.
- **Can we save LUTs without changing the math?** Yes. A single pipelined integer divider preserved the Pendigits results and nearly halved LUT use at 1/8/16 in the isolated comparison.
- **Can we overlap DDR loading and compute?** Yes. The first implementation duplicated the final-batch compute unit. We replaced it with one consumer and verified the generated hardware.
- **Why can an II of two show up with more lanes?** A lane count describes hardware width. II describes how often a particular loop starts; running sums or nearest-center comparisons can introduce dependencies. Check the named loop and its trip count.
- **What is still open?** Further accumulator banking and independent per-group minimum reduction were discussed as possible experiments. Neither optimization is part of the final verified sweep. Routed timing and physical DDR measurements would require a separate hardware study.
