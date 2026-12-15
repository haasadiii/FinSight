"""V4 tests: synthetic control cases explicitly separated from genuine integration."""
import base64, json, math, sqlite3, tempfile, threading, unittest, urllib.request, urllib.error, importlib.util
from pathlib import Path
from collections import Counter
from finsight.v4 import ROOT, DEFAULT, RunConfig, Assumptions, scenarios, stage_upload, extras, run, SafeLocalClient
from finsight.app import Application,serve
from finsight.pipeline import COMPANIES,read_csv
from finsight.sec import sha256
SOURCE=ROOT/'sources/sec'
HAS_SOURCES=all((SOURCE/k/f'CIK{v["cik"]}.json').is_file() for k in ('companyfacts','submissions') for v in COMPANIES.values())

def encode(x):return {'data':base64.b64encode(x if isinstance(x,bytes) else json.dumps(x).encode()).decode()}

class Controls(unittest.TestCase):
 def test_config(self):
  for args in ({'as_of':'bad'},{'years':0},{'years':True},{'policy':'guess'},{'tickers':('INVALID',)},{'tickers':('AAPL','AAPL')}):
   with self.subTest(args=args),self.assertRaises(ValueError):RunConfig(**args)
 def test_synthetic_scenario(self):
  x=scenarios(100,Assumptions(.1,.2,.3,.1,.2,20,.05))[1]
  self.assertAlmostEqual(x['revenue'],110);self.assertAlmostEqual(x['operating_income'],22);self.assertAlmostEqual(x['cash_proxy'],20);self.assertEqual(x['interest_expense'],1);self.assertEqual(x['classification'],'HYPOTHETICAL')
 def test_invalid_scenario(self):
  for a in ({'growth':float('nan')},{'interest_rate':1.1},{'debt':-1},{'capex_share':2}):
   with self.assertRaises(ValueError):Assumptions(**a)
  with self.assertRaises(ValueError):scenarios(None)
 def test_upload_malformed_and_duplicate(self):
  with tempfile.TemporaryDirectory() as d:
   for items in ([encode(b'{'),encode({})],[encode({'cik':1,'facts':{'us-gaap':{}}}),encode({})],[encode({'cik':320193,'facts':{'us-gaap':{}}})]*2,[encode({'cik':320193,'facts':{'us-gaap':{}}}),encode({'cik':789019,'filings':{'recent':{}}})]):
    with self.assertRaises((ValueError,KeyError)):stage_upload(items,Path(d)/'sources')
 def test_path_traversal_archive(self):
  with tempfile.TemporaryDirectory() as d:
   s=Path(d)/'submissions';s.mkdir();(s/'CIK0000320193.json').write_text(json.dumps({'cik':320193,'filings':{'recent':{},'files':[{'name':'../../escape.json'}]}}))
   with self.assertRaisesRegex(ValueError,'Unsafe archive name'):SafeLocalClient(d).submissions('0000320193','2026-12-14',5)
 def test_ratio_missing_and_conflict(self):
  ps=[dict(ticker='AAPL',period_start='2023-01-01',period_end='2023-12-31')];s=[dict(ticker='AAPL',period_end='2023-12-31',metric=m,value=v,fact_id=m) for m,v in [('revenue',100),('operating_cash_flow',30),('current_assets',15),('current_liabilities',0)]]
  rs,an=extras(ps,s,[dict(ticker='AAPL',period_end='2023-12-31',metric='operating_cash_flow',code='changed_comparative')]);ix={r['metric']:r for r in rs};self.assertIsNone(ix['ocf_margin']['value']);self.assertIsNone(ix['liquid_assets_proxy']['value']);self.assertEqual(ix['working_capital']['value'],15);self.assertEqual(an[0]['status'],'NOT_TESTED')
 def test_zero_denominator(self):
  ps=[dict(ticker='AAPL',period_start='2023-01-01',period_end='2023-12-31')];s=[dict(ticker='AAPL',period_end='2023-12-31',metric=m,value=v,fact_id=m) for m,v in [('revenue',0),('operating_cash_flow',30)]];rs,_=extras(ps,s,[]);self.assertIsNone(next(r['value'] for r in rs if r['metric']=='ocf_margin'))

