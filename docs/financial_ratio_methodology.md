# Financial ratios and evidence policy

All financial amounts use raw USD unless EPS (USD/shares). Ratios are fractions in CSV/SQL; format as percentage or multiple as appropriate. Blank means missing, conflicting or ineligible evidence, not zero. Annual comparisons require exact fiscal adjacency. Prior/current average balance requires both reported annual endpoints. Denominators must be positive for the legacy and V4 division rules; missing or nonpositive denominators are not tested. No unreported fact is imputed.

## Existing engine (preserved)
| Metric | Formula / accounting scope |
|---|---|
| gross_profit_proxy | revenue − cost of revenue; derived, not independently reported gross profit |
| gross_margin | gross profit proxy / revenue |
| operating_margin | operating income / revenue |
| net_margin | net income / revenue |
| cash_conversion | operating cash flow / positive net income |
| current_ratio | current assets / current liabilities |
| liabilities_assets | total liabilities / total assets; not interest-bearing debt |
| capex_revenue | narrow reported PP&E purchases / revenue |
| fcf_proxy | CFO − narrow reported PP&E purchases; do not substitute productive-asset scope |
| roa | net income / average current and prior annual assets |
| roe | net income / average current and prior annual equity |
| accruals_assets | (net income − CFO) / average assets; total accruals proxy |
| revenue_yoy | revenue / prior revenue − 1 |
| receivables_yoy | receivables / prior receivables − 1 |
| capex_yoy | narrow purchases / prior narrow purchases − 1; suppress affected comparative changes |
| operating_margin_change | current − prior operating margin, percentage-point interpretation |
| liabilities_equity | total liabilities / positive equity |
| noncurrent_debt_assets | narrow noncurrent debt / total assets; excludes current debt |
| effective_tax_rate | income tax expense / positive pretax income |
| inventory_growth_gap | inventory growth − revenue growth |
| peer_margin_gap | issuer operating margin − median of at least two other eligible issuers; exact fiscal ends, duration ±7 days |
| cash_flow_residual | CFO + CFI + CFF + same-scope FX − independently reported same-scope cash change, all five from same accession |

V3 trend tests suppress identified comparative changes. Legacy ratio rows are preserved as V3 computed them; consult linked audit eligibility and DQ notes. They are not independently validated accounting restatements.

## V4 additive metrics (each row records exact formula and evidence IDs)
| Metric | Formula / assumptions |
|---|---|
| gross_margin_reported | independently reported gross profit / revenue |
| working_capital | current assets − current liabilities (negative permitted) |
| liquid_assets_proxy | (cash + receivables) / current liabilities; excludes securities, not full quick ratio |
| noncurrent_debt_equity | narrow noncurrent debt / equity; not total debt/equity |
| ocf_margin | CFO / revenue |
| capex_intensity_narrow | narrow PP&E purchases / revenue |
| productive_asset_intensity | broader productive-asset purchases / revenue; separate accounting scope |
| fcf_narrow | CFO − narrow PP&E purchases; not universal free cash flow |
| asset_turnover | revenue / average current and prior annual assets |
| earnings_growth | net income / prior positive net income − 1 |

All additional ratios are gated against recorded comparative conflicts and missing inputs, with exact prior adjacency for average/earnings growth. 186 of 250 calculated on genuine baseline; 64 NOT_TESTED. Full quick ratio would require consistently classified liquid securities and exclusions, interest coverage would require comparable interest expense, total debt ratios would require complete current and noncurrent borrowing scope, and ROIC would require a carefully defined tax/NOPAT/invested-capital basis. These are not manufactured by subtracting or borrowing mismatched tags.

## Exploratory anomaly screen
For each issuer and annual OCF margin, use up to the four eligible **earlier** annual margins. Need at least three, and nonzero MAD (median absolute deviation around the prior median). Modified z = 0.67448975 × (current − prior median) / MAD. REVIEW if absolute score > 3.5; otherwise WITHIN_SCREEN. Missing evidence, too few earlier values or MAD=0 ⇒ NOT_TESTED. This is a tiny sample and a heuristic, not a significance test, fraud score, predictive model or sector-wide benchmark. Later-filing comparative values known by the selected cutoff may be used, so this is not a historical backtest at the original reporting vintage. No complex ML, Beneish or Altman model is trained/claimed. See `outputs/v4/anomaly_indicators.csv`.
