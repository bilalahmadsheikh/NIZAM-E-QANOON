-- 0155  A summary of a judgment read in sections names every section's run (S-6; D-295).
--
-- A judgment longer than one pass is summarised section by section (one INV-3 run each) and the verified sections are
-- joined with no further model call (nizam.domain.precedent.summary.combine). run_id stays the first section's run;
-- section_runs lists every section's run in reading order, so each joined claim can be replayed from the run that wrote
-- it (its claim id carries the section: S2-C4). Empty for a judgment read in one pass.

ALTER TABLE judgment_summary ADD COLUMN section_runs uuid[] NOT NULL DEFAULT '{}';
ALTER TABLE judgment_summary ADD CONSTRAINT judgment_summary_section_runs_lead
    CHECK (cardinality(section_runs) = 0 OR section_runs[1] = run_id);
