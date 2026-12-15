"""V2 runner. V1 CLI remains available unchanged for reproducibility."""
import argparse, csv, json, os, sys, tempfile
from collections import Counter
from pathlib import Path
from datetime import date
from . import pipeline as p
from . import analytics as a
from .sec import SecClient, API, sha256, utc_now
from .storage import write_csv,write_db
from .report import dashboard,summary
from .v2_analytics import extend

EXTRA = {
 'fx_cash':'EffectOfExchangeRateOnCashAndCashEquivalents',
 'change_cash':'CashAndCashEquivalentsPeriodIncreaseDecrease',
 'fx_restricted':'EffectOfExchangeRateOnCashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents',
 'change_restricted':'CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalentsPeriodIncreaseDecrease',
}
class LocalClient(SecClient):
    """Import unmodified SEC JSON. Hash bytes; do not claim independent authenticity."""
    def __init__(self, source):
        self.source=Path(source); self.manifest={}
        hashes=self.source/'sha256.json'
        self.expected=json.loads(hashes.read_text()) if hashes.exists() else {}
    def json(self,url):
        name=url.rsplit('/',1)[-1]; path=self.source/('companyfacts' if '/companyfacts/' in url else 'submissions')/name
        if not path.is_file(): raise ValueError(f'Missing local source: {path}; download {url}')
        data=path.read_bytes(); digest=sha256(data)
        if self.expected and self.expected.get(str(path.relative_to(self.source)))!=digest: raise ValueError(f'Local hash mismatch/missing: {path}')
        payload=json.loads(data)
        meta=dict(url=url,sha256=digest,bytes=len(data),extracted_at='',imported_at=utc_now(),file=str(path.relative_to(self.source)),transport='user_supplied_json',expected_hash_verified=bool(self.expected))
        self.manifest[url]=meta; return payload,meta

def acquire_local(client,as_of,years,tickers):
    periods=[]; filings=[]; facts=[]
    for t in tickers:
        cik=p.COMPANIES[t]['cik']; entries=client.submissions(cik,as_of,years)
        pp=p.make_periods(t,entries,as_of,years); periods.extend(pp)
        metadata={r['accessionNumber']:r for r in entries}
        for f in sorted(metadata.values(),key=lambda x:x['accessionNumber']):
            if f['form'] not in ('10-K','10-K/A') or f['filingDate']>as_of: continue
            filings.append(dict(ticker=t,source_fy=int(f['reportDate'][:4]) if f['reportDate'] else None,report_date=f['reportDate'],filed=f['filingDate'],accession=f['accessionNumber'],form=f['form'],filing_url=client.filing_url(cik,f['accessionNumber'],f['primaryDocument']),index_url=client.filing_url(cik,f['accessionNumber']),extracted_date='',source_type='local_submissions_metadata_only',sha256='',cached_file=''))
        payload,meta=client.json(f'{API}/api/xbrl/companyfacts/CIK{cik}.json')
        facts.extend(p.extract_companyfacts(t,payload,metadata,meta))
    return periods,filings,facts

def snapshot():
    pp,ff,rr=p.load_snapshot(); evidence={(f['ticker'],f['accession']):f for f in ff}
    for i,r in enumerate(p.read_csv(p.DATA/'snapshot_v2_additions.csv'),start=len(rr)):
        f=evidence[r['ticker'],r['accession']]
        if any(f[x]!=r[y] for x,y in [('filed','filed'),('report_date','source_report_date'),('filing_url','source_url'),('form','form')]): raise ValueError('Supplemental source mismatch')
        rr.append(p.raw_record(ticker=r['ticker'],metric=r['metric'],taxonomy='manual_10k',concept=r['metric'],reported_label=r['reported_label'],period_start=r['period_start'],period_end=r['period_end'],reported_value=r['reported_value'],reported_unit=r['reported_unit'],unit=r['unit'],scale=int(r['scale']),sign_multiplier=int(r['sign_multiplier']),accession=r['accession'],filed=r['filed'],form=r['form'],source_report_date=r['source_report_date'],source_url=r['source_url'],filing_url=r['source_url'],source_location=r['source_location'],extracted_at=r['extracted_date'],source_type=r['source_type'],raw_json=json.dumps(r,sort_keys=True),source_ordinal=i,metadata_verified=True))
    return pp,ff,rr

