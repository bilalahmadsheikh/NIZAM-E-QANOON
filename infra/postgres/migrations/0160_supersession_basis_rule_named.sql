-- 0160  The supersession basis rule, one rule under one name (DECISION-LOG D-420; follows 0159).
--
-- 0159 dropped instrument_supersession_basis_check and added the widened rule under that name, but 0089 had named
-- the rule instrument_supersession_basis, so the old three-basis rule stayed and refused 'later_law_records_expiry'.
-- Every check rule that lists the bases is dropped, whatever its name, and the four-basis rule is added once, under
-- 0089's name. The evidence rule 0159 added (instrument_supersession_expiry_evidence) is untouched.

BEGIN;

DO $$
DECLARE c record;
BEGIN
    FOR c IN SELECT conname FROM pg_constraint WHERE conrelid = 'instrument_supersession'::regclass AND contype = 'c'
              AND pg_get_constraintdef(oid) ~ 'same_title_successor_act' LOOP
        EXECUTE format('ALTER TABLE instrument_supersession DROP CONSTRAINT %I', c.conname);
    END LOOP;
END $$;
ALTER TABLE instrument_supersession ADD CONSTRAINT instrument_supersession_basis
    CHECK (basis IN ('act_text_names_ordinance', 'same_title_successor_act', 'supersession_clause',
                     'later_law_records_expiry'));

COMMIT;
