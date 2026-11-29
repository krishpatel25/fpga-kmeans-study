#!/usr/bin/env python3
"""Bounded native HLS C checks; isolated L=6, no active source changes."""
from pathlib import Path
import re, shutil, subprocess
root=Path(__file__).resolve().parents[1]
out=root/'build/pendigits_checks'
out.mkdir(parents=True,exist_ok=True)
for name in ('src','tb','kmeans_host'):
    
    if (out/name).exists(): shutil.rmtree(str(out/name))
    shutil.copytree(str(root/name),str(out/name))
p=out/'src/kmeans_config.h'
p.write_text(re.sub(r'#define L\s+\d+', '#define L 6',p.read_text()))
inc='/afs/ece.cmu.edu/class/ece643/software/xilinxVitis/Vitis_HLS/2023.2/include'
for pp,pk,pd in [(1,1,1),(2,8,16)]:
    tag=f'p{pp}_k{pk}_d{pd}'
    cmd=['g++','-std=c++14','-O2','-Wno-unknown-pragmas',f'-I{inc}',f'-I{out}/src',f'-DP_POINT={pp}',f'-DP_CENTROID={pk}',f'-DP_DIMENSION={pd}',f'-DKMEANS_DATA_DIR="{root}/data/pendigits"',str(out/'src/lloyds_algorithm_top.cpp'),str(out/'src/lloyds_algorithm_util.cpp'),str(out/'tb/test_kmeans.cpp'),'-o',str(out/tag)]
    with (out/(tag+'.log')).open('w') as log:
        subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,check=True)
        subprocess.run([str(out/tag)],stdout=log,stderr=subprocess.STDOUT,check=True)
    print(tag+': PASS (L=6, full PenDigits subset plus existing edge cases)',flush=True)
# Full active iteration count, independent CPU reference, without changing sources.
subprocess.run(['g++','-std=c++14','-O2',str(root/'kmeans_host/main.cpp'),'-o',str(out/'reference')],check=True)
with (out/'reference.log').open('w') as log:
    subprocess.run([str(out/'reference'),str(root/'data/pendigits')],stdout=log,stderr=subprocess.STDOUT,check=True)
print('Full active-L CPU reference: PASS; see reference.log',flush=True)
