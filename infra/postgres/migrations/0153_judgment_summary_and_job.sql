-- 0153  Stored judgment summaries and the durable job queue (docs/07 §11; docs/JUDGMENT-SUMMARY.md S-5; D-293).
--
-- A judgment summary takes no user input: its inputs are a released judgment and the pipeline. So it is generated once
-- per (judgment, packet, pipeline), verified, stored, and read by everyone, like the precomputed explainers of docs/05.
-- What changes with the day it is read -- each law's status now, later history, authority for a forum -- is never
-- stored here: the reader computes those records live (summary_records, D-291).
--
--   job               docs/07 §11's queue, columns as specified there. Work is leased with FOR UPDATE SKIP LOCKED,
--                     heartbeated and retried within max_attempts for provider faults only (docs/07: no quality-failure
--                     retry loop). actor_id NULL is system work with no user content (a summary); payload_ciphertext is
--                     for user content and is NULL for it. One open job per (kind, input_digest): enqueueing is
--                     idempotent.
--   judgment_summary  the outcome of one summary run: verified (its verified blocks and the records' citations for the
--                     handles they cite), incomplete (the summary gate's reasons) or failure (T0 / provider code). Each
--                     row names its INV-3 run (generation_run, 0151) and the packet digest it read, so a judgment
--                     re-read since (another packet) is not served an old summary. Append-only.
--
-- No foreign key reaches the corpus (as 0151: a stored artefact outlives a prune of retired revisions; judgments are
-- partitioned); judgment_id and decided_on are kept as values.

CREATE TABLE job (
    id                  uuid        PRIMARY KEY DEFAULT gen_random_uuid(),
    kind                text        NOT NULL CHECK (kind IN ('judgment_summary')),
    actor_id            uuid,
    scope_json          jsonb       NOT NULL,
    input_digest        char(64)    NOT NULL CHECK (input_digest ~ '^[0-9a-f]{64}$'),
    payload_ciphertext  bytea,
    status              text        NOT NULL DEFAULT 'queued'
                                    CHECK (status IN ('queued', 'leased', 'succeeded', 'failed', 'dead')),
    priority            smallint    NOT NULL DEFAULT 0,
    attempts            int         NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    max_attempts        int         NOT NULL DEFAULT 3 CHECK (max_attempts >= 1),
    available_at        timestamptz NOT NULL DEFAULT now(),
    lease_owner         text,
    lease_until         timestamptz,
    heartbeat_at        timestamptz,
    result_ref          text,
    error_code          text,
    created_at          timestamptz NOT NULL DEFAULT now(),
    finished_at         timestamptz,
    CHECK ((status = 'leased') = (lease_owner IS NOT NULL AND lease_until IS NOT NULL)),
    CHECK ((status IN ('succeeded', 'failed', 'dead')) = (finished_at IS NOT NULL)),
    CHECK (status <> 'succeeded' OR result_ref IS NOT NULL),
    CHECK (status NOT IN ('failed', 'dead') OR error_code IS NOT NULL),
    CHECK (kind <> 'judgment_summary' OR (actor_id IS NULL AND payload_ciphertext IS NULL))
);
CREATE UNIQUE INDEX ux_job_open_input ON job (kind, input_digest) WHERE status IN ('queued', 'leased');
CREATE INDEX ix_job_ready ON job (priority DESC, available_at) WHERE status = 'queued';
CREATE INDEX ix_job_lease ON job (lease_until) WHERE status = 'leased';
-- a later job kind carries a user's content (docs/07 §10): deny by default until L6 identity adds its policies (as 0151)
ALTER TABLE job ENABLE ROW LEVEL SECURITY;
ALTER TABLE job FORCE ROW LEVEL SECURITY;

CREATE TABLE judgment_summary (
    id              uuid        PRIMARY KEY DEFAULT gen_random_uuid(),
    judgment_id     uuid        NOT NULL,
    decided_on      date        NOT NULL,
    pipeline_key    text        NOT NULL,
    packet_digest   char(64)    NOT NULL CHECK (packet_digest ~ '^[0-9a-f]{64}$'),
    run_id          uuid        NOT NULL UNIQUE REFERENCES generation_run (id),
    job_id          uuid        REFERENCES job (id),
    outcome         text        NOT NULL CHECK (outcome IN ('verified', 'incomplete', 'failure')),
    blocks          jsonb,
    citations       jsonb,
    dropped         jsonb       NOT NULL DEFAULT '[]',
    reasons         jsonb       NOT NULL DEFAULT '[]',
    failure_code    text,
    created_at      timestamptz NOT NULL DEFAULT now(),
    CHECK ((outcome = 'verified') = (blocks IS NOT NULL AND citations IS NOT NULL)),
    CHECK ((outcome = 'failure') = (failure_code IS NOT NULL))
);
CREATE INDEX ix_judgment_summary_lookup ON judgment_summary (judgment_id, pipeline_key, packet_digest, created_at DESC);

CREATE FUNCTION judgment_summary_append_only() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION '% on judgment_summary refused: a stored summary is append-only (D-293)', TG_OP;
END $$;
CREATE TRIGGER judgment_summary_append_only BEFORE UPDATE OR DELETE ON judgment_summary
    FOR EACH ROW EXECUTE FUNCTION judgment_summary_append_only();
