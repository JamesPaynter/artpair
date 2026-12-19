-- Full description text for the 1,199 corpus patents. Run once on 19 Dec 2026.
-- Billed 1.05 TB (two columns of the public table). Maximum bytes billed was set to 1.1 TiB.
-- The IN list is every publication_number in data/corpus.jsonl.gz, written as US-<pn>-<kind>,
-- for example 'US-8161295-B2'. It is left out here for length; rebuild it with:
--   python -c "from obf.ingest import load_corpus; print(', '.join(repr(f'US-{p.pn}-{p.kind}') for p in load_corpus('data/corpus.jsonl.gz')))"
-- Every later cut reads the result table, never the public table again.

CREATE TABLE `pyrphoros-tools.artpair.corpus_desc_full` AS
SELECT publication_number,
  (SELECT text FROM UNNEST(description_localized) WHERE language = 'en' LIMIT 1) AS description
FROM `patents-public-data.patents.publications`
WHERE publication_number IN (/* 1,199 publication numbers */);

-- Check run after the pull (79 MB scanned):
-- rows 1,199, distinct 1,199, empty 0, shortest description 9,105 characters.
SELECT COUNT(*) AS n, COUNT(DISTINCT publication_number) AS n_unique,
  COUNTIF(description IS NULL OR LENGTH(description) = 0) AS n_empty,
  MIN(LENGTH(description)) AS min_chars
FROM `pyrphoros-tools.artpair.corpus_desc_full`;
