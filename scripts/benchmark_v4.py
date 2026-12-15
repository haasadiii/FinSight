"""Measure fresh subprocess wall time, alternating V3 and V4, no network."""
import argparse,json,platform,statistics,subprocess,sys,tempfile,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser();p.add_argument('--runs',type=int,default=3);p.add_argument('--output',default='docs/benchmark_v4.json');a=p.parse_args();samples={'V3':[],'V4':[]}
 if not 1<=a.runs<=20:raise ValueError('Runs must be 1..20')
 with tempfile.TemporaryDirectory() as d:
  for i in range(a.runs):
   for name,module in [('V3','finsight.v3'),('V4','finsight.v4')]:
    out=Path(d)/f'{name}_{i}';start=time.perf_counter();r=subprocess.run([sys.executable,'-m',module,'--out',str(out)],cwd=ROOT,capture_output=True,timeout=90);elapsed=time.perf_counter()-start
    if r.returncode:raise RuntimeError(r.stderr.decode()[-1500:])
    m=json.loads((out/'run_manifest.json').read_text());assert m['selected_count']==768 and m['test_counts']=={'PASS':244,'NOT_TESTED':88,'FLAG':43};samples[name].append(elapsed)
 result={'scope':'Fresh subprocess, local SEC bytes through CSV/SQLite/dashboard/manifest, excludes acquisition, workbook/PDF creation and browser startup. V4 includes extra ratios, compact data and normalized evidence bridges. Filesystem caches not cleared.','python':platform.python_version(),'platform':platform.platform(),'runs_each':a.runs,'samples_seconds':samples,'summary':{k:{'min':min(v),'median':statistics.median(v),'max':max(v)} for k,v in samples.items()}}
 Path(a.output).write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
if __name__=='__main__':main()
