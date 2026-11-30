# E1 — DDR read benchmark

Measures the sustained rate at which the K-means kernel's memory path can read
the workload: 8,192 points × 32 B × 1,000 iterations = 262.144 MB per run,
through one 256-bit `m_axi` bundle (`gmem0`) with HLS default burst settings,
the same as the frozen `clock_buffer_grid` kernel. No compute; a checksum
(checked by the host against a CPU model) keeps every read live.

One build, three read modes selected at run time:

| Mode | Pointer | Structure | Isolates |
|---:|---|---|---|
| 0 | `volatile` (as in K-means) | 1,024-point BRAM batches, dataflow via `stream_of_blocks<.,2>` | exact K-means loader replica |
| 1 | non-volatile | same batches and dataflow | effect of `volatile` (burst inference) |
| 2 | non-volatile | one flat streaming loop over all points | effect of batching |

Built at 300 MHz (clock id 1, matches `2/8/16`) and 200 MHz (clock id 4, matches `1/8/16`).

## Build (ece010 / ece024)
```bash
cd /scratch/643_vitis_krishp2/project/experiments/ddr_read_bench
bash build.sh 300 &
bash build.sh 200 &
wait
```
Each build runs C-sim first (all modes vs the CPU checksum) and stops on any
failure. Check `evidence/burst_inference.txt`: HLS should report an inferred
read burst for `data_b` and none (or a volatile warning) for `data_v`.

## Board
Boot with the bundle's `BOOT.BIN`, then `sh run_board.sh` in the bundle folder.
Output: `measurements_*/run.log`, `timing.csv`, `summary.txt` (median GB/s per mode).

## Predictions (dated 2026-11-28, before any E1 build or run)
Finalists measured 2026-11-28: `1/8/16`@200 110.85 ms (2.36 GB/s), `2/8/16`@300 115.67 ms (2.27 GB/s).
- P1. Mode 0 reproduces the finalists: 2.2–2.5 GB/s at both clocks (≈105–120 ms).
  If true, the finalists are fully limited by their loader's read path.
- P2. Mode 1 or 2 is clearly faster than mode 0 (> 3 GB/s) if `volatile`
  suppresses bursts. If modes 0–2 are equal, the limit is the platform DDR
  path, not the kernel code.
- P3. Mode 0 at 300 MHz is no faster than at 200 MHz (the finalists' clock
  ordering reversed on the board).

### Note added 2026-11-28 after the predictions, before any E1 run
The existing `2/8/16`@300 HLS log (`board_eight_20261127_v1/work/p2_c8_d16_b1024_f300/vitis_hls.log`)
reports `HLS 214-115: Multiple burst reads of variable length and bit width 256 in loop 'load_batch' ... inferred on bundle 'gmem0'`
despite the `volatile` pointer. So the K-means loader already bursts (default 16 beats × 32 B); P2 is now expected to be
false (modes 0 and 1 about equal). The same log also reports "missed bursts" elsewhere in the design.

## Results — 200 MHz (board, 2026-11-28, two runs, host v1)
| Mode | Median kernel ms | GB/s | % of 4.264 GB/s |
|---:|---:|---:|---:|
| 0 volatile, batched (K-means loader replica) | 108.00 / 108.04 | 2.427 | 56.9 |
| 1 non-volatile, batched | 107.95 / 107.96 | 2.428 | 56.9 |
| 2 non-volatile, flat stream | 98.74 / 98.75 | 2.655 | 62.3 |

- Timed runs: 30/30 correct checksums in each run. The untimed mode-0 warm-up (first launch of the process) returned 0 in both runs;
  host v1 then aborted run_board.sh before writing summary.txt, so summaries were regenerated from run.log. Host v2 binds all
  kernel arguments before the first transfer (K-means host order) and reports warm-up mismatches separately; it is built on ece010
  (`ddr_read_bench/host_v2`) and not yet copied into the local bundles. Cause of the warm-up zero is not established.
- P1 true: the loader replica (108.0 ms) accounts for 97.4% of `1/8/16`@200 (110.85 ms); compute adds ~2.8 ms.
- P2 false: `volatile` has no measurable effect (HLS inferred bursts for both pointers).
- Batching costs 9.3 ms per run = ~1.16 µs (~232 cycles) per 1,024-point batch, consistent with one DDR read-latency
  round trip each time the producer starts a new batch.

## Results — 300 MHz (board, 2026-11-28, one run, host v1)
| Mode | Median kernel ms | GB/s | vs 200 MHz |
|---:|---:|---:|---:|
| 0 loader replica | 112.53 | 2.330 | 4.2% slower |
| 1 non-volatile, batched | 112.50 | 2.330 | 4.2% slower |
| 2 flat stream | 107.07 | 2.448 | 8.4% slower |

- Timed runs all correct; the untimed mode-0 warm-up again returned 0 (same first-launch symptom as at 200 MHz).
- P3 true: the 300 MHz kernel clock reads DDR more slowly than 200 MHz, in every mode. This reproduces the finalist reversal
  (`2/8/16`@300 115.67 ms vs `1/8/16`@200 110.85 ms) with no compute in the kernel at all.
- `2/8/16`@300 is 97.3% loader-bound (112.53 of 115.67 ms); `1/8/16`@200 is 97.4% (108.0 of 110.85 ms).
