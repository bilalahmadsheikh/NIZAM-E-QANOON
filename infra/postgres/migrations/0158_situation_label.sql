-- 0158  The situation judge's labels, kept once read (DECISION-LOG D-391; D-284 the gate; D-390 the variation).
--
-- The situation gate asks the writer's base model, greedy and schema-bound, whether a judgment decides a case like
-- the asker's. A border judgment's label changes from one run to the next (D-388: 3 of 29; D-390: 1 of 56 between two
-- runs with nothing changed, the same in turn and together), so the same question could show other judgments on
-- another day. Each label the judge reads is kept here; a later ask with the same judge input reuses it, so a
-- question always gets the judgments its first reading chose until the prompt or the judge changes.
--
--   input_sha256   sha256 of [the prompt's sha256, the judge model, the exact user text the judge read (question,
--                  court, opening paragraphs, matched paragraph)]: the key. The user's words are NOT stored, only
--                  this digest (docs/11 data classification)
--   prompt_sha256  the calibrated prompt (situation.prompt_sha256), so a changed prompt never reuses a label
--   judge_model    the served judge alias, as the calibration names it
--   judgment_id    which judgment was read (a value, no foreign key: labels outlive a prune, as in 0151)
--   label          as the judge read it
--
-- The first read wins: rows are inserted ON CONFLICT DO NOTHING and read back, so two first reads at once agree.
-- Append-only like the INV-3 record (0151): UPDATE is refused; DELETE only inside a transaction that sets
-- nzq.erasure = 'approved'. Anonymous requests write nothing here (docs/11): the caller passes no memo for them.
-- Row-level security is FORCED with no policy, as for 0151, until L6 adds identity and its policies.

BEGIN;

CREATE TABLE situation_label (
    input_sha256    char(64)    PRIMARY KEY CHECK (input_sha256 ~ '^[0-9a-f]{64}$'),
    prompt_sha256   char(64)    NOT NULL CHECK (prompt_sha256 ~ '^[0-9a-f]{64}$'),
    judge_model     text        NOT NULL CHECK (judge_model <> ''),
    judgment_id     uuid        NOT NULL,
    label           text        NOT NULL CHECK (label IN ('same_situation', 'related', 'unrelated')),
    read_at         timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX situation_label_judgment ON situation_label (judgment_id);

CREATE TRIGGER situation_label_append_only BEFORE UPDATE OR DELETE ON situation_label
    FOR EACH ROW EXECUTE FUNCTION generation_record_append_only();

ALTER TABLE situation_label ENABLE ROW LEVEL SECURITY;
ALTER TABLE situation_label FORCE ROW LEVEL SECURITY;

COMMENT ON TABLE situation_label IS
    'D-391: the situation judge''s label per exact judge input, kept once read so a question gets the same judgments';

COMMIT;
