let
    Source = Csv.Document(File.Contents(DataFolder & "\Reconciliation.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Nulls = Table.ReplaceValue(Headers, "", null, Replacer.ReplaceValue, Table.ColumnNames(Headers)),
    Typed = Table.TransformColumnTypes(Nulls, {{"period_key", type text}, {"ticker", type text}, {"period_end", type date}, {"metric", type text}, {"unit", type text}, {"v2_value", type number}, {"v3_value", type number}, {"delta", type number}, {"status", type text}, {"investigation", type text}, {"v2_fact_id", type text}, {"v2_accession", type text}, {"v2_label", type text}, {"v2_url", type text}, {"v3_fact_id", type text}, {"v3_accession", type text}, {"v3_concept", type text}, {"v3_url", type text}, {"matching_candidate_ids", type text}, {"eligible_candidate_count", Int64.Type}, {"distinct_scope_candidate_ids", type text}}, "en-US")
in
    Typed
