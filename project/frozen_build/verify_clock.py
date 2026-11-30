import re
import sys
from pathlib import Path
stage, name, clock_id, mhz=sys.argv[1:]
stage=Path(stage)
evidence=stage/'evidence'
info=(evidence/'kmeans.xclbin.info').read_text()
assert re.search(r'--clock.id\s+'+clock_id+r':lloyds_algorithm_top_1\b',info)
clock='clk_wiz_0_clk_out'+str(int(clock_id)+1)
assert re.search(r'Name:\s*'+clock+r'\s+Type:\s*FIXED\s+Default Freq:\s*'+mhz+r' MHz',info)
report=next(evidence.glob('*timing_summary_routed.rpt')).read_text()
assert 'All user specified timing constraints are met.' in report
match=re.search(r'^\s*(-?\d+\.\d+)\s+(\d+\.\d+)\s+0\s+\d+\s+(-?\d+\.\d+)\s+(\d+\.\d+)\s+0\s+\d+',report,re.M)
assert match and float(match[1])>=0 and float(match[3])>=0
assert 'TEST PASSED' in (evidence/'correctness.log').read_text()
(stage/'configuration.txt').write_text(f'Configuration: {name}\nKernel: lloyds_algorithm_top (frozen clock_buffer_grid)\nLinked fixed clock: {mhz} MHz (clock ID {clock_id}, {clock})\nRouted WNS: {match[1]} ns; WHS: {match[3]} ns\nPendigits N=8192 K=8 D=16 iterations=1000\n1 warm-up + 10 timed hardware runs\n')
