"""V4 application service. V1–V3 calculation modules remain unchanged."""
from __future__ import annotations
import argparse, base64, csv, json, math, re, sqlite3, time
from collections import Counter, defaultdict
from contextlib import closing
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from statistics import median
from . import pipeline as p, analytics as a
from .v3 import VerifiedLocalClient, compare
from .v2 import acquire_local
from .v2_analytics import extend
from .sec import SecClient, API, sha256, utc_now
from .storage import write_csv, write_db

ROOT=p.ROOT; CUTOFF='2026-12-14'; DEFAULT=ROOT/'outputs/v4'; MAPPING=p.read_json('taxonomy_v3.json')
MAX_FILE=12*1024*1024; MAX_UPLOAD=40*1024*1024
CHANGED={'changed_comparative','changed_alias_comparative','ambiguous_latest_fact'}
@dataclass(frozen=True)
class RunConfig:
    as_of: str=CUTOFF
    years: int=5
    policy: str='latest'
    tickers: tuple[str,...]=tuple(p.COMPANIES)
    def __post_init__(self):
        if date.fromisoformat(self.as_of).isoformat()!=self.as_of: raise ValueError('Use YYYY-MM-DD cutoff')
        if self.policy not in ('latest','original') or type(self.years) is not int or not 1<=self.years<=5: raise ValueError('Invalid policy or years (1–5)')
        if not self.tickers or len(set(self.tickers))!=len(self.tickers) or any(t not in p.COMPANIES for t in self.tickers): raise ValueError('Unsupported or duplicate ticker')

class SafeLocalClient(VerifiedLocalClient):
    def submissions(self,cik,as_of,years):
        payload,_=self.json(f'{API}/submissions/CIK{cik}.json')
        for entry in payload['filings'].get('files',[]):
            if not re.fullmatch(r'CIK'+cik+r'-submissions-\d+\.json',entry['name']): raise ValueError('Unsafe archive name')
        entries=super().submissions(cik,as_of,years)
        seen={}
        for r in entries:
            if r['form'] not in ('10-K','10-K/A'):continue
            key=r['accessionNumber'];fields=tuple(r[k] for k in ('form','filingDate','reportDate','primaryDocument'))
            if key in seen and seen[key]!=fields:raise ValueError('Conflicting annual filing metadata for accession '+key)
            seen[key]=fields
            if not re.fullmatch(r'\d{10}-\d{2}-\d{6}',key):raise ValueError('Invalid annual accession')
            if r['reportDate']:date.fromisoformat(r['reportDate'])
            date.fromisoformat(r['filingDate'])
        return entries

def stage_upload(files, dest):
    """Classify by structure and CIK, ignore original paths, preserve exact bytes."""
    dest=Path(dest); expected={int(c['cik']):t for t,c in p.COMPANIES.items()}; seen={}; total=0
    if not isinstance(files,list) or not 2<=len(files)<=10: raise ValueError('Upload 2–10 main JSON files (complete issuer pairs).')
    for item in files:
        data=base64.b64decode(item['data'],validate=True); total+=len(data)
        if len(data)>MAX_FILE or total>MAX_UPLOAD: raise ValueError('Upload size limit exceeded')
        obj=json.loads(data)
        if not isinstance(obj,dict): raise ValueError('Expected JSON object')
        cik=int(obj['cik']); t=expected.get(cik)
        if t is None: raise ValueError('Unsupported CIK')
        if isinstance(obj.get('facts'),dict) and isinstance(obj['facts'].get('us-gaap'),dict): kind='companyfacts'
        elif isinstance(obj.get('filings'),dict) and isinstance(obj['filings'].get('recent'),dict): kind='submissions'
        else: raise ValueError('Unrecognized SEC JSON schema')
        key=f'{kind}/CIK{cik:010d}.json'
        if key in seen: raise ValueError('Duplicate issuer/file type')
        seen[key]=(t,kind,data)
    groups=defaultdict(set)
    for t,k,_ in seen.values(): groups[t].add(k)
    if any(v!={'companyfacts','submissions'} for v in groups.values()): raise ValueError('Every issuer needs both JSON types')
    dest.mkdir(parents=True,exist_ok=False)
    hashes={}
    for key,(_,_,data) in seen.items():
        f=dest/key;f.parent.mkdir(exist_ok=True);f.write_bytes(data);hashes[key]=sha256(data)
    (dest/'sha256.json').write_text(json.dumps(hashes,indent=2));return tuple(t for t in p.COMPANIES if t in groups)

