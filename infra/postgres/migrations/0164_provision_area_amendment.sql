-- A province's own Act changes a section of a law the federation prints: the record of which section, where, by what.
--
-- Found 2 Jan 2027 (D-495, D-497). Khyber Pakhtunkhwa's 2020 Act rewrote sections 3, 6, 26 and 96 of the Code of Civil
-- Procedure for that province; Sindh rewrote parts of the Registration, Stamp, Arms and Anti-Terrorism Acts for itself.
-- The corpus holds both the federal print and the province's Act, and served the federal words for KP or Sindh with
-- nothing to say they had been changed there. The words of a section as a province has it are not built here: this
-- table records only that it was changed, so that a reader is told and can open the Act (docs/03b §1.1).
--
-- 1. provision_area_amendment: append-only, source-keyed like 0102 (a replay does not orphan it). The unit is named by
--    its relative path in the amended law; `effect` is what the clause does to it: changed, added_after (new units
--    follow it), or removed (a unit the unit-repeal rules of 0102 do not take, such as an Article of a Schedule).
-- 2. v_provision_area_amendment_current: the standing rows resolved to the active laws and provision, with the date
--    the change runs from (the amending Act's commencement, enactment, or 1 January of its year, as 0095).
--
-- Serving is unchanged: operative_provision does not read it. REVERSAL: drop the view, the functions, the table.
-- Governing contract: docs/03b §1.1, INV-4, INV-5; migrations 0095, 0102.

BEGIN;

SET LOCAL lock_timeout = '10s';

CREATE TABLE provision_area_amendment (
    id                           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    amended_observation_id       bigint NOT NULL REFERENCES source_observation(id) ON DELETE RESTRICT,
    amended_expression_ordinal   smallint NOT NULL CHECK (amended_expression_ordinal >= 0),
    amended_relative_path        text NOT NULL CHECK (amended_relative_path ~ '^[A-Za-z0-9_]+(\.[A-Za-z0-9_]+)*$'),
    amending_observation_id      bigint NOT NULL REFERENCES source_observation(id) ON DELETE RESTRICT,
    amending_expression_ordinal  smallint NOT NULL CHECK (amending_expression_ordinal >= 0),
    amending_source_block_id     bigint NOT NULL CHECK (amending_source_block_id > 0),
    amending_relative_path       text NOT NULL CHECK (btrim(amending_relative_path) <> ''),
    territory                    text NOT NULL CHECK (territory IN ('punjab', 'sindh', 'kp', 'balochistan')),
    effect                       text NOT NULL CHECK (effect IN ('changed', 'added_after', 'removed')),
    clause_text                  text NOT NULL CHECK (btrim(clause_text) <> ''),
    matched_title                text NOT NULL CHECK (btrim(matched_title) <> ''),
    matched_year                 smallint NOT NULL CHECK (matched_year BETWEEN 1800 AND 2100),
    assertion                    text NOT NULL CHECK (assertion IN ('recorded', 'withdrawn')),
    method                       text NOT NULL CHECK (btrim(method) <> ''),
    evidence                     jsonb NOT NULL CHECK (coalesce(jsonb_typeof(evidence) = 'object'
                                                        AND btrim(evidence->>'reviewer_type') <> '', false)),
    recorded_by                  text NOT NULL CHECK (btrim(recorded_by) <> ''),
    recorded_at                  timestamptz NOT NULL DEFAULT now(),
    CHECK ((amended_observation_id, amended_expression_ordinal)
           <> (amending_observation_id, amending_expression_ordinal))
);

CREATE INDEX provision_area_amendment_key
    ON provision_area_amendment (amended_observation_id, amended_expression_ordinal, amended_relative_path, territory,
                                 amending_observation_id, amending_expression_ordinal, amending_relative_path, effect,
                                 recorded_at DESC, id DESC);

CREATE FUNCTION check_provision_area_amendment() RETURNS trigger
LANGUAGE plpgsql SET search_path = public, pg_temp AS $$
BEGIN
    IF TG_OP <> 'INSERT' THEN
        RAISE EXCEPTION 'provision_area_amendment is append-only';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM source_observation WHERE id = NEW.amended_observation_id AND outcome = 'landed')
       OR NOT EXISTS (SELECT 1 FROM source_observation WHERE id = NEW.amending_observation_id AND outcome = 'landed') THEN
        RAISE EXCEPTION 'both observations must have landed';
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER provision_area_amendment_guard
BEFORE INSERT OR UPDATE OR DELETE ON provision_area_amendment
FOR EACH ROW EXECUTE FUNCTION check_provision_area_amendment();

CREATE TRIGGER provision_area_amendment_no_truncate
BEFORE TRUNCATE ON provision_area_amendment
FOR EACH STATEMENT EXECUTE FUNCTION check_provision_area_amendment();

COMMENT ON TABLE provision_area_amendment IS
  'Append-only: a province''s own Act changes a unit of a law held as the federation prints it, clause verbatim, unit '
  'by relative provision path. Told beside the unit; serving is unchanged. Migration 0164.';

CREATE VIEW v_provision_area_amendment_current AS
WITH latest AS (
    SELECT DISTINCT ON (amended_observation_id, amended_expression_ordinal, amended_relative_path, territory,
                        amending_observation_id, amending_expression_ordinal, amending_relative_path, effect) *
      FROM provision_area_amendment
     ORDER BY amended_observation_id, amended_expression_ordinal, amended_relative_path, territory,
              amending_observation_id, amending_expression_ordinal, amending_relative_path, effect,
              recorded_at DESC, id DESC)
SELECT l.*, amended.id AS amended_instrument_id, amending.id AS amending_instrument_id,
       p.id AS provision_id, p.path AS provision_path,
       coalesce(amending.commenced_on, amending.enacted_on, make_date(amending.year, 1, 1)) AS effective_from
  FROM latest l
  JOIN instrument amended ON amended.source_observation_id = l.amended_observation_id
                         AND amended.expression_ordinal = l.amended_expression_ordinal
                         AND amended.is_active AND amended.duplicate_of IS NULL
  JOIN instrument amending ON amending.source_observation_id = l.amending_observation_id
                          AND amending.expression_ordinal = l.amending_expression_ordinal
                          AND amending.is_active AND amending.duplicate_of IS NULL
  JOIN provision p ON p.instrument_id = amended.id AND p.is_active
                  AND subpath(p.path, 3)::text = l.amended_relative_path
 WHERE l.assertion = 'recorded';

GRANT SELECT ON provision_area_amendment, v_provision_area_amendment_current TO nizam_api;

COMMIT;
