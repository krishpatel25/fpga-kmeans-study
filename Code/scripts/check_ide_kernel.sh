# Sourced after parameters.sh; leaves xo set for the hardware linker.
xo="$project_root/krnl_kmeans/krnl_kmeans/lloyds_algorithm_top.xo"
ide_config="$project_root/krnl_kmeans/hls_config.cfg"
[[ -f "$xo" ]] || { echo "Missing $xo. Build krnl_kmeans in Vitis first." >&2; exit 1; }
# The IDE uses header defaults. Reject host-only overrides rather than silently
# linking a kernel that was compiled with different parallelism or buffer size.
for setting in P_POINT P_CENTROID P_DIMENSION BUFFER_POINTS; do
    [[ "${!setting}" == "$(header_default "$setting")" ]] || {
        echo "$setting differs from the IDE header default. Edit kmeans_config.h and rebuild krnl_kmeans." >&2
        exit 1
    }
done
# This workflow expects no extra compiler flags in the IDE configuration.
# Fail explicitly if that changes, since flags could override header settings.
if grep -Eq '^syn.cflags=[[:space:]]*[^[:space:]]' "$ide_config"; then
    echo "Nonempty IDE syn.cflags: cannot validate header-based parameters. Clear overrides and rebuild krnl_kmeans." >&2
    exit 1
fi
for input in "$project_root"/src/*.h "$project_root"/src/*.cpp "$ide_config"; do
    if [[ "$input" -nt "$xo" ]]; then
        echo "Kernel output is older than $input. Rebuild krnl_kmeans before building kmeans_system." >&2
        exit 1
    fi
done
printf 'Hardware kernel: %s\n' "$xo"