def refresh_sources(dest,cache,config,user_agent):
    """Sequential SEC retrieval using existing fair-access/cache client. No fallback."""
    dest=Path(dest);dest.mkdir(parents=True,exist_ok=False);client=SecClient(Path(cache),user_agent)
    hashes={}; provenance={}
    def capture(url,folder):
        data,meta=client.get(url,'.json'); name=url.rsplit('/',1)[-1]; path=dest/folder/name;path.parent.mkdir(exist_ok=True);path.write_bytes(data);key=f'{folder}/{name}';hashes[key]=sha256(data);provenance[key]=meta;return json.loads(data)
    for t in config.tickers:
        cik=p.COMPANIES[t]['cik']; obj=capture(f'{API}/submissions/CIK{cik}.json','submissions')
        if int(obj['cik'])!=int(cik): raise ValueError('Submissions CIK mismatch')
        capture(f'{API}/api/xbrl/companyfacts/CIK{cik}.json','companyfacts')
        # Existing SEC client retrieves history pages until enough annual periods exist.
        client.submissions(cik,config.as_of,config.years)
        for url in list(client.manifest):
            if re.fullmatch(rf'{API}/submissions/CIK{cik}-submissions-\d+\.json',url): capture(url,'submissions')
    (dest/'sha256.json').write_text(json.dumps(hashes,indent=2));(dest/'acquisition_manifest.json').write_text(json.dumps(provenance,indent=2))

def num(x):
    if x is None or x=='':return None
    n=float(x);return n if math.isfinite(n) else None