def run(args):
    date.fromisoformat(args.as_of); out=Path(args.out).resolve()
    if out.exists(): raise ValueError(f'Output exists: {out}')
    tickers=args.tickers or list(p.COMPANIES)
    if len(set(tickers))!=len(tickers): raise ValueError('Duplicate ticker')
    mapping=json.loads((p.DATA/'taxonomy_v2.json').read_text()); saved=p.MAPPING.copy(); p.MAPPING.clear();p.MAPPING.update(mapping)
    try:
        manifest={}
        if args.mode=='snapshot':
            if args.as_of!='2026-12-14' or args.years!=5: raise ValueError('Snapshot fixed at 2026-12-14 and five years')
            pp,ff,rr=snapshot(); pp=[x for x in pp if x['ticker'] in tickers]; ff=[x for x in ff if x['ticker'] in tickers]; rr=[x for x in rr if x['ticker'] in tickers]
        else:
            if args.mode=='local':
                c=LocalClient(args.source); pp,ff,rr=acquire_local(c,args.as_of,args.years,tickers)
            else:
                c=SecClient(Path(args.cache),os.environ.get('SEC_USER_AGENT',''),offline=args.mode=='cache'); pp,ff,rr=p.acquire_live(c,args.as_of,args.years,tickers)
            manifest=c.manifest
        selected,log,issues=p.select_facts(pp,rr,args.as_of,args.policy,strict_aliases=True)
        analytics,tests=a.analyze(pp,selected,issues)
        extend(analytics,tests,selected,rr,issues)
        tables=dict(companies=[dict(ticker=t,**p.COMPANIES[t]) for t in tickers],periods=pp,filings=ff,raw_facts=rr,standardized_facts=selected,transformation_log=log,dq_issues=issues,analytics=analytics,audit_results=tests,coverage=a.coverage(selected))
        base=[x for x in selected if x['metric'] in saved]
        meta=dict(version='2.0.0',as_of=args.as_of,mode=args.mode,policy=args.policy,years=args.years,run_utc=utc_now(),tickers=tickers,counts={k:len(v) for k,v in tables.items()},selected_count=sum(x['value'] is not None for x in selected),legacy_selected=sum(x['value'] is not None for x in base),legacy_expected=len(base),test_counts=dict(Counter(x['status'] for x in tests)),input_sha256={x.name:sha256(x.read_bytes()) for x in sorted(p.DATA.iterdir()) if x.is_file()},sec_cache_manifest=manifest)
        out.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
            work=Path(tmp)/'run';work.mkdir()
            for k,rows in tables.items():write_csv(work/(k+'.csv'),rows)
            write_db(work/'finsight.sqlite',tables,meta);dashboard(work/'dashboard.html',tables,meta);summary(work/'audit_summary.md',tables,meta)
            meta['output_sha256']={x.name:sha256(x.read_bytes()) for x in work.iterdir() if x.is_file()};(work/'run_manifest.json').write_text(json.dumps(meta,indent=2,sort_keys=True));work.rename(out)
        print(json.dumps({k:meta[k] for k in ('mode','counts','legacy_selected','legacy_expected','selected_count','test_counts')},indent=2)); return meta
    finally:p.MAPPING.clear();p.MAPPING.update(saved)

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--mode',choices=['snapshot','local','live','cache'],default='snapshot');ap.add_argument('--out',default='outputs/v2_rebuilt');ap.add_argument('--source',default='sources/sec');ap.add_argument('--cache',default='cache/sec');ap.add_argument('--as-of',default='2026-12-14');ap.add_argument('--years',type=int,choices=range(1,11),default=5);ap.add_argument('--tickers',nargs='+',choices=list(p.COMPANIES));ap.add_argument('--policy',choices=['latest','original'],default='latest')
    try:run(ap.parse_args())
    except (ValueError,RuntimeError,OSError,KeyError,TypeError) as e: print(f'FinSight V2 stopped: {e}',file=sys.stderr);return 1
    return 0
if __name__=='__main__':sys.exit(main())
