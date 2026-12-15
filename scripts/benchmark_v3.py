"""Measure fresh V2 snapshot vs V3 local processes; not equivalent workloads."""
import sys,time,tempfile,statistics,json,platform,subprocess
from pathlib import Path
result={}
with tempfile.TemporaryDirectory() as d:
 for name,module,mode in [('v2','finsight.v2','snapshot'),('v3','finsight.v3','local')]:
  times=[];size=0
  for i in range(3):
   o=Path(d)/f'{name}{i}';t=time.perf_counter();subprocess.run([sys.executable,'-m',module,'--mode',mode,'--out',str(o)],stdout=subprocess.DEVNULL,check=True);times.append(time.perf_counter()-t);size=sum(p.stat().st_size for p in o.iterdir())
  result[name]=dict(seconds=times,median_seconds=statistics.median(times),min_seconds=min(times),max_seconds=max(times),output_bytes=size)
report=dict(method='Three fresh processes per version; V2 manual snapshot vs V3 uploaded XBRL local processing; unequal workload; includes CSV, SQLite, dashboard; excludes network and document generation',platform=platform.platform(),python=sys.version,results=result);Path('docs/benchmark_v3.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
