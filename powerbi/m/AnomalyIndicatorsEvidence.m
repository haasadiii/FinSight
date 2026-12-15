let
    Source = Csv.Document(File.Contents(DataFolder & "\AnomalyIndicatorsEvidence.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Nulls = Table.ReplaceValue(Headers, "", null, Replacer.ReplaceValue, Table.ColumnNames(Headers)),
    Typed = Table.TransformColumnTypes(Nulls, {{"anomaly_key", type text}, {"fact_id", type text}}, "en-US")
in
    Typed
