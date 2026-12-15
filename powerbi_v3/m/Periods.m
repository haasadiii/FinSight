let
    Source = Csv.Document(File.Contents(DataFolder & "\Periods.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Nulls = Table.ReplaceValue(Headers, "", null, Replacer.ReplaceValue, Table.ColumnNames(Headers)),
    Typed = Table.TransformColumnTypes(Nulls, {{"period_key", type text}, {"ticker", type text}, {"fiscal_year", Int64.Type}, {"period_start", type date}, {"period_end", type date}, {"days", Int64.Type}, {"original_accession", type text}, {"original_filed", type date}}, "en-US")
in
    Typed
