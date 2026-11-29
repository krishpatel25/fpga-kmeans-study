#!/bin/sh
set -eu
cd "$(dirname "$0")"
[ -z "${XCL_EMULATION_MODE:-}" ] || { echo "A physical-board run requires hardware mode"; exit 1; }
sha256sum -c SHA256SUMS || exit 1
out=$(mktemp -d ./measurements_XXXXXX)
cat configuration.txt | tee "$out/configuration.txt"
uname -n > "$out/board.txt"
date -u >> "$out/board.txt"
printf 'run,kernel_us,transfers_kernel_readback_us\n' > "$out/timing.csv"
i=0
while [ "$i" -le 10 ]; do
    if [ "$i" -eq 0 ]; then echo "Warm-up (excluded)"; else echo "Timed run $i of 10"; fi
    log="$out/run_$i.log"
    ./kmeans_host ./a.xclbin ./data > "$log" 2>&1 || { cat "$log"; exit 1; }
    cat "$log"
    grep -qx 'Execution mode: hardware' "$log"
    grep -qx 'TEST PASSED: 0 mismatches' "$log"
    if [ "$i" -gt 0 ]; then
        awk -v n="$i" '/^Kernel event time:/ && $4 ~ /^[0-9]+([.][0-9]+)?$/ && $11 ~ /^[0-9]+([.][0-9]+)?$/ && $4+0>0 && $11+0 >= $4+0 {print n "," $4 "," $11; hits++} END {if(hits!=1) exit 1}' "$log" >> "$out/timing.csv"
    fi
    i=$((i+1))
done
for col in 2 3; do
    tail -n +2 "$out/timing.csv" | cut -d, -f"$col" | sort -n > "$out/sorted_$col.txt"
    awk -v c="$col" '{v[NR]=$1} END {if(NR!=10)exit 1; printf "%s (ms), n=10: best %.6f, median %.6f, max %.6f\n",(c==2?"Kernel":"Transfers + kernel + readback"),v[1]/1000,(v[5]+v[6])/2000,v[10]/1000}' "$out/sorted_$col.txt"
done > "$out/summary.txt"
cat "$out/summary.txt"
echo "Saved results in $out"
