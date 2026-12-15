let
    Source = Csv.Document(File.Contents(DataFolder & "\ScenarioExample.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Nulls = Table.ReplaceValue(Headers, "", null, Replacer.ReplaceValue, Table.ColumnNames(Headers)),
    Typed = Table.TransformColumnTypes(Nulls, {{"ticker", type text}, {"period_end", type date}, {"anchor_fact_id", type text}, {"ocf_margin_assumption", type number}, {"capex_share_assumption", type number}, {"incremental_wc_share_assumption", type number}, {"scenario", type text}, {"anchor_revenue", type number}, {"growth", type number}, {"operating_margin", type number}, {"revenue", type number}, {"operating_income", type number}, {"ocf_before_incremental_wc", type number}, {"capex", type number}, {"incremental_wc", type number}, {"cash_proxy", type number}, {"assumed_debt", type number}, {"interest_rate", type number}, {"interest_expense", type number}, {"operating_less_interest", type number}, {"classification", type text}}, "en-US")
in
    Typed
