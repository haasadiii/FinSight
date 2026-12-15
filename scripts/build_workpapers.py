"""Optional artifact_tool workbook generation; run from repository root."""
import csv,sys,math,json
from pathlib import Path
from artifact_tool import Workbook,SpreadsheetFile
OUT=Path(sys.argv[1] if len(sys.argv)>1 else 'outputs/v2')
def read(name):
 with (OUT/name).open(newline='',encoding='utf-8') as f:return list(csv.DictReader(f))
def col(i):
 s='';i+=1
 while i:i,r=divmod(i-1,26);s=chr(65+r)+s
 return s
wb=Workbook.create(); HEADER={'fill':'#18394C','font':{'bold':True,'color':'#FFFFFF'},'row_height':26,'wrap_text':True};fmt='#,##0.00;[Red](#,##0.00);"-"'
def sheet(name,headers,rows,widths=None):
 sh=wb.worksheets.add(name);n=len(headers);sh.get_range_by_indexes(0,0,1,n).values=[headers];sh.get_range_by_indexes(0,0,1,n).format=HEADER
 if rows:sh.get_range_by_indexes(1,0,len(rows),n).values=rows
 sh.freeze_panes.freeze_rows(1)
 for i,h in enumerate(headers):sh.get_range(f'{col(i)}:{col(i)}').format.column_width=(widths or {}).get(h,19)
 return sh
facts=read('standardized_facts.csv');raw={x['fact_id']:x for x in read('raw_facts.csv')};ana=read('analytics.csv');audit=read('audit_results.csv');idx={(x['ticker'],x['period_end'],x['metric']):x for x in facts};aidx={(x['ticker'],x['period_end'],x['procedure']):x for x in audit}
sheet('Read me',['FinSight 2.0 | audit workpapers','Instructions / interpretation'],[['Prepared by','Hamid Asadi | University of Luxembourg'],['Basis','Offline source snapshot; no genuine SEC API payload captured in this run.'],['Units','USD raw (not millions); ratios are decimal; EPS is USD/share.'],['Evidence','Evidence register carries supplying accession, original source and fact ID; blanks are unavailable.'],['Formula checks','Workpaper recomputes 8 procedures or ratios; independent Python expected values; blank means not tested.'],['Review','Audit register contains all 15 procedures and reviewer fields; flags are screening indicators, not misstatements.'],['Cash scope','Cash-flow calculation eligible only when engine has confirmed same scope and accession; no assumed FX.'],['Thresholds','See audit register; illustrative, not engagement materiality.'],['Regenerate','python scripts/build_workpapers.py outputs/v2']],{'FinSight 2.0 | audit workpapers':32,'Instructions / interpretation':100})
metrics=['assets','liabilities','equity','revenue','cost_of_revenue','gross_profit','operating_cash_flow','investing_cash_flow','financing_cash_flow','fx_cash','change_cash','fx_restricted','change_restricted','income_tax','pretax_income','long_term_debt_noncurrent','current_assets','current_liabilities','inventory','operating_income']
# Evidence register includes missing cells, thus every input maps to a specific register row.
erows=[]; erow={}
for x in facts:
 f=raw.get(x['fact_id'],{});erow[x['ticker'],x['period_end'],x['metric']]=len(erows)+2
 erows.append([x['ticker'],int(x['fiscal_year']),x['period_end'],x['metric'],float(x['value']) if x['value'] else None,x['unit'],x['status'],x['fact_id'],f.get('accession',''),f.get('filed',''),f.get('filing_url',''),f.get('source_location','')])
e=sheet('Evidence',['Ticker','FY','Period end','Metric','Normalized value','Unit','Status','Fact ID','Accession','Filed','Source URL','Source location'],erows,{'Metric':32,'Fact ID':40,'Source URL':65,'Source location':55,'Normalized value':22});e.get_range(f'E2:E{len(erows)+1}').set_number_format(fmt)
# Use direct reference for available inputs only (Excel treats blank refs as zero otherwise).
inputs=sheet('Inputs',['Ticker','FY','Period end']+metrics,[[r['ticker'],int(r['fiscal_year']),r['period_end']]+[None]*len(metrics) for r in ana]);inputs.get_range(f'D2:W{len(ana)+1}').set_number_format(fmt)
for i,r in enumerate(ana,2):
 for j,m in enumerate(metrics,3):
  x=idx[r['ticker'],r['period_end'],m];n=erow[r['ticker'],r['period_end'],m]
  if x['value']:inputs.get_cell(i-1,j).formulas=[[f"=IF(ISNUMBER(Evidence!E{n}),Evidence!E{n},\"\")"]]
