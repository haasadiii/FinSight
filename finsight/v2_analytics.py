"""Additional evidence-gated analytical procedures. Ratios are screening only."""
from datetime import date,timedelta
from statistics import median
from collections import defaultdict

def extend(rows,tests,selected,raw,issues):
    ix={(x['ticker'],x['period_end'],x['metric']):x for x in selected}; ri={x['fact_id']:x for x in raw}; changed={(x['ticker'],x['period_end'],x['metric']) for x in issues if x['code'] in ('changed_comparative','ambiguous_latest_fact','changed_alias_comparative')}
    def ids(r,ms):return [ix[r['ticker'],r['period_end'],m]['fact_id'] for m in ms if ix[r['ticker'],r['period_end'],m]['fact_id']]
    def clean(r,ms):return all((r['ticker'],r['period_end'],m) not in changed for m in ms)
    def div(x,y):return x/y if x is not None and y is not None and y>0 else None
    def emit(r,code,v,limit,flag,desc,evidence):
        tests.append(dict(ticker=r['ticker'],fiscal_year=r['fiscal_year'],period_end=r['period_end'],procedure=code,assertion='Analytical risk indicator',status='NOT_TESTED' if v is None else 'FLAG' if flag else 'PASS',observed=v,threshold=limit,rationale=desc,evidence_ids=';'.join(dict.fromkeys(evidence)),review_status='OPEN' if v is None or flag else 'NOT_REQUIRED',reviewer='',review_notes=''))
    prior={}
    for r in sorted(rows,key=lambda x:(x['ticker'],x['period_end'])):
        t=r['ticker']; old=prior.get(t)
        if old and date.fromisoformat(old['period_end'])+timedelta(days=1)!=date.fromisoformat(r['period_start']):old=None
        # cash flow changes must use the SAME cash scope, and same supplying filing for all five inputs.
        cf=['operating_cash_flow','investing_cash_flow','financing_cash_flow']; v=None; used=[]
        for scope in ('cash','restricted'):
            ms=cf+['fx_'+scope,'change_'+scope]; evidence=ids(r,ms)
            if len(evidence)==5 and clean(r,ms) and len({ri[i]['accession'] for i in evidence})==1:
                if v is not None: v=None;used=[];break
                v=sum(r[m] for m in ms[:-1])-r[ms[-1]];used=evidence
        r['cash_flow_residual']=v;emit(r,'CFS-01',v,2e6,v is not None and abs(v)>2e6,'CFO + CFI + CFF + FX less independently reported cash change; same scope and accession; missing FX not assumed zero.',used)
        for code,field,num,den,limit,desc in [('LEV-01','liabilities_equity','liabilities','equity',2.0,'Total liabilities / positive equity (not interest-bearing debt).'),('LEV-02','noncurrent_debt_assets','long_term_debt_noncurrent','assets',0.4,'Reported noncurrent debt / assets; not total debt.'),('TAX-01','effective_tax_rate','income_tax','pretax_income',0.35,'Tax expense / positive pretax income; flag negative or above 35%; not a tax compliance conclusion.')]:
            value=div(r[num],r[den]) if clean(r,[num,den]) else None;r[field]=value
            emit(r,code,value,limit,value is not None and (value>limit or (code=='TAX-01' and value<0)),desc,ids(r,[num,den]))
        ms=['inventory','revenue']; v=None
        if old and clean(r,ms) and clean(old,ms):
            inv=div(r['inventory'],old['inventory']);rev=div(r['revenue'],old['revenue']);v=inv-rev if inv is not None and rev is not None else None
        r['inventory_growth_gap']=v;emit(r,'INV-01',v,0.2,v is not None and abs(v)>0.2,'Inventory growth minus revenue growth; absolute gap; no zero imputation.',ids(r,ms)+(ids(old,ms) if old else []));prior[t]=r
    # Cross-company exploratory screen: same exact year-end, at least two other issuers; no fiscal-year-label joins.
    for r in rows:
        ms=['revenue','operating_income']; peers=[x for x in rows if x['ticker']!=r['ticker'] and x['period_end']==r['period_end'] and abs(x['days']-r['days'])<=7 and x['operating_margin'] is not None and clean(x,ms)]
        med=median(x['operating_margin'] for x in peers) if len(peers)>=2 else None;v=r['operating_margin']-med if med is not None and r['operating_margin'] is not None and clean(r,ms) else None
        r['peer_operating_margin_median']=med;r['peer_count']=len(peers);r['peer_margin_gap']=v
        emit(r,'PEER-01',v,0.15,v is not None and abs(v)>0.15,'Exploratory cohort of other issuers with exact year-end and duration within 7 days; median, minimum two peers. Business models differ.',ids(r,ms)+[i for x in peers for i in ids(x,ms)])
    # Suppress inherited trend tests across all known comparative changes, not just capex.
    prev={}; affected={'ANA-01':['revenue'],'ANA-02':['revenue','operating_income'],'ANA-03':['capex'],'ANA-04':['net_income','operating_cash_flow','assets'],'ANA-07':['revenue','receivables']}; fields={'ANA-01':['revenue_yoy'],'ANA-02':['operating_margin_change'],'ANA-03':['capex_yoy'],'ANA-04':['accruals_assets'],'ANA-07':['receivables_yoy']}
    ti={(x['ticker'],x['period_end'],x['procedure']):x for x in tests}
    for r in sorted(rows,key=lambda x:(x['ticker'],x['period_end'])):
        old=prev.get(r['ticker'])
        for code,ms in affected.items():
            if not clean(r,ms) or (old and not clean(old,ms)):
                q=ti[r['ticker'],r['period_end'],code];q.update(status='NOT_TESTED',observed=None,review_status='OPEN',rationale=q['rationale']+' Comparative change; suppressed pending review.')
                for f in fields[code]:r[f]=None
        prev[r['ticker']]=r
