#!/usr/bin/env bash
set -eo pipefail
cd "$(dirname "$0")/.."
source scripts/parameters.sh
mode=${1:-cpu}
mkdir -p build/host
base=/afs/ece.cmu.edu/class/ece643/software/xilinxVitis
case "$mode" in
cpu)
    g++ ${param_flags} -std=c++14 -O2 -Wall -Wextra kmeans_host/main.cpp -o build/host/kmeans_reference
    build/host/kmeans_reference data
    ;;
sw_emu)
    export XILINX_XRT=$base/local_xrt/2023.2/opt/xilinx/xrt
    sysroot=$base/platforms/2023.2/u96v2_sbc_base_2023_2/sw/sysroots/cortexa72-cortexa53-xilinx-linux
    mkdir -p build/host/include
    cp -R "$sysroot/usr/include/CL" build/host/include/
    g++ ${param_flags} -std=c++14 -O2 -Wall -Wextra -D__VITIS_CL__ kmeans_host/main.cpp -Ibuild/host/include -I"$XILINX_XRT/include" -L"$XILINX_XRT/lib" -Wl,-rpath,"$XILINX_XRT/lib" -lxilinxopencl -lpthread -o build/host/kmeans_host_x86
    ;;
hw)
    sysroot=$base/platforms/2023.2/u96v2_sbc_base_2023_2/sw/sysroots/cortexa72-cortexa53-xilinx-linux
    "$base/Vitis/2023.2/gnu/aarch64/lin/aarch64-linux/bin/aarch64-linux-gnu-g++" --sysroot="$sysroot" ${param_flags} -std=c++14 -O2 -Wall -Wextra -D__VITIS_CL__ kmeans_host/main.cpp -I"$sysroot/usr/include/xrt" -L"$sysroot/usr/lib" -lxilinxopencl -lxrt_coreutil -lpthread -lrt -o build/host/kmeans_host
    ;;
*) echo 'Usage: build_host.sh cpu|sw_emu|hw' >&2; exit 2;;
esac
