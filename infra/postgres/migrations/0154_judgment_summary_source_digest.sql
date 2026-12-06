-- 0154  A stored summary is found by what the writer read, not by the day it was read (D-293).
--
-- packet_digest (0153) covers every packet fact, among them each cited provision's status_now as at the day the packet
-- was built. The writer never sees status_now (it is not a model fact; the reader shows it live from records), so a law
-- repealed after a summary was made changes the packet digest without changing anything the summary rests on. Readers
-- therefore find a summary by source_digest: the judgment's paragraphs (key and text) and the cited provisions (key and
-- the versions read), in order. packet_digest stays, for the INV-3 record. The table is empty when this runs.

ALTER TABLE judgment_summary ADD COLUMN source_digest char(64) NOT NULL CHECK (source_digest ~ '^[0-9a-f]{64}$');
DROP INDEX ix_judgment_summary_lookup;
CREATE INDEX ix_judgment_summary_lookup ON judgment_summary (judgment_id, pipeline_key, source_digest, created_at DESC);
