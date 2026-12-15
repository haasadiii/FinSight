let
    Source = Csv.Document(File.Contents(DataFolder & "\Facts.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Nulls = Table.ReplaceValue(Headers, "", null, Replacer.ReplaceValue, Table.ColumnNames(Headers)),
    Typed = Table.TransformColumnTypes(Nulls, {{"period_key", type text}, {"ticker", type text}, {"fiscal_year", Int64.Type}, {"period_end", type date}, {"metric", type text}, {"statement", type text}, {"unit", type text}, {"value", type number}, {"fact_id", type text}, {"status", type text}, {"accession", type text}, {"filing_url", type text}, {"source_location", type text}}, "en-US")
in
    Typed
