open_project hls
set_top lloyds_algorithm_top
add_files {/scratch/643_vitis_krishp2/high_resource_20261202/src/lloyds_algorithm_top.cpp} -cflags {-DP_POINT=16 -DP_CENTROID=8 -DP_DIMENSION=16 -DBUFFER_POINTS=1024}
add_files {/scratch/643_vitis_krishp2/high_resource_20261202/src/lloyds_algorithm_util.cpp} -cflags {-DP_POINT=16 -DP_CENTROID=8 -DP_DIMENSION=16 -DBUFFER_POINTS=1024}
open_solution solution -flow_target vitis
set_part {xcu280-fsvh2892-2L-e}
create_clock -period 3.33333333 -name default
set_clock_uncertainty 27%
csynth_design
exit