def extras(periods,selected,issues):
    """Additional ratios with input IDs and conservative eligibility; no new audit outcomes."""
    ix={(x['ticker'],x['period_end'],x['metric']):x for x in selected}; bad={(x['ticker'],x['period_end'],x['metric']) for x in issues if x['code'] in CHANGED}; prior={}; rows=[]; anomaly=[]; hist=defaultdict(list)
    specs=[('gross_margin_reported',('gross_profit','revenue'),'Reported gross profit / positive revenue','ratio'),('working_capital',('current_assets','current_liabilities'),'Current assets - current liabilities','USD'),('liquid_assets_proxy',('cash','receivables','current_liabilities'),'(Cash + net receivables) / positive current liabilities; excludes securities, not full quick ratio','ratio'),('noncurrent_debt_equity',('long_term_debt_noncurrent','equity'),'Noncurrent debt / positive equity; excludes current debt','ratio'),('ocf_margin',('operating_cash_flow','revenue'),'Operating cash flow / positive revenue','ratio'),('capex_intensity_narrow',('capex','revenue'),'Narrow PP&E purchases / positive revenue','ratio'),('productive_asset_intensity',('productive_asset_purchases','revenue'),'Broader productive asset purchases / positive revenue; distinct scope','ratio'),('fcf_narrow',('operating_cash_flow','capex'),'Operating cash flow - narrow PP&E purchases; not universal free cash flow','USD'),('asset_turnover',('revenue','assets'),'Revenue / average current and previous annual assets','ratio'),('earnings_growth',('net_income',),'Net income / previous positive net income - 1','ratio')]
    for q in sorted(periods,key=lambda x:(x['ticker'],x['period_end'])):
        t,e=q['ticker'],q['period_end']; old=prior.get(t)
        if old and (date.fromisoformat(old)+timedelta(days=1)).isoformat()!=q['period_start']:old=None
        def get(end,m):return ix.get((t,end,m),{})
        def div(n,d):return n/d if d>0 else None
        for name,ms,formula,unit in specs:
            pairs=[(e,m) for m in ms]+([(old,'assets' if name=='asset_turnover' else 'net_income')] if name in ('asset_turnover','earnings_growth') else [])
            inputs=[get(end,m) for end,m in pairs]; values=[num(x.get('value')) for x in inputs]; ids=';'.join(x['fact_id'] for x in inputs if x.get('fact_id')); value=None; reason='Missing input or invalid denominator'
            if any((t,end,m) in bad for end,m in pairs):reason='Comparative conflict; review required'
            elif all(v is not None for v in values):
                x=values
                if name in ('working_capital','fcf_narrow'):value=x[0]-x[1]
                elif name=='liquid_assets_proxy':value=div(x[0]+x[1],x[2])
                elif name=='asset_turnover':value=div(x[0],(x[1]+x[2])/2)
                elif name=='earnings_growth':value=div(x[0],x[1]);value=value-1 if value is not None else None
                else:value=div(x[0],x[1])
                if value is not None:reason='Calculated from selected reported inputs'
            rows.append(dict(ticker=t,period_end=e,metric=name,value=value,unit=unit,formula=formula,status='CALCULATED' if value is not None else 'NOT_TESTED',reason=reason,evidence_ids=ids))
        # Historical operating cash flow margin only: no cross-company or future periods.
        current=next(r for r in reversed(rows) if r['metric']=='ocf_margin')
        h=hist[t]; prior_vals=[v for _,v,_ in h[-4:]]; med=median(prior_vals) if len(prior_vals)>=3 else None; mad=median(abs(v-med) for v in prior_vals) if med is not None else None; score=None
        if current['value'] is not None and mad is not None and mad>0:score=0.67448975*(current['value']-med)/mad
        anomaly.append(dict(ticker=t,period_end=e,metric='ocf_margin_modified_z',value=score,prior_count=len(prior_vals),prior_median=med,mad=mad,status='NOT_TESTED' if score is None else 'REVIEW' if abs(score)>3.5 else 'WITHIN_SCREEN',evidence_ids=';'.join(dict.fromkeys(i for s in [current['evidence_ids']]+[ids for _,_,ids in h[-4:]] for i in s.split(';') if i)),note='Exploratory historical modified Z; at least three eligible earlier observations and nonzero MAD; |z| > 3.5 heuristic, not audit assurance.'))
        if current['value'] is not None:h.append((e,current['value'],current['evidence_ids']))
        prior[t]=e
    return rows,anomaly

@dataclass(frozen=True)
class Assumptions:
    growth:float=0; margin:float=.20; ocf_margin:float=.20; capex_share:float=.08; incremental_wc_share:float=.05; debt:float=0; interest_rate:float=0
    def __post_init__(self):
        vals=(self.growth,self.margin,self.ocf_margin,self.capex_share,self.incremental_wc_share,self.debt,self.interest_rate)
        if not all(type(v) in (float,int) and math.isfinite(v) for v in vals):raise ValueError('Finite numeric assumptions required')
        if not (-.9<=self.growth<=2 and -1<=self.margin<=1 and -1<=self.ocf_margin<=1 and 0<=self.capex_share<=1 and -1<=self.incremental_wc_share<=1 and 0<=self.debt<=1e15 and 0<=self.interest_rate<=1):raise ValueError('Assumption out of range')

def scenarios(revenue, assumptions=Assumptions()):
    if revenue is None or not math.isfinite(revenue) or revenue<=0:raise ValueError('Positive historical revenue required')
    result=[]
    for label,shift,mshift in [('Downside',-.05,-.02),('Base',0,0),('Upside',.05,.02)]:
        g=max(-.99,assumptions.growth+shift);m=assumptions.margin+mshift;r=revenue*(1+g);op=r*m;cf=r*assumptions.ocf_margin;cap=r*assumptions.capex_share;wc=(r-revenue)*assumptions.incremental_wc_share;interest=assumptions.debt*assumptions.interest_rate
        result.append(dict(scenario=label,anchor_revenue=revenue,growth=g,operating_margin=m,revenue=r,operating_income=op,ocf_before_incremental_wc=cf,capex=cap,incremental_wc=wc,cash_proxy=cf-cap-wc,assumed_debt=assumptions.debt,interest_rate=assumptions.interest_rate,interest_expense=interest,operating_less_interest=op-interest,classification='HYPOTHETICAL'))
    return result

