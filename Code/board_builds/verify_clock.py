import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
stage, name, clock_id, mhz=sys.argv[1:]
stage=Path(stage)
evidence=stage/'evidence'
info=(evidence/'kmeans.xclbin.info').read_text()
assert re.search(r'--clock.id\s+'+clock_id+r':lloyds_algorithm_top_1\b',info)
clock='clk_wiz_0_clk_out'+str(int(clock_id)+1)
assert re.search(r'Name:\s*'+clock+r'\s+Type:\s*FIXED\s+Default Freq:\s*'+mhz+r' MHz',info)
handoff, = Path('_x/link/vivado/vpl/prj').glob('*.gen/sources_1/bd/*/hw_handoff/*.hwh')
ports = [port for module in ET.parse(handoff).iter('MODULE')
         if module.get('INSTANCE') == 'lloyds_algorithm_top_1'
         for port in module.findall('./PORTS/PORT') if port.get('NAME') == 'ap_clk']
assert len(ports) == 1 and int(ports[0].get('CLKFREQUENCY')) == int(mhz)*1000000
assert ports[0].get('SIGNAME') == clock
(evidence/'kernel_clock_pin.txt').write_text(str(ports[0].attrib)+'\n')
report=next(evidence.glob('*timing_summary_routed.rpt')).read_text()
assert 'All user specified timing constraints are met.' in report
match=re.search(r'^\s*(-?\d+\.\d+)\s+(\d+\.\d+)\s+0\s+\d+\s+(-?\d+\.\d+)\s+(\d+\.\d+)\s+0\s+\d+',report,re.M)
assert match and float(match[1])>=0 and float(match[3])>=0
assert 'TEST PASSED' in (evidence/'correctness.log').read_text()
(stage/'configuration.txt').write_text(f'Configuration: {name}\nKernel: lloyds_algorithm_top (frozen clock_buffer_grid)\nVerified kernel ap_clk (hardware handoff): {mhz} MHz (clock ID {clock_id}, {clock})\nRouted WNS: {match[1]} ns; WHS: {match[3]} ns\nPendigits N=8192 K=8 D=16 iterations=1000\n1 warm-up + 10 timed hardware runs\n')
