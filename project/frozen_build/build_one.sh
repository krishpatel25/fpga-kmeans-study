#!/usr/bin/env bash
set -eo pipefail
root=$(cd "$(dirname "$0")" && pwd)
project_root="$root"
read -r points centroids dimensions buffer mhz clock_id < <(awk -v n="$1" '$1==n {print $2,$3,$4,$5,$6,$7}' "$root/jobs.tsv")
name="$1"
kernel_src="$root/experiments/clock_buffer_grid/src"
(cd "$kernel_src/.." && sha256sum -c source.sha256)
base=/afs/ece.cmu.edu/class/ece643/software/xilinxVitis
source "$base/Vitis/2023.2/settings64.sh"
export LM_LICENSE_FILE="${LM_LICENSE_FILE:+$LM_LICENSE_FILE:}2101@xilinx-lic.ece.cmu.edu"
platform="$base/platforms/2023.2/u96v2_sbc_base_2023_2/export/u96v2_sbc_base_2023_2-vitis-platform/u96v2_sbc_base_2023_2-vitis-platform.xpfm"
out="$root/work/$name"
mkdir "$out"
cd "$out"
flags="-DP_POINT=$points -DP_CENTROID=$centroids -DP_DIMENSION=$dimensions -DBUFFER_POINTS=$buffer"
printf '%s\n' "$name" > selection.txt
sha256sum "$kernel_src"/* > source.sha256
g++ -std=c++14 -O2 -Wno-unknown-pragmas $flags -I"$base/Vitis_HLS/2023.2/include" -I"$kernel_src" "-DKMEANS_DATA_DIR=\"$project_root/data/pendigits\"" "$kernel_src/lloyds_algorithm_top.cpp" "$kernel_src/lloyds_algorithm_util.cpp" "$project_root/tb/test_kmeans.cpp" -o check
./check > correctness.log
cat > export.tcl <<TCL
open_project hls
set_top lloyds_algorithm_top
add_files {$kernel_src/lloyds_algorithm_top.cpp} -cflags {$flags}
add_files {$kernel_src/lloyds_algorithm_util.cpp} -cflags {$flags}
open_solution solution -flow_target vitis
set_part {xczu3eg-sbva484-1-i}
create_clock -period [expr {1000.0/$mhz}] -name default
set_clock_uncertainty 27%
csynth_design
export_design -format xo -output {$out/kernel.xo}
exit
TCL
vitis_hls -f export.tcl > export.log 2>&1
sed "s/^id=0:/id=$clock_id:/" "$project_root/kmeans_system/hw_link/kmeans-link.cfg" > link.cfg
grep -qx "id=$clock_id:lloyds_algorithm_top_1" link.cfg
v++ -l -t hw --platform "$platform" --config link.cfg --save-temps kernel.xo -o kmeans.xclbin > link.log 2>&1

sysroot="$base/platforms/2023.2/u96v2_sbc_base_2023_2/sw/sysroots/cortexa72-cortexa53-xilinx-linux"
"$base/Vitis/2023.2/gnu/aarch64/lin/aarch64-linux/bin/aarch64-linux-gnu-g++" --sysroot="$sysroot" $flags "-DBOARD_CONFIG_NAME=\"$name\"" -DBOARD_LINK_CLOCK_MHZ="$mhz" -std=c++14 -O2 -D__VITIS_CL__ "$root/kmeans_host/main.cpp" -I"$sysroot/usr/include/xrt" -L"$sysroot/usr/lib" -lxilinxopencl -lxrt_coreutil -lpthread -lrt -o kmeans_host
mkdir data
cp "$root"/data/pendigits/*.csv data/
v++ -p -t hw --platform "$platform" --config "$root/kmeans_system/package/package.cfg" --package.out_dir "$out/package" --package.sd_file "$out/kmeans_host" --package.sd_file "$out/data" "$out/kmeans.xclbin" > package.log 2>&1
sd=package/sd_card
stage=$(mktemp -d "$root/delivery/.${name}_XXXXXX")
cp "$sd"/{BOOT.BIN,a.xclbin,kmeans_host} "$stage/"
cp -R "$sd/data" "$stage/"
cmp "$stage/BOOT.BIN" package/BOOT.BIN
cmp "$stage/kmeans_host" kmeans_host
cmp "$stage/data/points.csv" "$root/data/pendigits/points.csv"
cmp "$stage/data/initial_centers.csv" "$root/data/pendigits/initial_centers.csv"
file "$stage/kmeans_host" | grep -i aarch64
xclbinutil --input "$stage/a.xclbin" --info > packaged.info
grep -q "lloyds_algorithm_top" packaged.info
mkdir "$stage/evidence"
imp=_x/reports/link/imp
cp "$imp"/*timing_summary_routed.rpt "$imp"/*kernel_util_routed.rpt "$stage/evidence/"
cp source.sha256 selection.txt correctness.log link.cfg kmeans.xclbin.info packaged.info "$stage/evidence/"
python3 "$root/verify_clock.py" "$stage" "$name" "$clock_id" "$mhz"
cp "$root/run_board.sh" "$stage/"
(cd "$stage" && chmod +x kmeans_host run_board.sh && sha256sum BOOT.BIN a.xclbin kmeans_host data/*.csv run_board.sh configuration.txt > SHA256SUMS && sha256sum -c SHA256SUMS)
mv -T "$stage" "$root/delivery/$name"
