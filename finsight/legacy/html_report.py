"""Self-contained, offline audit dashboard. No remote scripts or dependencies."""

import json
from collections import Counter
from pathlib import Path


def dashboard(path, tables, meta):
    data = {
        k: tables[k] for k in ("companies", "analytics", "audit_results", "coverage", "dq_issues")
    }
    raw_index = {f["fact_id"]: f for f in tables["raw_facts"]}
    data["evidence"] = [
        {
            **s,
            **{
                k: r.get(k)
                for k in (
                    "reported_value",
                    "reported_unit",
                    "concept",
                    "accession",
                    "filed",
                    "filing_url",
                    "source_location",
                    "source_type",
                )
            },
        }
        for s in tables["standardized_facts"]
        if s["fact_id"]
        for r in [raw_index.get(s["fact_id"], {})]
    ]
    # JSON is embedded in a script data element, never interpreted as HTML.
    payload = json.dumps(data, ensure_ascii=True, allow_nan=False).replace("<", "\\u003c")
    template = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>FinSight | Financial intelligence</title><style>
*{box-sizing:border-box}body{margin:0;background:#f2f5f8;color:#182a3b;font:15px system-ui,sans-serif}header{background:#10283e;color:white;padding:28px max(24px,calc((100vw - 1200px)/2));border-bottom:5px solid #269b94}header h1{font-size:35px;margin:5px 0}header p{margin:8px 0;color:#d4e4ef}.tag{font-size:12px;letter-spacing:1.6px;color:#93e5d7}main{max-width:1248px;margin:auto;padding:24px}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:14px}.card,section{background:white;border:1px solid #dce5eb;border-radius:9px;padding:18px;margin-bottom:18px}.card strong{display:block;font-size:30px;margin-top:8px;color:#153b59}.muted{color:#597084;font-size:13px}h2{font-size:19px;margin:0 0 15px}select,input{font:inherit;padding:8px;border:1px solid #b5c5d0;border-radius:5px;background:white;color:#182a3b}label{font-weight:600}table{width:100%;border-collapse:collapse;font-size:13px}th{text-align:left;background:#e9f0f5;position:sticky;top:0}td,th{padding:10px;border-bottom:1px solid #e6edf2;vertical-align:top}td.num{text-align:right;font-variant-numeric:tabular-nums}a{color:#166c8e} .scroll{overflow:auto;max-height:430px}.bar{height:13px;background:#269b94;border-radius:3px}.barwrap{width:100%;min-width:100px;background:#e5edf1;border-radius:3px}.warn{color:#a24519;font-weight:650}.ok{color:#167066;font-weight:650}.controls{display:flex;flex-wrap:wrap;gap:12px;align-items:center;margin-bottom:16px}.note{border-left:4px solid #d59b4f;padding:10px 14px;background:#fff8ee;margin-bottom:20px}.small{font-size:12px;overflow-wrap:anywhere}footer{color:#597084;margin:20px 0} @media print{body{background:white}.scroll{max-height:none;overflow:visible}.controls{display:none}section{break-inside:avoid}}
</style></head><body><header><div class="tag">FINANCIAL REPORTING / AUDIT TECHNOLOGY</div><h1>FinSight</h1><p>Automated Financial Statement Intelligence &amp; Audit Analytics</p><p>Hamid Asadi · University of Luxembourg · MSc Digital Transformation and FinTech</p><p id="basis"></p></header><main><div class="note" id="note"></div><div class="cards" id="cards"></div><section><div class="controls"><label for="company">Company</label><select id="company"></select><label for="metric">Trend metric</label><select id="metric"><option value="revenue">Revenue</option><option value="net_income">Net income</option><option value="operating_cash_flow">Operating cash flow</option><option value="capex">Reported PP&amp;E purchase line</option><option value="operating_margin">Operating margin</option></select></div><h2>Five-year fiscal trend</h2><p class="muted">USD billions unless margin (%) · each issuer’s own fiscal year · bars show absolute magnitude, signed value shown separately.</p><div id="trend"></div></section><section><h2>Latest annual financial overview</h2><div class="scroll" id="latest"></div></section><section><h2>Analytical audit workpaper</h2><p class="muted">Flags are review indicators, not identified misstatements. NOT_TESTED is never a pass.</p><div class="controls"><label for="status">Status</label><select id="status"><option>FLAG</option><option>NOT_TESTED</option><option>PASS</option><option>ALL</option></select></div><div class="scroll" id="audit"></div></section><section><h2>Data quality &amp; comparative review</h2><div class="scroll" id="dq"></div></section><section><h2>Coverage of mapped metrics</h2><div class="scroll" id="coverage"></div></section><section><h2>Source evidence explorer</h2><p class="muted">Each selected observation links to its supplying filing and carries a fact ID. Reported values retain source scale and sign.</p><div class="controls"><label for="search">Filter evidence</label><input id="search" placeholder="Metric, fiscal year, accession"></div><div class="scroll" id="evidence"></div></section><footer>FinSight · portfolio demonstration · not an audit opinion or investment recommendation.</footer></main>
<script type="application/json" id="data">__PAYLOAD__</script><script type="application/json" id="meta">__META__</script><script>
const d=JSON.parse(document.getElementById('data').textContent), m=JSON.parse(document.getElementById('meta').textContent), $=id=>document.getElementById(id);const esc=v=>String(v??'—').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const bn=v=>v==null?'—':(v/1e9).toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2});const pct=v=>v==null?'—':(v*100).toFixed(1)+'%';const table=(heads,rows)=>'<table><thead><tr>'+heads.map(h=>'<th>'+esc(h)+'</th>').join('')+'</tr></thead><tbody>'+rows.map(r=>'<tr>'+r.map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('')+'</tbody></table>';
$('basis').textContent='Evidence cutoff '+m.as_of+' | '+m.mode+' | '+m.policy+' selection';$('note').textContent=m.mode==='snapshot'?'Offline source snapshot: figures transcribed from SEC 10-K tables, not captured API JSON. Live XBRL acquisition is a separate mode. Missing values remain NULL. Thresholds are illustrative; cross-issuer definitions may differ.':'SEC Companyfacts mode; exact fiscal period and unit selection. Missing values remain NULL. Thresholds are illustrative; cross-issuer definitions may differ.';
const flags=d.audit_results.filter(x=>x.status==='FLAG').length,not=d.audit_results.filter(x=>x.status==='NOT_TESTED').length; $('cards').innerHTML=[['Companies',d.companies.length],['Annual periods',d.analytics.length],['Selected facts',d.evidence.length],['Audit flags',flags],['Not tested',not]].map(([k,v])=>'<div class="card"><span class="muted">'+esc(k)+'</span><strong>'+esc(v)+'</strong></div>').join('');
$('company').innerHTML=d.companies.map(x=>'<option value="'+esc(x.ticker)+'">'+esc(x.name)+' ('+esc(x.ticker)+')</option>').join('');
const latest=d.companies.map(c=>d.analytics.filter(x=>x.ticker===c.ticker).sort((a,b)=>b.period_end.localeCompare(a.period_end))[0]).filter(Boolean);$('latest').innerHTML=table(['Issuer','Fiscal end','Revenue $bn','Operating margin','Net income $bn','CFO $bn','FCF proxy $bn'],latest.map(x=>[esc(x.ticker),esc(x.period_end),bn(x.revenue),pct(x.operating_margin),bn(x.net_income),bn(x.operating_cash_flow),bn(x.fcf_proxy)]));
$('coverage').innerHTML=table(['Metric','Statement','Available','Expected','Coverage'],d.coverage.map(x=>[esc(x.metric),esc(x.statement),esc(x.available),esc(x.expected),esc(x.coverage_pct)+'%']));
function render(){const t=$('company').value,k=$('metric').value, rs=d.analytics.filter(x=>x.ticker===t), mx=Math.max(1e-12,...rs.map(x=>Math.abs(x[k]||0)));$('trend').innerHTML=table(['Fiscal year end','Value','Magnitude'],rs.map(x=>[esc(x.period_end),k==='operating_margin'?pct(x[k]):bn(x[k]),x[k]==null?'Not available':'<div class="barwrap"><div class="bar" style="width:'+(Math.abs(x[k])/mx*100)+'%"></div></div>']));const status=$('status').value;$('audit').innerHTML=table(['FY','Procedure','Status','Observed','Threshold','Rationale'],d.audit_results.filter(x=>x.ticker===t&&(status==='ALL'||x.status===status)).map(x=>[esc(x.fiscal_year),esc(x.procedure),'<span class="'+(x.status==='FLAG'?'warn':x.status==='PASS'?'ok':'')+'">'+esc(x.status)+'</span>',x.observed==null?'—':Number(x.observed).toPrecision(5),esc(x.threshold),esc(x.rationale)]));$('dq').innerHTML=table(['FY','Metric','Issue','Severity','Detail'],d.dq_issues.filter(x=>x.ticker===t&&x.severity!=='info').map(x=>[esc(x.fiscal_year),esc(x.metric),esc(x.code),esc(x.severity),esc(x.detail)]));const s=$('search').value.toLowerCase();$('evidence').innerHTML=table(['FY','Metric','Original value','Filed / accession','Evidence','Fact ID'],d.evidence.filter(x=>x.ticker===t&&JSON.stringify(x).toLowerCase().includes(s)).map(x=>[esc(x.fiscal_year),esc(x.metric),esc(x.reported_value)+' '+esc(x.reported_unit),esc(x.filed)+'<br>'+esc(x.accession),x.filing_url&&x.filing_url.startsWith('https://www.sec.gov/')?'<a href="'+esc(x.filing_url)+'" target="_blank" rel="noopener noreferrer">Original 10-K</a><br>'+esc(x.source_location):esc(x.source_location),'<span class="small">'+esc(x.fact_id)+'</span>']));}for(const id of ['company','metric','status','search'])$(id).addEventListener('input',render);render();</script></body></html>"""
    if meta.get("version") == "2.0.0":
        template = template.replace("<h1>FinSight</h1>", "<h1>FinSight 2.0</h1>").replace(
            '<option value="operating_margin">Operating margin</option>',
            '<option value="operating_margin">Operating margin</option><option value="effective_tax_rate">Effective tax rate</option><option value="inventory_growth_gap">Inventory growth gap</option><option value="peer_margin_gap">Peer operating margin gap</option><option value="cash_flow_residual">Cash flow reconciliation residual</option>',
        )
        template = template.replace(
            "k==='operating_margin'?pct(x[k]):bn(x[k])",
            "['operating_margin','effective_tax_rate','inventory_growth_gap','peer_margin_gap'].includes(k)?pct(x[k]):bn(x[k])",
        )
        template = template.replace(
            "'SEC Companyfacts mode; exact fiscal period",
            "(m.mode==='local'?'User-supplied SEC JSON; source authenticity not independently established. ':'SEC Companyfacts mode; ')+'Exact fiscal period",
        )
        template = template.replace(
            "['Selected facts',d.evidence.length]",
            "['Original metric coverage',m.legacy_selected+'/'+m.legacy_expected],['Selected facts',d.evidence.length]",
        )
    Path(path).write_text(
        template.replace("__PAYLOAD__", payload).replace(
            "__META__", json.dumps(meta).replace("<", "\\u003c")
        ),
        encoding="utf-8",
    )


def summary(path, tables, meta):
    counts = Counter(r["status"] for r in tables["audit_results"])
    dq = Counter(x["code"] for x in tables["dq_issues"])
    lines = [
        "# FinSight — analytical audit execution summary",
        "",
        f"Evidence cutoff: {meta['as_of']} | Mode: {meta['mode']} | Selection policy: {meta['policy']}",
        "",
        "## Scope and results",
        "",
        f"- {len(tables['companies'])} issuers; {len(tables['periods'])} annual periods; {len(tables['raw_facts'])} retained raw observations.",
        f"- {sum(r['value'] is not None for r in tables['standardized_facts'])} selected facts of {len(tables['standardized_facts'])} mapped cells.",
        f"- Analytical procedures: {counts['PASS']} pass, {counts['FLAG']} flag, {counts['NOT_TESTED']} not tested.",
        f"- DQ issue counts: {dict(dq)}.",
        "",
        "## Flagged analytical procedures",
        "",
        "| Issuer | FY | Test | Observed | Threshold |",
        "|---|---:|---|---:|---:|",
    ]
    for r in tables["audit_results"]:
        if r["status"] == "FLAG":
            lines.append(
                f"| {r['ticker']} | {r['fiscal_year']} | {r['procedure']} | {r['observed']:.5g} | {r['threshold']:.5g} |"
            )
    lines += [
        "",
        "## Review instructions",
        "",
        "Use audit_results.csv for full evidence IDs and reviewer fields; use v_statement_lineage and raw_facts to trace the source. Inspect changed comparatives and accounting disclosures before reaching a conclusion. Missing evidence is not a pass. These procedures are illustrative risk-screening tests, not statutory audit evidence or an audit opinion.",
        "",
        "Snapshot mode is manual transcription from original 10-K tables; it is not raw SEC API output. A live run must be independently validated.",
    ]
    if meta.get("version") == "2.0.0" and meta["mode"] != "snapshot":
        lines[-1] = (
            "Companyfacts mode: local JSON is user-supplied; live/cache use SEC acquisition metadata. Source accuracy and tag equivalence require independent validation."
        )
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")
