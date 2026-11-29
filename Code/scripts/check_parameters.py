#!/usr/bin/env python3
"""Fast C correctness matrix using the actual Vitis ap_int types (not RTL)."""
import datetime, os, subprocess
from pathlib import Path
root=Path(__file__).resolve().parents[1]
out=root/'build'/('parameter_checks_'+datetime.datetime.now().strftime('%Y%m%d_%H%M%S'))
out.mkdir(parents=True)
include='/afs/ece.cmu.edu/class/ece643/software/xilinxVitis/Vitis_HLS/2023.2/include'
for pp,pk,pd,b in [(1,1,1,256),(2,2,2,256),(4,4,4,256),(16,8,16,256),(1,8,1,256),(4,1,16,256),(4,2,4,17),(16,2,2,7)]:
    tag=f'p{pp}_k{pk}_d{pd}_b{b}'
    cmd=['g++','-std=c++14','-O2','-Wno-unknown-pragmas',f'-I{include}',f'-I{root}/src',f'-DP_POINT={pp}',f'-DP_CENTROID={pk}',f'-DP_DIMENSION={pd}',f'-DBUFFER_POINTS={b}',f'-DKMEANS_DATA_DIR="{root}/data"',str(root/'src/lloyds_algorithm_top.cpp'),str(root/'src/lloyds_algorithm_util.cpp'),str(root/'tb/test_kmeans.cpp'),'-o',str(out/tag)]
    with (out/(tag+'.log')).open('w') as log:
        subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,check=True)
        subprocess.run([str(out/tag)],stdout=log,stderr=subprocess.STDOUT,check=True)
    print(tag+': PASS',flush=True)
print('C correctness logs: '+str(out),flush=True)
