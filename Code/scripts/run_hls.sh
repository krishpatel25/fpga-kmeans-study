#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
source scripts/parameters.sh
action=${1:-all}
case "$action" in csim|csynth|all) ;; *) echo 'Usage: scripts/run_hls.sh [csim|csynth|all]' >&2; exit 2;; esac
if ! command -v vitis-run >/dev/null && [[ -f /afs/ece.cmu.edu/class/ece643/software/xilinxVitis/Vitis/2023.2/settings64.sh ]]; then
    set +u
    source /afs/ece.cmu.edu/class/ece643/software/xilinxVitis/Vitis/2023.2/settings64.sh
    export LM_LICENSE_FILE="${LM_LICENSE_FILE:+$LM_LICENSE_FILE:}2101@xilinx-lic.ece.cmu.edu"
    set -u
fi
if ! command -v vitis-run >/dev/null; then echo 'Vitis is not on PATH. Source your Lab 3 Vitis 2023.2 settings64.sh first.' >&2; exit 127; fi
run_id=p${P_POINT}_k${P_CENTROID}_d${P_DIMENSION}_b${BUFFER_POINTS}_$(date +%Y%m%d_%H%M%S)_$$
run_dir="build/$run_id"
log_dir="logs/$run_id"
mkdir -p "$run_dir" "$log_dir" krnl_kmeans
ln -sfn "$run_id" logs/latest
printf 'Run: %s\nLogs: %s\n' "$run_id" "$log_dir"
project_root=$(pwd)
cat > "$run_dir/hls_config.cfg" <<EOF
part=xczu3eg-sbva484-1-i
[hls]
flow_target=vitis
syn.top=lloyds_algorithm_top
syn.file=$project_root/src/lloyds_algorithm_top.cpp
syn.file=$project_root/src/lloyds_algorithm_util.cpp
syn.file=$project_root/src/lloyds_algorithm.h
syn.file=$project_root/src/lloyds_algorithm_util.h
syn.file=$project_root/src/instance643.h
syn.file=$project_root/src/kmeans_config.h
syn.cflags=$param_flags
tb.file=$project_root/tb/test_kmeans.cpp
tb.cflags=$param_flags -I$project_root/src -DKMEANS_DATA_DIR=\\\"$project_root/data\\\"
clock=6.6ns
clock_uncertainty=27%
package.output.format=xo
EOF
# The IDE always follows the editable header, not the last CLI override.
python3 - "$run_dir/hls_config.cfg" krnl_kmeans/hls_config.cfg <<'PYIDE'
import re, sys
text = open(sys.argv[1]).read()
text = re.sub(r"-D(?:P_(?:POINT|CENTROID|DIMENSION)|BUFFER_POINTS)=\d+ ?", "", text)
open(sys.argv[2], "w").write(text)
PYIDE
if [[ "$action" == csim || "$action" == all ]]; then vitis-run --mode hls --csim --config "$run_dir/hls_config.cfg" --work_dir "$run_dir/hls" 2>&1 | tee "$log_dir/csim.log"; fi
if [[ "$action" == csynth || "$action" == all ]]; then v++ --compile --mode hls --config "$run_dir/hls_config.cfg" --work_dir "$run_dir/hls" 2>&1 | tee "$log_dir/csynth.log"; fi

if [[ "$action" == csynth || "$action" == all ]]; then
    ln -sfn "$run_id" build/latest_hls
    python3 scripts/print_hls_summary.py "$run_dir/hls/hls/syn/report/lloyds_algorithm_top_csynth.xml" | tee "$log_dir/summary.txt"
else
    printf '\nC simulation checks correctness only. Run csynth for FPGA resource/timing estimates.\n'
fi
