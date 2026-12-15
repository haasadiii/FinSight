"""Measure fresh output runs, not network throughput. Run from repository root."""
import json,platform,statistics,subprocess,sys,tempfile,time
from pathlib import Path

def main():
 results={}
 with tempfile.TemporaryDirectory() as d:
  for name,module in [('v1','finsight'),('v2','finsight.v2')]:
   durations=[]; sizes=[]
   for i in range(7):
    out=Path(d)/f'{name}{i}';start=time.perf_counter();subprocess.run([sys.executable,'-m',module,'--mode','snapshot','--out',str(out)],check=True,stdout=subprocess.DEVNULL);durations.append(time.perf_counter()-start);sizes.append(sum(x.stat().st_size for x in out.iterdir()))
   results[name]={'seconds':durations,'median_seconds':statistics.median(durations),'min_seconds':min(durations),'max_seconds':max(durations),'output_bytes':sizes[-1]}
 result={'method':'7 fresh subprocess runs per version, including import, CSV, SQLite, dashboard, manifest; warm OS cache; no network, Excel or PDF','python':sys.version,'platform':platform.platform(),'results':results}
 Path('docs/benchmark.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
if __name__=='__main__':main()
