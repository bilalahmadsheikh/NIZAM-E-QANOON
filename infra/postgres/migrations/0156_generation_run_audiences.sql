-- 0156  The reader's audience on a recorded run (D-308): citizen, lawyer, judge or student. The levels recorded before
--       D-308 (plain, professional) stay valid: those runs replay with the prompt they were compiled with.

ALTER TABLE generation_run DROP CONSTRAINT generation_run_reading_level_check;
ALTER TABLE generation_run ADD CONSTRAINT generation_run_reading_level_check
    CHECK (reading_level IN ('citizen', 'lawyer', 'judge', 'student', 'plain', 'professional'));