@unittest.skipUnless(HAS_SOURCES,'Genuine SEC input bundle not present')
class GenuineV4(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.tmp=tempfile.TemporaryDirectory();cls.out=Path(cls.tmp.name)/'run';cls.meta=run(SOURCE,cls.out);cls.model=json.loads((cls.out/'demo.json').read_text())
 @classmethod
 def tearDownClass(cls):cls.tmp.cleanup()
 def test_v3_byte_reproduction(self):
  for name in ('periods.csv','raw_facts.csv','standardized_facts.csv','audit_results.csv','analytics.csv','transformation_log.csv','dq_issues.csv','coverage.csv','v2_v3_comparison.csv'):
   self.assertEqual(sha256((self.out/name).read_bytes()),json.loads((ROOT/'docs/v3_baseline_hashes.json').read_text())[name],name)
  self.assertEqual(self.meta['selected_count'],768);self.assertEqual(self.meta['test_counts'],{'PASS':244,'FLAG':43,'NOT_TESTED':88})
 def test_ratios_independent(self):
  m=next(x for x in self.model['advanced_ratios'] if x['ticker']=='MSFT' and x['period_end']=='2026-06-30' and x['metric']=='ocf_margin');self.assertAlmostEqual(m['value'],182935/331839);self.assertEqual(len(m['evidence_ids'].split(';')),2)
 def test_cutoff_and_original_policy(self):
  target=Path(self.tmp.name)/'earlier';meta=run(SOURCE,target,RunConfig('2025-12-31',1,'original',('AAPL',)));m=json.loads((target/'demo.json').read_text());self.assertEqual(m['periods'][0]['period_end'],'2025-09-27');self.assertTrue(all(x['filed']<='2025-12-31' for x in m['evidence']));self.assertTrue(all(x['filed']<='2025-12-31' for x in m['filings']));self.assertTrue(all(i in {r['fact_id'] for r in m['evidence']} for q in m['dq_issues'] for i in q['evidence_ids'].split(';') if i));self.assertTrue(all(x['accession']==m['periods'][0]['original_accession'] for x in m['evidence'] if x['fact_id'] in {s['fact_id'] for s in m['standardized_facts']}));self.assertEqual(meta['counts']['audit_results'],15)
 def test_actual_upload_pair(self):
  with tempfile.TemporaryDirectory() as d:
   paths=[SOURCE/k/'CIK0000320193.json' for k in ('submissions','companyfacts')];src=Path(d)/'stage';ticks=stage_upload([encode(x.read_bytes()) for x in paths],src);self.assertEqual(ticks,('AAPL',));self.assertEqual(sha256((src/'companyfacts/CIK0000320193.json').read_bytes()),sha256(paths[1].read_bytes()));m=run(src,Path(d)/'out',RunConfig(years=1,tickers=ticks));self.assertEqual(m['counts']['periods'],1)
 def test_sql_and_dashboard(self):
  with sqlite3.connect(self.out/'finsight.sqlite') as c:
   self.assertEqual(c.execute('pragma integrity_check').fetchone()[0],'ok');self.assertEqual(c.execute('pragma foreign_key_check').fetchall(),[]);self.assertEqual(c.execute('SELECT SUM(populated),SUM(expected) FROM v_coverage_by_period').fetchone(),(768,975));self.assertEqual(c.execute('SELECT count(*) FROM v_audit_flags').fetchone()[0],43);self.assertEqual(c.execute('SELECT count(*) FROM v_sql_reconciliation WHERE balance_residual=0').fetchone()[0],sum(q['procedure']=='BAL-01' and q['observed']==0 for q in self.model['audit_results']))
  html=(self.out/'dashboard.html').read_text();self.assertIn('Standalone offline demonstration',html);self.assertIn('"selected_count":768',html)
 def test_evidence_and_anomaly(self):
  ids={x['fact_id'] for x in self.model['evidence']};self.assertTrue(all(i in ids for k in ('advanced_ratios','anomaly_indicators','audit_results') for r in self.model[k] for i in r['evidence_ids'].split(';') if i));self.assertEqual(len(self.model['advanced_ratios']),250);self.assertEqual(Counter(x['status'] for x in self.model['anomaly_indicators']),{'NOT_TESTED':15,'WITHIN_SCREEN':9,'REVIEW':1})

class AppWorkflow(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.tmp=tempfile.TemporaryDirectory();cls.app=Application(cls.tmp.name);cls.server=serve(cls.app,0);cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start();cls.url=f'http://127.0.0.1:{cls.server.server_port}'
 @classmethod
 def tearDownClass(cls):cls.server.shutdown();cls.server.server_close();cls.thread.join();cls.tmp.cleanup()
 def post(self,path,data,token=True,extra=None):
  h={'Content-Type':'application/json'};h.update({'X-FinSight-Token':self.app.token} if token else {});h.update(extra or {});req=urllib.request.Request(self.url+path,json.dumps(data).encode(),headers=h);return json.load(urllib.request.urlopen(req,timeout=60))
 def test_http_and_scenario(self):
  self.assertIn(b'FinSight',urllib.request.urlopen(self.url).read());r=self.post('/api/scenario',dict(run='baseline',ticker='MSFT',period_end='2026-06-30',assumptions=dict(growth=.1,margin=.2,ocf_margin=.3,capex_share=.1,incremental_wc_share=.2,debt=0,interest_rate=0)));self.assertAlmostEqual(r['rows'][1]['revenue'],331839000000*1.1)
 def test_security_and_review(self):
  with self.assertRaises(urllib.error.HTTPError) as err:self.post('/api/scenario',{},False)
  self.assertEqual(err.exception.code,403)
  with self.assertRaises(urllib.error.HTTPError) as err:self.post('/api/scenario',{},True,{'Origin':'https://evil.example'})
  self.assertEqual(err.exception.code,403)
  with self.assertRaises(ValueError):self.app.directory('../../secret')
  row=dict(run='baseline',ticker='MSFT',period_end='2026-06-30',procedure='CFS-01',reviewer='Test reviewer',status='IN_REVIEW',notes="Test only: '); DROP TABLE reviews;--",resolution='',attachment={'name':'test.txt','data':base64.b64encode(b'test evidence').decode()});r=self.post('/api/review',row);x=r['reviews'][-1];self.assertEqual(x['notes'],row['notes']);self.assertEqual(urllib.request.urlopen(self.url+'/api/attachment?id='+x['id']).read(),b'test evidence');self.assertEqual(x['attachment']['sha256'],sha256(b'test evidence'))
  row.update(status='RESOLVED',resolution='');
  with self.assertRaises(urllib.error.HTTPError):self.post('/api/review',row)
 @unittest.skipUnless(HAS_SOURCES,'Genuine SEC input bundle not present')
 def test_http_ingestion(self):
  r=self.post('/api/run',dict(mode='original',as_of='2026-12-14',years=1,policy='latest',tickers=['MSFT'],files=[]));self.assertEqual(len(r['model']['periods']),1);self.assertEqual(r['model']['meta']['counts']['audit_results'],15);self.assertTrue(any(x['run']==r['run'] for x in r['runs']));saved=json.load(urllib.request.urlopen(self.url+'/api/model?run='+r['run']));self.assertEqual(saved['model']['meta']['selected_count'],r['model']['meta']['selected_count'])

 def test_baseline_workbook_download(self):
  x=self.post('/api/workbook',{'run':'baseline'});response=urllib.request.urlopen(self.url+x['url']);self.assertEqual(response.headers['Content-Type'],'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet');self.assertEqual(response.read(4),b'PK\x03\x04')
 @unittest.skipUnless(importlib.util.find_spec('reportlab'),'Optional ReportLab unavailable')
 def test_generated_issuer_pdf(self):
  x=self.post('/api/report',{'run':'baseline','ticker':'MSFT','period_end':'2026-06-30'});response=urllib.request.urlopen(self.url+x['url']);self.assertEqual(response.headers['Content-Type'],'application/pdf');self.assertEqual(response.read(4),b'%PDF')
