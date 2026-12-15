let
    Source = Csv.Document(File.Contents(DataFolder & "\Companies.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Nulls = Table.ReplaceValue(Headers, "", null, Replacer.ReplaceValue, Table.ColumnNames(Headers)),
    Typed = Table.TransformColumnTypes(Nulls, {{"ticker", type text}, {"name", type text}, {"cik", type text}}, "en-US")
in
    Typed
