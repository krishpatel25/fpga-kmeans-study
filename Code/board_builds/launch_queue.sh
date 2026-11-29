#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
mkdir -p work delivery logs
ln -sfn experiments/clock_buffer_grid/src src
case "$(hostname -s)" in
 ece010) ids="1 3 5 7";;
 ece024) ids="2 4 6 8";;
 *) exit 2;;
esac
for i in $ids; do
 name=$(awk -v row="$i" 'NR==row {print $1}' jobs.tsv)
 (if bash build_one.sh "$name" >"logs/$name.log" 2>&1; then echo PASS; else echo "FAIL $?"; fi >"logs/$name.status") &
 if [ "$(jobs -pr | wc -l)" -ge 2 ]; then wait -n; fi
done
wait
