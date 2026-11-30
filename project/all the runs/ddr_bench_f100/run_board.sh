#!/bin/sh
# Run on the Ultra96 after booting with this bundle's BOOT.BIN.
set -eu
cd "$(dirname "$0")"
[ -z "${XCL_EMULATION_MODE:-}" ] || { echo "A physical-board run requires hardware mode"; exit 1; }
[ "$(uname -m)" = aarch64 ] || { echo "Run this on the Ultra96 board, not on $(uname -n)"; exit 1; }
sha256sum -c SHA256SUMS || exit 1
out=$(mktemp -d ./measurements_XXXXXX)
cp configuration.txt "$out/"
uname -n > "$out/board.txt"
./bench_host ./a.xclbin 1000 10 012 > "$out/run.log" 2>&1 || true
cat "$out/run.log"
grep -qx 'Execution mode: hardware' "$out/run.log"
echo 'mode,run,kernel_us,GBps' > "$out/timing.csv"
grep -E '^[0-2],[0-9]+,' "$out/run.log" >> "$out/timing.csv"
grep '^SUMMARY' "$out/run.log" > "$out/summary.txt"
grep -E '^Warm-up|^TEST' "$out/run.log" >> "$out/summary.txt"
cat "$out/summary.txt"
grep -qx 'TEST PASSED: 0 checksum mismatches' "$out/run.log" || { echo "Timed-run checksum mismatch: results not valid"; exit 1; }
echo "Saved results in $out"
