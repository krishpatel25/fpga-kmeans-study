# Adapted from board_eight_20261127_v1/verify_clock.py for ddr_read_bench.
import re, sys
import xml.etree.ElementTree as ET
from pathlib import Path
work, bundle, clock_id, mhz = sys.argv[1:]
work, evidence = Path(work), Path(bundle) / 'evidence'
info = (evidence / 'xclbin.info').read_text()
assert re.search(r'--clock.id\s+' + clock_id + r':ddr_read_bench_1\b', info), 'link clock id missing'
clock = 'clk_wiz_0_clk_out' + str(int(clock_id) + 1)
handoff, = (work / '_x/link/vivado/vpl/prj').glob('*.gen/sources_1/bd/*/hw_handoff/*.hwh')
ports = [p for m in ET.parse(handoff).iter('MODULE') if m.get('INSTANCE') == 'ddr_read_bench_1'
         for p in m.findall('./PORTS/PORT') if p.get('NAME') == 'ap_clk']
assert len(ports) == 1 and int(ports[0].get('CLKFREQUENCY')) == int(mhz) * 1000000, 'kernel clock frequency mismatch'
assert ports[0].get('SIGNAME') == clock, 'kernel clock net mismatch'
(evidence / 'kernel_clock_pin.txt').write_text(str(ports[0].attrib) + '\n')
report = next(evidence.glob('*timing_summary_routed.rpt')).read_text()
assert 'All user specified timing constraints are met.' in report, 'routed timing not met'
m = re.search(r'^\s*(-?\d+\.\d+)\s+(\d+\.\d+)\s+0\s+\d+\s+(-?\d+\.\d+)\s+(\d+\.\d+)\s+0\s+\d+', report, re.M)
assert m and float(m[1]) >= 0 and float(m[3]) >= 0, 'negative slack'
(evidence / 'timing_line.txt').write_text(f'Verified kernel ap_clk (hardware handoff): {mhz} MHz (clock ID {clock_id}, {clock})\nRouted WNS: {m[1]} ns; WHS: {m[3]} ns\n')
print('clock and timing verified:', mhz, 'MHz', clock, 'WNS', m[1], 'WHS', m[3])
