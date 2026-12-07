-- 0157  A judgment citing the Offence of Zina (Enforcement of Hudood) Ordinance under any section is a sexual-offence
--       judgment (DECISION-LOG D-313).
--
-- Rule 3 (0128) marks a citation of the Ordinance's s.10 (zina-bil-jabr) as product policy, following PPC s.376A(1)'s
-- purpose for the same victims. Read 7 Dec 2026: a 1983 Federal Shariat Court judgment under s.16 (enticing away a
-- woman with intent to illicit intercourse) was marked family only (it cites the Muslim Family Laws Ordinance), so the
-- woman's name and every 'Mst.' name in its body were shown. The Ordinance's other offences (ss. 11, 12, 16: abduction
-- and enticing for a sexual purpose; zina itself) expose the same private facts. 13 released judgments cite the
-- Ordinance in a form that resolves without being marked. Over-marking only withholds names (D-131).

BEGIN;
INSERT INTO sensitive_category_rule (category, kind, pattern, labels, note, recorded_by) VALUES
 ('sexual_offence', 'law_cited', 'Offence of Zina', NULL,
  'the Zina Ordinance under any section: abduction, enticing and zina expose the same private facts as s.10 '
  '(product policy extension)', 'migration 0157');
COMMIT;
