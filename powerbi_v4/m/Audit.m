let
    Source = Csv.Document(File.Contents(DataFolder & "\Audit.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Nulls = Table.ReplaceValue(Headers, "", null, Replacer.ReplaceValue, Table.ColumnNames(Headers)),
    Typed = Table.TransformColumnTypes(Nulls, {{"audit_key", type text}, {"period_key", type text}, {"ticker", type text}, {"fiscal_year", Int64.Type}, {"period_end", type date}, {"procedure", type text}, {"assertion", type text}, {"status", type text}, {"observed", type number}, {"threshold", type number}, {"rationale", type text}, {"evidence_ids", type text}, {"review_status", type text}, {"reviewer", type text}, {"review_notes", type text}}, "en-US")
in
    Typed
