"""Generate independent comparison registers and verify packaged output integrity."""
import csv,json,hashlib,sqlite3,zipfile,collections,sys,re,subprocess
from pathlib import Path
from decimal import Decimal
from xml.etree import ElementTree as ET
from finsight.storage import write_csv
from finsight.pipeline import read_csv
from finsight.sec import sha256
root=Path(__file__).resolve().parents[1];out=root/'outputs/v3';doc=root/'docs';raw={r['fact_id']:r for r in read_csv(out/'raw_facts.csv')};cells=read_csv(out/'standardized_facts.csv');comp=read_csv(out/'v2_v3_comparison.csv');periods={(x['ticker'],x['fiscal_year']):x['period_end'] for x in read_csv(out/'periods.csv')};ci={(r['ticker'],r['period_end'],r['metric']):r for r in comp};log=read_csv(out/'transformation_log.csv');valid={r['fact_id'] for r in log if r['action'] in ('select','not_selected','duplicate')};g=collections.defaultdict(list)
for i in valid:
 r=raw[i];g[r['ticker'],r['period_end'],r['metric']].append(r)
# Reconcile the 92 historical source checks against the genuine XBRL values in the exact supplying accession.
checks=[]
for r in read_csv(root/'data/source_verification.csv'):
 key=(r['ticker'],periods[r['ticker'],r['fiscal_year']],r['metric']);c=ci[key];expected=Decimal(r['normalized_expected']);candidates=[x for x in g[key] if x['accession']==r['accession'] and Decimal(x['normalized_value'])==expected];selected_match=bool(c['v3_value']) and Decimal(c['v3_value'])==expected
 checks.append(dict(**r,period_end=key[1],v3_selected_value=c['v3_value'],selected_match=selected_match,same_filing_xbrl_match=bool(candidates),same_filing_fact_ids=';'.join(sorted(x['fact_id'] for x in candidates)),v3_fact_id=c['v3_fact_id'],comparison_status=c['status']))
write_csv(doc/'v3_source_verification.csv',checks)
audit1={(r['ticker'],r['period_end'],r['procedure']):r for r in read_csv(root/'outputs/v2/audit_results.csv')};audit2=read_csv(out/'audit_results.csv');ac=[]
for r in audit2:
 o=audit1[r['ticker'],r['period_end'],r['procedure']];ac.append(dict(ticker=r['ticker'],period_end=r['period_end'],procedure=r['procedure'],v2_status=o['status'],v3_status=r['status'],v2_observed=o['observed'],v3_observed=r['observed'],v2_evidence=o['evidence_ids'],v3_evidence=r['evidence_ids'],v3_rationale=r['rationale']))
write_csv(doc/'v2_v3_audit_comparison.csv',ac)
meta=json.loads((out/'run_manifest.json').read_text());assert all(sha256((out/k).read_bytes())==v for k,v in meta['output_sha256'].items())
# XLSX package integrity and cached formula errors, using standard library XML inspection, not editing.
with zipfile.ZipFile(root/'deliverables/FinSight_V3_Workpapers.xlsx') as z:
 assert z.testzip() is None; ns={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'};formulas=0;errors=[]
 for name in z.namelist():
  if re.fullmatch(r'xl/worksheets/sheet\d+\.xml',name):
   x=ET.fromstring(z.read(name));formulas+=len(x.findall('.//m:f',ns));errors.extend((name,c.attrib.get('r')) for c in x.findall('.//m:c',ns) if c.attrib.get('t')=='e')
 assert not errors,errors
# Verify JS parses; no browser rendering claim.
page=(out/'dashboard.html').read_text();scripts=re.findall(r'<script>(.*?)</script>',page,re.S);assert scripts
import tempfile
with tempfile.TemporaryDirectory() as d:
 js=Path(d)/'dashboard.js';js.write_text('\n'.join(scripts));subprocess.run(['node','--check',str(js)],check=True)
# Power BI relationship integrity (no M/DAX execution).
pb=root/'powerbi_v3/datasets';evidence={r['fact_id'] for r in read_csv(pb/'Evidence.csv')};bridge=read_csv(pb/'AuditEvidence.csv');assert all(r['fact_id'] in evidence for r in bridge);per={r['period_key'] for r in read_csv(pb/'Periods.csv')};assert len(per)==25;assert all(r['period_key'] in per for n in ('Audit','Facts','Analytics','Reconciliation','AuditEvidence') for r in read_csv(pb/(n+'.csv')))
report=dict(prior_source_checks=len(checks),prior_source_selected_matches=sum(r['selected_match'] for r in checks),prior_source_same_filing_matches=sum(r['same_filing_xbrl_match'] for r in checks),audit_status_transitions=dict(collections.Counter(r['v2_status']+' -> '+r['v3_status'] for r in ac)),workbook_formula_count=formulas,workbook_error_cells=len(errors),output_manifest_verified=True,js_syntax_checked=True,powerbi_csv_keys_checked=True,powerbi_desktop_executed=False)
(doc/'release_validation_v3.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
