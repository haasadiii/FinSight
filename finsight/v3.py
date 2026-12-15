"""V3 local SEC Companyfacts pipeline. Financial values are never sourced from V2."""
import argparse, csv, json, sqlite3, sys
from pathlib import Path
from collections import Counter
from decimal import Decimal
from . import pipeline as p, analytics as a
from .v2 import LocalClient, acquire_local
from .v2_analytics import extend
from .storage import write_csv,write_db
from .sec import API,sha256,utc_now
from .report import dashboard,summary

class VerifiedLocalClient(LocalClient):
    def submissions(self,cik,as_of,years):
        payload,_=self.json(f'{API}/submissions/CIK{cik}.json')
        if int(payload['cik'])!=int(cik):raise ValueError('Submissions CIK mismatch')
        fields=('accessionNumber','form','filingDate','reportDate','primaryDocument')
        def records(block):
            if len({len(block[k]) for k in fields})!=1:raise ValueError('Misaligned submission arrays')
            return [dict(zip(fields,row),metadata_basis='uploaded_submissions_json') for row in zip(*(block[k] for k in fields))]
        entries=records(payload['filings']['recent']); seen={r['accessionNumber'] for r in entries}
        # Prefer actual archive JSON if supplied; otherwise use individually verified SEC index records.
        for archive in payload['filings'].get('files',[]):
            name=archive['name']
            if (self.source/'submissions'/name).is_file():
                page,_=self.json(f'{API}/submissions/{name}');entries.extend(r for r in records(page) if r['accessionNumber'] not in seen);seen={r['accessionNumber'] for r in entries}
        for r in p.read_csv(p.DATA/'verified_filing_indexes_v3.csv'):
            if int(r['cik'])==int(cik) and r['accessionNumber'] not in seen:
                entries.append(r);seen.add(r['accessionNumber'])
        self.entries=getattr(self,'entries',{});self.entries[cik]=entries
        return entries

def compare(selected,raw,log):
    baseline=p.read_csv(p.ROOT/'outputs/v2/standardized_facts.csv'); braw={r['fact_id']:r for r in p.read_csv(p.ROOT/'outputs/v2/raw_facts.csv')}; ix={r['fact_id']:r for r in raw}; b={(r['ticker'],r['period_end'],r['metric']):r for r in baseline}; valid={r['fact_id'] for r in log if r['action'] in ('select','not_selected','duplicate')}; groups={}
    for r in raw:
        if r['fact_id'] in valid:groups.setdefault((r['ticker'],r['period_end'],r['metric']),[]).append(r)
    results=[]
    for s in selected:
        key=s['ticker'],s['period_end'],s['metric'];old=b.get(key,{});v2=Decimal(old['value']) if old.get('value') else None;v3=Decimal(s['value']) if s['value'] is not None else None;f=ix.get(s['fact_id'],{});o=braw.get(old.get('fact_id'),{});candidates=groups.get(key,[]);matches=[r for r in candidates if v2 is not None and Decimal(r['normalized_value'])==v2];same=[r for r in matches if r['accession']==o.get('accession')]
        status='NEW_METRIC' if key not in b else 'MATCH' if v2 is not None and v2==v3 else 'NEW_XBRL' if v2 is None and v3 is not None else 'V2_ONLY' if v2 is not None and v3 is None else 'BOTH_MISSING' if v2 is None else 'DIFFERENT'
        reason={'NEW_METRIC':'Additional distinct-scope taxonomy metric; no V2 comparison', 'MATCH':'Exact normalized value agreement','NEW_XBRL':'Previously missing; eligible reported fact','BOTH_MISSING':'Neither source selected a value','V2_ONLY':'No unambiguous mapped XBRL selection','DIFFERENT':'Different normalized values; review accounting scope or transcription'}[status]
        if status in ('DIFFERENT','V2_ONLY'):
            if same:reason='V2 value supported by eligible fact in supplying filing; selection/scope difference'
            elif matches:reason='V2 value supported by another eligible filing; comparative/scope difference'
            elif candidates:reason+='; eligible alternatives exist but none equal V2'
            else:reason+='; no eligible mapped fact'
        # Identify equal values under explicitly different scope; never coerce them into the old metric.
        related={'capex':['productive_asset_purchases'],'ppe_net':['ppe_including_finance_leases'],'long_term_debt_noncurrent':['debt_and_finance_leases_noncurrent'],'fx_cash':['fx_restricted'],'change_cash':['change_restricted']}
        alt=[r for m in related.get(key[2],[]) for r in groups.get((key[0],key[1],m),[]) if v2 is not None and Decimal(r['normalized_value'])==v2]
        if status in ('DIFFERENT','V2_ONLY') and alt:reason+='; equal value under distinct-scope concept '+', '.join(sorted({r['concept'] for r in alt}))+' (not silently remapped)'
        results.append(dict(ticker=key[0],period_end=key[1],metric=key[2],unit=s['unit'],v2_value=str(v2) if v2 is not None else '',v3_value=str(v3) if v3 is not None else '',delta=str(v3-v2) if v2 is not None and v3 is not None else '',status=status,investigation=reason,v2_fact_id=old.get('fact_id',''),v2_accession=o.get('accession',''),v2_label=o.get('reported_label',''),v2_url=o.get('filing_url',''),v3_fact_id=s['fact_id'],v3_accession=f.get('accession',''),v3_concept=f.get('concept',''),v3_url=f.get('filing_url',''),matching_candidate_ids=';'.join(r['fact_id'] for r in matches),eligible_candidate_count=len(candidates),distinct_scope_candidate_ids=';'.join(r['fact_id'] for r in alt)))
    return results

