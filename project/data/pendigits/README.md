# PenDigits hardware experiment

Source: https://www.timeseriesclassification.com/aeon-toolkit/PenDigits.zip
Description: https://www.timeseriesclassification.com/description.php?Dataset=PenDigits
Original archive retained in raw/PenDigits.zip. Citation: F. Alimoglu (1996), Combining Multiple Classifiers for Pen-Based Handwritten Digit Recognition; UCI dataset redistributed by the UEA Time Series Classification archive.

## Workload
- 8,192 samples, 16 coordinates, K=8; fixed-seed (643) random sample without replacement from the combined 7,494 train and 3,498 test records.
- Each record contains two length-eight sequences. Flattening order: x1,y1,...,x8,y8. No temporal alignment or DTW is used; this experiment uses ordinary Euclidean K-means on the flattened vectors.
- Original integers 0..100 are multiplied by eight, giving raw coordinates 0..800. With six fractional bits this represents original/8. This uniform normalization preserves Euclidean geometry before fixed-point rounding. Both reference and kernel use identical quantized inputs.
- Conservative bounds including empty centers at zero: coordinate sum <=6,553,600; total assignment distortion <=1,310,720,000, below signed 32-bit capacity. Using original*64 instead would not provide this worst-case distortion guarantee.
- Eight initial centers selected by deterministic farthest-first initialization, independent of labels. This is not K-means++.
- sample_manifest.csv preserves original split, zero-based source row and digit label for each sample. Labels are never input coordinates.
- This merged subset is a hardware benchmark, not a held-out classification evaluation. K=8 is retained for the existing experiment; ten digit classes do not imply eight semantic classes.
- metadata.json records hashes, parameters, preprocessing and initial-center indices.

## ECE010
From /scratch/643_vitis_krishp2/project:

    python3 scripts/prepare_pendigits.py
    python3 scripts/check_pendigits.py

The check builds isolated native HLS C tests at L=6 for 1/1/1 and 2/8/16, plus a CPU reference at the active header's iteration count. It does not alter src, synthesize hardware, or run the board.

## Board command
Copy this folder to the board alongside the host and matching xclbin, then use:

    ./kmeans_host a.xclbin data/pendigits

Host and xclbin must have matching workload/iteration settings. The dataset change alone does not require resynthesis when N/K/D and arithmetic remain unchanged; any pending source changes still require rebuilding. Existing synthetic data/points.csv and data/initial_centers.csv remain intact. The default packaging/test scripts still use that synthetic dataset unless this directory is explicitly selected.
