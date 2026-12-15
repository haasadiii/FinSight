let
    Source = Csv.Document(File.Contents(DataFolder & "\AnomalyIndicators.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Nulls = Table.ReplaceValue(Headers, "", null, Replacer.ReplaceValue, Table.ColumnNames(Headers)),
    Typed = Table.TransformColumnTypes(Nulls, {{"anomaly_key", type text}, {"period_key", type text}, {"ticker", type text}, {"period_end", type date}, {"metric", type text}, {"value", type number}, {"prior_count", Int64.Type}, {"prior_median", type number}, {"mad", type number}, {"status", type text}, {"evidence_ids", type text}, {"note", type text}}, "en-US")
in
    Typed
