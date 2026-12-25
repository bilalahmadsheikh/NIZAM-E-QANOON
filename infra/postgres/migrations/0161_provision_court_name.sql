-- 0161  The name the courts give what is done under a provision (DECISION-LOG D-420; D-418 finding F5).
--
-- CrPC s.498's heading is "Power to direct admission to bail or reduction of bail"; the courts call what is sought
-- under it "pre-arrest bail", and a reader asks for it by that name. The 8B reranker reads only the law's words, so
-- it never matched the question to the section (D-417: the encoder found s.498 at ranks 8-31, the reranker did not
-- lift it). This table holds the names, read from the judgments the corpus holds: the lowercase words right before a
-- resolved citation's connector ("pre-arrest bail under section 498"), kept only where they are distinctive of that
-- provision against the rest of its law, recur across judgments and courts, are not one judgment's template, and are
-- not already the provision's own words. Rebuilt whole by nizam.workers.court_names (BUILDER) after the judgment
-- relink; never edited by hand. The reranker reads them beside the law's words when NIZAM_RERANK_COURT_NAMES is on.
--
-- Not a citation and not law text (INV-1): never shown as the law, never given to the writer as a quotation.

BEGIN;

CREATE TABLE provision_court_name (
    provision_id      uuid        NOT NULL REFERENCES provision(id) ON DELETE CASCADE,
    phrase            text        NOT NULL CHECK (phrase ~ '^[a-z][a-z''\-]+( [a-z][a-z''\-]+){1,2}$'),
    judgments         integer     NOT NULL CHECK (judgments > 0),
    citing_judgments  integer     NOT NULL CHECK (citing_judgments >= judgments),
    courts            integer     NOT NULL CHECK (courts >= 2),
    lift              real        NOT NULL CHECK (lift > 0),
    sample_paragraphs uuid[]      NOT NULL CHECK (cardinality(sample_paragraphs) BETWEEN 1 AND 5),
    builder           text        NOT NULL CHECK (builder <> ''),
    built_at          timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (provision_id, phrase)
);

COMMENT ON TABLE provision_court_name IS
  'Derived (nizam.workers.court_names): the names courts give what is done under a provision, read from the words '
  'before resolved judgment citations; distinctive within the law, across judgments and courts. Read by the reranker '
  'only (NIZAM_RERANK_COURT_NAMES). Not law text, not a citation (INV-1). Migration 0161, D-420.';

COMMIT;
