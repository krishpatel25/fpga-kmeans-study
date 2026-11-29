# Shared compile-time configuration for kernel, testbench and host.
# Read editable header defaults; optional environment overrides take precedence.
config_header="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/src/kmeans_config.h"
header_default() {
    python3 - "$config_header" "$1" <<'PYCONFIG'
import re, sys
text = open(sys.argv[1]).read()
match = re.search(r"^#define\s+" + sys.argv[2] + r"\s+(\d+)\s*$", text, re.M)
if not match:
    raise SystemExit("Expected an integer setting for " + sys.argv[2])
print(match.group(1))
PYCONFIG
}
P_POINT=${P_POINT:-$(header_default P_POINT)}
P_CENTROID=${P_CENTROID:-$(header_default P_CENTROID)}
P_DIMENSION=${P_DIMENSION:-$(header_default P_DIMENSION)}
BUFFER_POINTS=${BUFFER_POINTS:-$(header_default BUFFER_POINTS)}
case "$BUFFER_POINTS" in ""|0|*[!0-9]*) echo "Invalid BUFFER_POINTS" >&2; exit 2;; esac
case "$P_POINT" in 1|2|4|8|16) ;; *) echo 'Invalid P_POINT' >&2; exit 2;; esac
case "$P_CENTROID" in 1|2|4|8) ;; *) echo 'Invalid P_CENTROID' >&2; exit 2;; esac
case "$P_DIMENSION" in 1|2|4|8|16) ;; *) echo 'Invalid P_DIMENSION' >&2; exit 2;; esac
param_flags="-DP_POINT=$P_POINT -DP_CENTROID=$P_CENTROID -DP_DIMENSION=$P_DIMENSION -DBUFFER_POINTS=$BUFFER_POINTS"
export P_POINT P_CENTROID P_DIMENSION BUFFER_POINTS
