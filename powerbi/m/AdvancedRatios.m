let
    Source = Csv.Document(File.Contents(DataFolder & "\AdvancedRatios.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Nulls = Table.ReplaceValue(Headers, "", null, Replacer.ReplaceValue, Table.ColumnNames(Headers)),
    Typed = Table.TransformColumnTypes(Nulls, {{"ratio_key", type text}, {"period_key", type text}, {"ticker", type text}, {"period_end", type date}, {"metric", type text}, {"value", type number}, {"unit", type text}, {"formula", type text}, {"status", type text}, {"reason", type text}, {"evidence_ids", type text}}, "en-US")
in
    Typed