inputs.get_range(f'D2:W{len(ana)+1}').format.font.color='#008000'
# one row per procedure; each formula links inputs from exact period, compare to Python result.
work=[]; formulas=[]; expected=[]
for i,r in enumerate(ana,2):
 t,end=r['ticker'],r['period_end']; ref=lambda m:f'Inputs!{col(metrics.index(m)+3)}{i}'
 def calc(ms,expression,den=None):
  refs=[ref(m) for m in ms]; gate=f'COUNT({",".join(refs)})={len(refs)}';gate=f'AND({gate},{ref(den)}>0)' if den else gate
  return f'=IF({gate},{expression},"")'
 specs=[('BAL-01',['assets','liabilities','equity'],f'{ref("assets")}-{ref("liabilities")}-{ref("equity")}',None),('INC-01',['revenue','cost_of_revenue','gross_profit'],f'{ref("revenue")}-{ref("cost_of_revenue")}-{ref("gross_profit")}',None),('LEV-01',['liabilities','equity'],f'{ref("liabilities")}/{ref("equity")}','equity'),('LEV-02',['long_term_debt_noncurrent','assets'],f'{ref("long_term_debt_noncurrent")}/{ref("assets")}','assets'),('TAX-01',['income_tax','pretax_income'],f'{ref("income_tax")}/{ref("pretax_income")}','pretax_income'),('ANA-06',['current_assets','current_liabilities'],f'{ref("current_assets")}/{ref("current_liabilities")}','current_liabilities'),('ANA-05',[],None,None)]
 # ANA-05 not included in formula check, replace with cash + operating margin (ratio from analytics).
 specs=specs[:-1]
 for code,ms,expr,den in specs:
  a=aidx[t,end,code];obs=float(a['observed']) if a['observed'] else None
  work.append([t,int(r['fiscal_year']),end,code,a['status'],None,obs,None,a['evidence_ids']]);formulas.append(calc(ms,expr,den) if a['status']!='NOT_TESTED' else '=IF(TRUE,"",0)');expected.append(obs)
 a=aidx[t,end,'CFS-01'];obs=float(a['observed']) if a['observed'] else None; scope='cash' if idx[t,end,'fx_cash']['value'] else 'restricted';ms=['operating_cash_flow','investing_cash_flow','financing_cash_flow','fx_'+scope,'change_'+scope];expr='+'.join(ref(m) for m in ms[:-1])+'-'+ref(ms[-1]);work.append([t,int(r['fiscal_year']),end,'CFS-01',a['status'],None,obs,None,a['evidence_ids']]);formulas.append(calc(ms,expr) if obs is not None else '=IF(TRUE,"",0)');expected.append(obs)
 ms=['operating_income','revenue'];obs=float(r['operating_margin']) if r['operating_margin'] else None;work.append([t,int(r['fiscal_year']),end,'Operating margin','RATIO',None,obs,None,';'.join(idx[t,end,m]['fact_id'] for m in ms)]);formulas.append(calc(ms,f'{ref("operating_income")}/{ref("revenue")}','revenue'));expected.append(obs)
w=sheet('Formula checks',['Ticker','FY','Period end','Procedure','Engine status','Excel calculation','Python expected','Validation','Evidence IDs'],work,{'Procedure':25,'Excel calculation':22,'Python expected':22,'Evidence IDs':75});n=len(work)+1
w.get_range(f'F2:F{n}').formulas=[[x] for x in formulas];w.get_range(f'H2:H{n}').formulas=[[f'=IF(COUNT(F{i}:G{i})=0,"BOTH BLANK",IF(COUNT(F{i}:G{i})<>2,"CHECK",IF(ABS(F{i}-G{i})<=MAX(0.00000001,ABS(G{i})*0.000000000001),"MATCH","CHECK")))'] for i in range(2,n+1)];w.get_range(f'F2:G{n}').set_number_format('#,##0.0000;[Red](#,##0.0000);"-"')
w.get_range(f'H2:H{n}').conditional_formats.add_custom('=H2="CHECK"',{'fill':'#FECACA'});
headers=['Ticker','FY','Period end','Procedure','Status','Observed','Threshold','Assertion','Rationale','Evidence IDs','Review status','Reviewer','Review notes']
rows=[[r['ticker'],int(r['fiscal_year']),r['period_end'],r['procedure'],r['status'],float(r['observed']) if r['observed'] else None,float(r['threshold']) if r['threshold'] else None,r['assertion'],r['rationale'],r['evidence_ids'],r['review_status'],r['reviewer'],r['review_notes']] for r in audit];s=sheet('Audit register',headers,rows,{'Rationale':65,'Evidence IDs':75,'Review notes':40,'Assertion':30});s.get_range(f'E2:E{len(rows)+1}').conditional_formats.add_custom('=E2="FLAG"',{'fill':'#FCE2D1'});s.get_range(f'K2:K{len(rows)+1}').data_validation={'rule':{'type':'list','values':['OPEN','NOT_REQUIRED','IN_REVIEW','RESOLVED']}}
# Check cached formula engine results, independently compared with exported Python observations.
values=w.get_range(f'F2:H{n}').values; result={'formula_rows':len(work),'match':0,'both_blank':0,'check':0}
for i,(v,exp,status) in enumerate(values):
 if expected[i] is None and (v is None or v==''):result['both_blank']+=1
 elif isinstance(v,(int,float)) and expected[i] is not None and math.isclose(v,expected[i],rel_tol=1e-12,abs_tol=1e-8):result['match']+=1
 else:result['check']+=1
print(result);print(wb.inspect({'kind':'table','range':'Formula checks!A1:H8','include':'values,formulas','table_max_rows':8,'table_max_cols':8}).ndjson)
Path('docs/workbook_validation.json').write_text(json.dumps(result,indent=2)+'\n')
if result['check']:raise RuntimeError('Formula validation failed')
wb.render({'sheet_name':'Formula checks','range':'A1:H12','scale':1}).save('/tmp/finsight_workpaper_preview.png')
SpreadsheetFile.export_xlsx(wb).save('deliverables/FinSight_V2_Workpapers.xlsx')
