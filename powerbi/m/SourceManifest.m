let
    Source = Csv.Document(File.Contents(DataFolder & "\SourceManifest.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Nulls = Table.ReplaceValue(Headers, "", null, Replacer.ReplaceValue, Table.ColumnNames(Headers)),
    Typed = Table.TransformColumnTypes(Nulls, {{"source_url", type text}, {"sha256", type text}, {"bytes", Int64.Type}, {"transport", type text}, {"expected_hash_verified", type text}}, "en-US")
in
    Typed