def compact(tables,meta):
    raw={x['fact_id']:x for x in tables['raw_facts'] if x['filed'] and x['filed']<=meta['as_of']}; chosen={x['fact_id'] for x in tables['standardized_facts'] if x['fact_id']}
    need=chosen|{i for k in ('audit_results','dq_issues','advanced_ratios','anomaly_indicators') for r in tables[k] for i in r.get('evidence_ids','').split(';') if i}
    # Include eligible alternatives and duplicates for the selected period, not post-cutoff or rejected future facts.
    log=[r for r in tables['transformation_log'] if r['fact_id'] in raw and r['action'] in ('select','not_selected','duplicate')]
    need.update(r['fact_id'] for r in log); evidence=[raw[i] for i in sorted(need) if i in raw]
    return {**{k:tables[k] for k in ('companies','periods','filings','standardized_facts','analytics','audit_results','coverage','dq_issues','advanced_ratios','anomaly_indicators','v2_v3_comparison','scenario_example')},'evidence':evidence,'decisions':log,'meta':{k:meta[k] for k in ('version','as_of','policy','counts','selected_count','test_counts','mode','source_hashes')}}

def run(source,out,config=RunConfig()):
    start=time.perf_counter();out=Path(out);source=Path(source)
    if out.exists():raise ValueError('Output exists; choose a fresh directory')
    old=p.MAPPING.copy();p.MAPPING.clear();p.MAPPING.update(MAPPING)
    try:
        c=SafeLocalClient(source); pp,ff,rr=acquire_local(c,config.as_of,config.years,config.tickers)
        for f in ff:
            cik=p.COMPANIES[f['ticker']]['cik'];e=next(x for x in c.entries[cik] if x['accessionNumber']==f['accession']);f['source_type']=e['metadata_basis'];f['metadata_url']=e.get('metadata_url',f'{API}/submissions/CIK{cik}.json')
        for r in rr:r['source_sha256']=c.manifest[r['source_url']]['sha256']
        eligible_raw=[r for r in rr if r['filed'] and r['filed']<=config.as_of]
        selected,log,issues=p.select_facts(pp,eligible_raw,config.as_of,config.policy,strict_aliases=True)
        # Preserve future/undated source bytes in raw only; they cannot influence DQ or calculations.
        log.extend(dict(ticker=r['ticker'],fiscal_year=None,period_end=r['period_end'],metric=r['metric'],fact_id=r['fact_id'],action='exclude',reason='filed_after_cutoff_or_unknown') for r in rr if not r['filed'] or r['filed']>config.as_of)
        analytics,tests=a.analyze(pp,selected,issues);extend(analytics,tests,selected,rr,issues)
        for q in tests:
            if q['procedure']=='CFS-01':q['rationale']+=' Restricted cash change includes FX; broad FX tag may include disposal groups. Same accession required.'
        extra,anomaly=extras(pp,selected,issues)
        candidates=[r for r in analytics if r['revenue'] is not None and r['revenue']>0];anchor=next((r for r in sorted(candidates,key=lambda x:x['period_end'],reverse=True) if r['ticker']=='MSFT'),max(candidates,key=lambda x:x['period_end']) if candidates else None)
        assumptions=Assumptions();example=[]
        if anchor:
            evidence=next(s['fact_id'] for s in selected if s['ticker']==anchor['ticker'] and s['period_end']==anchor['period_end'] and s['metric']=='revenue')
            example=[dict(ticker=anchor['ticker'],period_end=anchor['period_end'],anchor_fact_id=evidence,ocf_margin_assumption=assumptions.ocf_margin,capex_share_assumption=assumptions.capex_share,incremental_wc_share_assumption=assumptions.incremental_wc_share,**r) for r in scenarios(anchor['revenue'],assumptions)]
        # V2 comparison only for periods present in the V2 baseline; new periods not mislabeled.
        base={(x['ticker'],x['period_end']) for x in p.read_csv(ROOT/'outputs/v2/periods.csv')};cmp=compare([x for x in selected if (x['ticker'],x['period_end']) in base],rr,log)
        tables=dict(companies=[dict(ticker=t,**p.COMPANIES[t]) for t in config.tickers],periods=pp,filings=ff,raw_facts=rr,standardized_facts=selected,transformation_log=log,dq_issues=issues,analytics=analytics,audit_results=tests,coverage=a.coverage(selected),v2_v3_comparison=cmp,advanced_ratios=extra,anomaly_indicators=anomaly,scenario_example=example)
        meta=dict(version='4.0.0',as_of=config.as_of,policy=config.policy,mode='local',run_utc=utc_now(),counts={k:len(v) for k,v in tables.items()},selected_count=sum(x['value'] is not None for x in selected),test_counts=dict(Counter(x['status'] for x in tests)),source_hashes={k:v['sha256'] for k,v in c.manifest.items()},sec_cache_manifest=c.manifest)
        out.mkdir(parents=True)
        for k,rs in tables.items():write_csv(out/(k+'.csv'),rs)
        write_db(out/'finsight.sqlite',tables,meta)
        with closing(sqlite3.connect(out/'finsight.sqlite')) as con,con:
            con.execute('PRAGMA foreign_keys=ON')
            con.executescript('''CREATE UNIQUE INDEX ux_advanced_ratios ON advanced_ratios(ticker,period_end,metric);
CREATE UNIQUE INDEX ux_anomaly_indicators ON anomaly_indicators(ticker,period_end,metric);
CREATE TABLE audit_evidence(ticker TEXT,period_end TEXT,procedure TEXT,fact_id TEXT,PRIMARY KEY(ticker,period_end,procedure,fact_id),FOREIGN KEY(ticker,period_end,procedure) REFERENCES audit_results(ticker,period_end,procedure),FOREIGN KEY(fact_id) REFERENCES raw_facts(fact_id));
CREATE TABLE ratio_evidence(ticker TEXT,period_end TEXT,metric TEXT,fact_id TEXT,PRIMARY KEY(ticker,period_end,metric,fact_id),FOREIGN KEY(ticker,period_end,metric) REFERENCES advanced_ratios(ticker,period_end,metric),FOREIGN KEY(fact_id) REFERENCES raw_facts(fact_id));
CREATE TABLE anomaly_evidence(ticker TEXT,period_end TEXT,metric TEXT,fact_id TEXT,PRIMARY KEY(ticker,period_end,metric,fact_id),FOREIGN KEY(ticker,period_end,metric) REFERENCES anomaly_indicators(ticker,period_end,metric),FOREIGN KEY(fact_id) REFERENCES raw_facts(fact_id));
CREATE TABLE source_manifest(source_url TEXT PRIMARY KEY, sha256 TEXT NOT NULL, metadata_json TEXT NOT NULL);
CREATE VIEW v_coverage_by_period AS SELECT ticker,period_end,COUNT(value) populated,COUNT(*) expected FROM standardized_facts GROUP BY ticker,period_end;
CREATE VIEW v_sql_reconciliation AS SELECT ticker,period_end,MAX(CASE WHEN metric='assets' THEN value END)-MAX(CASE WHEN metric='liabilities' THEN value END)-MAX(CASE WHEN metric='equity' THEN value END) balance_residual,MAX(CASE WHEN metric='operating_income' THEN value END)*1.0/NULLIF(MAX(CASE WHEN metric='revenue' THEN value END),0) operating_margin FROM standardized_facts GROUP BY ticker,period_end;''')
            for table,rows,key in [('audit_evidence',tests,'procedure'),('ratio_evidence',extra,'metric'),('anomaly_evidence',anomaly,'metric')]:
                con.executemany(f'INSERT INTO {table} VALUES (?,?,?,?)',[(r['ticker'],r['period_end'],r[key],i) for r in rows for i in dict.fromkeys(r['evidence_ids'].split(';')) if i])
            con.executemany('INSERT INTO source_manifest VALUES (?,?,?)',[(url,v['sha256'],json.dumps(v,sort_keys=True)) for url,v in c.manifest.items()])
            assert con.execute('SELECT COUNT(*) FROM raw_facts r LEFT JOIN source_manifest s ON r.source_url=s.source_url AND r.source_sha256=s.sha256 WHERE s.source_url IS NULL').fetchone()[0]==0
            for t,e,b,m in con.execute('SELECT * FROM v_sql_reconciliation'):
                x=next(r for r in analytics if r['ticker']==t and r['period_end']==e);q=next(r for r in tests if r['ticker']==t and r['period_end']==e and r['procedure']=='BAL-01');assert (b==q['observed']) and (m==x['operating_margin'] or m is not None and x['operating_margin'] is not None and math.isclose(m,x['operating_margin'],rel_tol=1e-12))
            for r in extra:
                if r['value'] is None or r['metric'] not in ('ocf_margin','working_capital'):continue
                # Separate SQL calculation from normalized facts; no reuse of Python value.
                expr="MAX(CASE WHEN metric='operating_cash_flow' THEN value END)*1.0/NULLIF(MAX(CASE WHEN metric='revenue' THEN value END),0)" if r['metric']=='ocf_margin' else "MAX(CASE WHEN metric='current_assets' THEN value END)-MAX(CASE WHEN metric='current_liabilities' THEN value END)"
                sql_value=con.execute('SELECT '+expr+' FROM standardized_facts WHERE ticker=? AND period_end=?',(r['ticker'],r['period_end'])).fetchone()[0];assert sql_value is not None and math.isclose(sql_value,r['value'],rel_tol=1e-12,abs_tol=1e-8)
            assert con.execute('PRAGMA integrity_check').fetchone()[0]=='ok' and not con.execute('PRAGMA foreign_key_check').fetchall()
        model=compact(tables,meta);(out/'demo.json').write_text(json.dumps(model,ensure_ascii=False,separators=(',',':'),allow_nan=False));build_html(model,out/'dashboard.html')
        if (source/'acquisition_manifest.json').is_file():
            acquired=json.loads((source/'acquisition_manifest.json').read_text());meta['provided_acquisition_metadata']={k:v for k,v in acquired.items() if isinstance(v,dict) and re.fullmatch(r'(companyfacts|submissions)/CIK\d{10}(?:-submissions-\d+)?\.json',k) and (source/k).is_file() and v.get('sha256')==sha256((source/k).read_bytes())}
        meta['elapsed_seconds']=time.perf_counter()-start;meta['output_sha256']={x.name:sha256(x.read_bytes()) for x in out.iterdir() if x.is_file()};(out/'run_manifest.json').write_text(json.dumps(meta,indent=2));return meta
    finally:p.MAPPING.clear();p.MAPPING.update(old)

def build_html(model,destination,server=False):
    template=(ROOT/'finsight/web/index.html').read_text();payload=json.dumps(model,ensure_ascii=False,separators=(',',':'),allow_nan=False).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026');Path(destination).write_text(template.replace('__DATA__',payload).replace('__SERVER__','true' if server else 'false'),encoding='utf-8')

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--source',default='sources/sec');ap.add_argument('--out',default='outputs/rebuilt_v4');ap.add_argument('--as-of',default=CUTOFF);ap.add_argument('--years',type=int,default=5);ap.add_argument('--policy',choices=['latest','original'],default='latest');ap.add_argument('--tickers',nargs='+',choices=list(p.COMPANIES));ap.add_argument('--refresh',action='store_true');ap.add_argument('--cache',default='cache/sec_v4');args=ap.parse_args();cfg=RunConfig(args.as_of,args.years,args.policy,tuple(args.tickers or p.COMPANIES));
    if args.refresh:
        import os
        refresh_sources(args.source,args.cache,cfg,os.environ.get('SEC_USER_AGENT',''))
    print(json.dumps(run(args.source,args.out,cfg),indent=2))
if __name__=='__main__':main()
