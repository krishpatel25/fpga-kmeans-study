#!/usr/bin/env bash
# E1 build on ece010/ece024: C-sim, HLS compile, link, package, bundle.
#   Usage: bash build.sh 300|200 [out_root]
# Produces <out_root>/ddr_bench_f<MHz>/ with a.xclbin, BOOT.BIN, bench_host,
# run_board.sh, SHA256SUMS and evidence/ (burst inference, timing, clock pin).
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
mhz=${1:?Usage: build.sh 300|200 [out_root]}
case "$mhz" in 300) clock_id=1;; 200) clock_id=4;; 150) clock_id=0;; 100) clock_id=3;;
    *) echo "Unsupported clock $mhz (platform ids: 150=0 300=1 100=3 200=4)" >&2; exit 2;; esac
out_root=${2:-/scratch/643_vitis_krishp2/ddr_read_bench}
base=/afs/ece.cmu.edu/class/ece643/software/xilinxVitis
source "$base/Vitis/2023.2/settings64.sh"
export LM_LICENSE_FILE="${LM_LICENSE_FILE:+$LM_LICENSE_FILE:}2101@xilinx-lic.ece.cmu.edu"
platform=$base/platforms/2023.2/u96v2_sbc_base_2023_2/export/u96v2_sbc_base_2023_2-vitis-platform/u96v2_sbc_base_2023_2-vitis-platform.xpfm
sysroot=$base/platforms/2023.2/u96v2_sbc_base_2023_2/sw/sysroots/cortexa72-cortexa53-xilinx-linux
cfg=ddr_bench_f$mhz
work=$out_root/work_$cfg
bundle=$out_root/$cfg
[ ! -e "$work" ] || { echo "$work exists; move it aside first" >&2; exit 1; }
mkdir -p "$work" "$bundle/evidence"
# Each build runs in its own directory: v++ keeps its Vivado project in ./_x,
# and two builds sharing one cwd would overwrite each other's intermediates.
cd "$work"
exec > >(tee "$work/build.log") 2>&1
echo "== $cfg: clock id $clock_id, started $(date)"

echo "== 1. C simulation (all three modes vs CPU checksum)"
g++ -std=c++14 -O2 -I"$XILINX_HLS/include" "$here/tb/test_bench.cpp" "$here/src/ddr_read_bench.cpp" -o "$work/csim"
"$work/csim" | tee "$bundle/evidence/csim.log"

echo "== 2. HLS compile"
v++ -c -t hw --platform "$platform" -k ddr_read_bench --hls.clock "${mhz}000000:ddr_read_bench" \
    "$here/src/ddr_read_bench.cpp" -o "$work/ddr_read_bench.xo"
# Burst inference is the point of modes 0 vs 1: keep the HLS messages.
grep -rhiE "burst|volatile" "$work/_x" --include='*.log' | sort -u > "$bundle/evidence/burst_inference.txt" || true
find "$work/_x" -name 'csynth.rpt' -path '*syn/report*' -exec cp {} "$bundle/evidence/" \; -quit

echo "== 3. Link"
printf '[connectivity]\nnk=ddr_read_bench:1:ddr_read_bench_1\n\n[clock]\nid=%s:ddr_read_bench_1\n' "$clock_id" > "$work/link.cfg"
cp "$work/link.cfg" "$bundle/evidence/"
v++ -l -t hw --platform "$platform" --config "$work/link.cfg" --save-temps "$work/ddr_read_bench.xo" -o "$work/ddr_link.xclbin"
find "$work/_x" -name '*timing_summary_routed.rpt' -exec cp {} "$bundle/evidence/" \; -quit
xclbinutil --info --input "$work/ddr_link.xclbin" > "$bundle/evidence/xclbin.info"
# Stop unless the hardware handoff shows the kernel on the requested clock and routing met timing.
python3 "$here/verify_clock.py" "$work" "$bundle" "$clock_id" "$mhz"

echo "== 4. Host (aarch64)"
"$base/Vitis/2023.2/gnu/aarch64/lin/aarch64-linux/bin/aarch64-linux-gnu-g++" --sysroot="$sysroot" -std=c++14 -O2 -Wall -Wextra \
    "$here/host/main.cpp" -I"$here/host" -I"$sysroot/usr/include/xrt" -L"$sysroot/usr/lib" \
    -lxilinxopencl -lxrt_coreutil -lpthread -lrt -o "$work/bench_host"

echo "== 5. Package"
# Link output is ddr_link.xclbin: the packager writes its own a.xclbin into the cwd.
v++ -p -t hw --platform "$platform" --config "$here/../../kmeans_system/package/package.cfg" \
    --package.out_dir "$work/package" --package.sd_file "$work/bench_host" "$work/ddr_link.xclbin"
sd=$work/package/sd_card
cp "$sd/BOOT.BIN" "$sd/a.xclbin" "$sd/bench_host" "$bundle/"
cmp "$bundle/BOOT.BIN" "$work/package/BOOT.BIN"
cmp "$bundle/bench_host" "$work/bench_host"
file "$bundle/bench_host" | grep -qi aarch64
xclbinutil --info --input "$bundle/a.xclbin" > "$bundle/evidence/packaged.info"
grep -q "ddr_read_bench" "$bundle/evidence/packaged.info"
cp "$here/run_board.sh" "$bundle/"
printf 'Configuration: %s\nKernel: ddr_read_bench (E1), modes 0 volatile-batched, 1 burst-batched, 2 burst-flat\nTarget kernel clock: %s MHz (clock ID %s)\nWorkload: 8192 points x 32 B x 1000 iterations = 262144000 bytes per run\n1 warm-up + 10 timed hardware runs per mode\n' \
    "$cfg" "$mhz" "$clock_id" > "$bundle/configuration.txt"
cat "$bundle/evidence/timing_line.txt" >> "$bundle/configuration.txt"
cp "$here/src/ddr_read_bench.cpp" "$here/host/main.cpp" "$here/host/bench_reference.h" "$bundle/evidence/"
(cd "$bundle" && chmod +x bench_host run_board.sh && sha256sum a.xclbin bench_host BOOT.BIN run_board.sh configuration.txt > SHA256SUMS && sha256sum -c SHA256SUMS)
echo "== done $(date): $bundle"
