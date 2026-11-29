#!/usr/bin/env bash
# Build the host and full linked kernel. sw_emu also executes correctness checks.
set -eo pipefail
cd "$(dirname "$0")/.."
source scripts/parameters.sh
mode=${1:-sw_emu}
case "$mode" in sw_emu|hw) ;; *) echo 'Usage: run_system.sh sw_emu|hw' >&2; exit 2;; esac
base=/afs/ece.cmu.edu/class/ece643/software/xilinxVitis
source "$base/Vitis/2023.2/settings64.sh"
export XILINX_XRT=$base/local_xrt/2023.2/opt/xilinx/xrt
export LD_LIBRARY_PATH="$XILINX_XRT/lib:${LD_LIBRARY_PATH:-}"
export LM_LICENSE_FILE="${LM_LICENSE_FILE:+$LM_LICENSE_FILE:}2101@xilinx-lic.ece.cmu.edu"
platform=$base/platforms/2023.2/u96v2_sbc_base_2023_2/export/u96v2_sbc_base_2023_2-vitis-platform/u96v2_sbc_base_2023_2-vitis-platform.xpfm
project_root=$PWD
run_id="system_${mode}_$(date +%Y%m%d_%H%M%S)_$$"
out="$project_root/build/$run_id"
mkdir -p "$out" "logs/$run_id"
exec > >(tee "logs/$run_id/system.log") 2>&1
bash scripts/build_host.sh "$mode"
if [[ "$mode" == sw_emu ]]; then
    v++ -c $param_flags -t sw_emu --platform "$platform" -k lloyds_algorithm_top -I "$project_root/src" "$project_root/src/lloyds_algorithm_top.cpp" "$project_root/src/lloyds_algorithm_util.cpp" --temp_dir "$out/compile" -o "$out/lloyds_algorithm_top.xo"
    xo="$out/lloyds_algorithm_top.xo"
else
    # Use the HLS component built by the Vitis IDE, not the CLI run archive.
    source "$project_root/scripts/check_ide_kernel.sh"
fi
v++ -l -t "$mode" --platform "$platform" --config "$project_root/kmeans_system/hw_link/kmeans-link.cfg" --temp_dir "$out/link" "$xo" -o "$out/kmeans.xclbin"
if [[ "$mode" == sw_emu ]]; then
    emconfigutil --platform "$platform" --od "$out"
    cd "$out"
    export EMCONFIG_PATH="$out"
    export XCL_EMULATION_MODE=sw_emu
    "$project_root/build/host/kmeans_host_x86" "$out/kmeans.xclbin" "$project_root/data"
else
    v++ -p -t hw --platform "$platform" --config "$project_root/kmeans_system/package/package.cfg" --package.out_dir "$out/package" --package.sd_file "$project_root/build/host/kmeans_host" --package.sd_file "$project_root/data" "$out/kmeans.xclbin"
    echo "Hardware package: $out/package (board execution not performed)"
fi
printf 'System artifacts: %s\n' "$out"