def run(source,out,as_of='2026-12-14',policy='latest'):
    out=Path(out);assert not out.exists(),f'Output already exists: {out}'
    saved=p.MAPPING.copy();p.MAPPING.clear();p.MAPPING.update(p.read_json('taxonomy_v3.json'))
    try:
        c=VerifiedLocalClient(source);pp,ff,rr=acquire_local(c,as_of,5,list(p.COMPANIES))
        baseline_periods={(x['ticker'],x['period_start'],x['period_end']) for x in p.read_csv(p.ROOT/'outputs/v2/periods.csv')}
        actual_periods={(x['ticker'],x['period_start'],x['period_end']) for x in pp}
        if actual_periods!=baseline_periods:raise ValueError('V3 comparison requires the exact V2 fiscal periods; use 2026-12-14 cutoff.')
        for f in ff:
            cik=p.COMPANIES[f['ticker']]['cik']; e=next(x for x in c.entries[cik] if x['accessionNumber']==f['accession']);f['source_type']=e['metadata_basis'];f['metadata_url']=e.get('metadata_url',f'{API}/submissions/CIK{cik}.json')
        # Keep raw observations with source bytes hash and exact JSON pointer; no date of download invented.
        for r in rr:r['source_sha256']=c.manifest[r['source_url']]['sha256']
        selected,log,issues=p.select_facts(pp,rr,as_of,policy,strict_aliases=True)
        analytics,tests=a.analyze(pp,selected,issues);extend(analytics,tests,selected,rr,issues)
        # Audit checks use conservative reported metrics; separate scope extensions are not substituted.
        for q in tests:
            if q['procedure']=='CFS-01':q['rationale']+=' Restricted cash change includes FX; broad FX tag may include disposal groups. Same accession required.'
        comp=compare(selected,rr,log)
        tables=dict(companies=[dict(ticker=t,**x) for t,x in p.COMPANIES.items()],periods=pp,filings=ff,raw_facts=rr,standardized_facts=selected,transformation_log=log,dq_issues=issues,analytics=analytics,audit_results=tests,coverage=a.coverage(selected),v2_v3_comparison=comp)
        meta=dict(version='3.0.0',as_of=as_of,mode='local',policy=policy,years=5,run_utc=utc_now(),tickers=list(p.COMPANIES),counts={k:len(v) for k,v in tables.items()},selected_count=sum(x['value'] is not None for x in selected),legacy_selected=sum(x['value'] is not None and x['metric'] in saved for x in selected),legacy_expected=25*len(saved),test_counts=dict(Counter(x['status'] for x in tests)),comparison_counts=dict(Counter(x['status'] for x in comp)),sec_cache_manifest=c.manifest,baseline_sha256={k:sha256((p.ROOT/'outputs/v2'/k).read_bytes()) for k in ('standardized_facts.csv','raw_facts.csv','periods.csv','run_manifest.json')},input_sha256={x.name:sha256(x.read_bytes()) for x in sorted(p.DATA.iterdir()) if x.is_file()})
        out.mkdir(parents=True)
        for k,rows in tables.items():write_csv(out/(k+'.csv'),rows)
        write_db(out/'finsight.sqlite',tables,meta);dashboard(out/'dashboard.html',tables,meta);
        # Offline discrepancy explorer, appended without external scripts.
        import html
        dash=out/'dashboard.html';page=dash.read_text(); cmp=[x for x in comp if x['status'] in ('DIFFERENT','V2_ONLY','NEW_XBRL')]; heads=['ticker','period_end','metric','v2_value','v3_value','status','investigation']; block='<section><h2>V2 to V3 evidence reconciliation</h2><p>Separate original evidence retained. See comparison CSV for candidate IDs.</p><div class=scroll><table><thead><tr>'+''.join('<th>'+html.escape(k)+'</th>' for k in heads)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+html.escape(str(x[k]))+'</td>' for k in heads)+'</tr>' for x in cmp)+'</tbody></table></div></section>';dash.write_text(page.replace('<h1>FinSight</h1>','<h1>FinSight 3.0</h1>').replace('<footer>',block+'<footer>'));summary(out/'audit_summary.md',tables,meta)
        meta['output_sha256']={x.name:sha256(x.read_bytes()) for x in out.iterdir() if x.is_file()};(out/'run_manifest.json').write_text(json.dumps(meta,indent=2,sort_keys=True));print(json.dumps({k:meta[k] for k in ('counts','selected_count','test_counts','comparison_counts')},indent=2));return meta
    finally:p.MAPPING.clear();p.MAPPING.update(saved)

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--mode',choices=['local'],default='local');ap.add_argument('--source',default='sources/sec');ap.add_argument('--out',default='outputs/v3_rebuilt');ap.add_argument('--as-of',default='2026-12-14');ap.add_argument('--policy',choices=['latest','original'],default='latest');args=ap.parse_args();run(args.source,args.out,args.as_of,args.policy)
if __name__=='__main__':main()
