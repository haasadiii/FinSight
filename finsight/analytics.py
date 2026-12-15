"""Deterministic analytical procedures, never a fraud or audit opinion."""
from collections import defaultdict
from datetime import date,timedelta
from .pipeline import MAPPING,THRESHOLDS

def analyze(periods, selected, issues, thresholds=THRESHOLDS):
    cells={(x['ticker'],x['period_end'],x['metric']):x for x in selected}
    changed={(x['ticker'],x['period_end'],x['metric']) for x in issues if x['code']=='changed_comparative'}
    rows=[]; tests=[]; prior={}
    def div(a,b): return a/b if a is not None and b is not None and b>0 else None
    def sub(a,b): return a-b if a is not None and b is not None else None
    def avg(a,b): return (a+b)/2 if a is not None and b is not None else None
    def growth(a,b):
        x=div(a,b); return x-1 if x is not None else None
    for p in sorted(periods,key=lambda x:(x['ticker'],x['period_end'])):
        t,e=p['ticker'],p['period_end']; old=prior.get(t)
        if old and date.fromisoformat(old['period_end'])+timedelta(days=1)!=date.fromisoformat(p['period_start']): old=None
        r={k:p[k] for k in ('ticker','fiscal_year','period_start','period_end','days')}
        for m in MAPPING:
            v=cells[t,e,m]['value']; r[m]=float(v) if v is not None else None
        def o(m): return old.get(m) if old else None
        r['gross_profit_proxy']=sub(r['revenue'],r['cost_of_revenue'])
        for name,num,den in [('gross_margin','gross_profit_proxy','revenue'),('operating_margin','operating_income','revenue'),('net_margin','net_income','revenue'),('cash_conversion','operating_cash_flow','net_income'),('current_ratio','current_assets','current_liabilities'),('liabilities_assets','liabilities','assets'),('capex_revenue','capex','revenue')]: r[name]=div(r[num],r[den])
        r['fcf_proxy']=sub(r['operating_cash_flow'],r['capex'])
        r['roa']=div(r['net_income'],avg(r['assets'],o('assets')))
        r['roe']=div(r['net_income'],avg(r['equity'],o('equity')))
        r['accruals_assets']=div(sub(r['net_income'],r['operating_cash_flow']),avg(r['assets'],o('assets')))
        r['revenue_yoy']=growth(r['revenue'],o('revenue'))
        r['receivables_yoy']=growth(r['receivables'],o('receivables'))
        # Do not present a growth comparison over a known reporting-basis change.
        capex_review=(t,e,'capex') in changed or bool(old and (t,old['period_end'],'capex') in changed)
        r['capex_yoy']=None if capex_review else growth(r['capex'],o('capex'))
        r['capex_comparability_note']='Changed comparative; adjacent trend suppressed pending review' if capex_review else 'Reported purchase line; definition may differ between issuers'
        r['operating_margin_change']=sub(r['operating_margin'],o('operating_margin'))
        def test(code,assertion,observed,threshold,flag,desc,metrics,compare=False):
            ids=[]
            for end in [e]+([old['period_end']] if compare and old else []):
                ids.extend(cells[t,end,m]['fact_id'] for m in metrics if cells[t,end,m]['fact_id'])
            tests.append(dict(ticker=t,fiscal_year=p['fiscal_year'],period_end=e,procedure=code,assertion=assertion,status='NOT_TESTED' if observed is None else 'FLAG' if flag else 'PASS',observed=observed,threshold=threshold,rationale=desc,evidence_ids=';'.join(dict.fromkeys(ids)),review_status='OPEN' if observed is None or flag else 'NOT_REQUIRED',reviewer='',review_notes=''))
        h=thresholds
        balance=sub(sub(r['assets'],r['liabilities']),r['equity'])
        test('BAL-01','Accuracy / completeness',balance,h['balance_tolerance_usd'],balance is not None and abs(balance)>h['balance_tolerance_usd'],'Independent reported assets less liabilities and equity; no derived liabilities.',['assets','liabilities','equity'])
        gp=sub(r['gross_profit_proxy'],r['gross_profit'])
        test('INC-01','Accuracy',gp,h['gross_profit_tolerance_usd'],gp is not None and abs(gp)>h['gross_profit_tolerance_usd'],'Revenue less cost compared with independently reported gross profit.',['revenue','cost_of_revenue','gross_profit'])
        for code,field,key,desc,metrics in [('ANA-01','revenue_yoy','revenue_yoy_abs','Absolute year-over-year revenue movement.',['revenue']),('ANA-02','operating_margin_change','margin_change_abs','Absolute operating margin change (fraction, not percentage points).',['revenue','operating_income']),('ANA-03','capex_yoy','capex_yoy_abs','Absolute reported purchase-line growth; suppressed on identified basis change.',['capex']),('ANA-04','accruals_assets','accruals_assets_abs','Absolute total accruals proxy divided by average assets.',['net_income','operating_cash_flow','assets'])]:
            v=r[field]; limit=h[key]; test(code,'Analytical risk indicator',v,limit,v is not None and abs(v)>limit,desc,metrics,True)
        for code,field,key,desc,metrics in [('ANA-05','cash_conversion','cash_conversion_min','Operating cash flow / positive net income.',['operating_cash_flow','net_income']),('ANA-06','current_ratio','current_ratio_min','Current assets / positive current liabilities.',['current_assets','current_liabilities'])]:
            v=r[field]; limit=h[key]; test(code,'Analytical risk indicator',v,limit,v is not None and v<limit,desc,metrics)
        gap=sub(r['receivables_yoy'],r['revenue_yoy']); limit=h['receivable_growth_gap']
        test('ANA-07','Revenue / receivables risk',gap,limit,gap is not None and gap>limit,'Receivables growth in excess of revenue growth.',['receivables','revenue'],True)
        rows.append(r); prior[t]=r
    return rows,tests

def coverage(selected):
    groups=defaultdict(list)
    for r in selected: groups[r['metric']].append(r)
    return [dict(metric=m,statement=MAPPING[m]['statement'],available=sum(x['value'] is not None for x in rs),expected=len(rs),coverage_pct=round(100*sum(x['value'] is not None for x in rs)/len(rs),2)) for m,rs in groups.items()]
