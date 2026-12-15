let
    Source = Csv.Document(File.Contents(DataFolder & "\Evidence.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Nulls = Table.ReplaceValue(Headers, "", null, Replacer.ReplaceValue, Table.ColumnNames(Headers)),
    Typed = Table.TransformColumnTypes(Nulls, {{"fact_id", type text}, {"ticker", type text}, {"metric", type text}, {"concept", type text}, {"reported_value", type text}, {"reported_unit", type text}, {"normalized_value", type number}, {"accession", type text}, {"filed", type date}, {"filing_url", type text}, {"source_url", type text}, {"source_location", type text}, {"source_type", type text}, {"source_sha256", type text}}, "en-US")
in
    Typed
