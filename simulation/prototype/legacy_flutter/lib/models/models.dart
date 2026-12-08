/// Data models for the Virtual Courtroom — ports of the shapes used in data.js.

class CaseSummary {
  final String id, icon, title, titleUr, kindUr, category, catKey, difficulty, desc, descUr;
  final bool playable;
  const CaseSummary({
    required this.id,
    required this.icon,
    required this.title,
    required this.titleUr,
    required this.kindUr,
    required this.category,
    required this.catKey,
    required this.difficulty,
    required this.desc,
    required this.descUr,
    required this.playable,
  });
}

class TimelineEvent {
  final String date, text;
  const TimelineEvent(this.date, this.text);
}

class Party {
  final String role, name, note;
  const Party(this.role, this.name, this.note);
}

class Statute {
  final String name, section, prov;
  const Statute(this.name, this.section, this.prov);
}

class Evidence {
  final String item, type, strength; // type: Physical|Documentary|Testimonial
  const Evidence(this.item, this.type, this.strength);
}

class CourtHeader {
  final String court, jurisdiction, number;
  const CourtHeader(this.court, this.jurisdiction, this.number);
}

class Witness {
  final String id, img, name, role, nameUr, roleUr, forSide, brief;
  const Witness({
    required this.id,
    required this.img,
    required this.name,
    required this.role,
    required this.nameUr,
    required this.roleUr,
    required this.forSide,
    required this.brief,
  });
}

class CaseDetail {
  final String id;
  final CourtHeader courtHeader;
  final String factsSummary, factsSummaryUr;
  final List<TimelineEvent> timeline;
  final List<Party> parties;
  final List<Statute> law;
  final List<Evidence> evidence;
  final List<String> strategy;
  final List<String> keyPrecedents;
  final Witness witness;
  const CaseDetail({
    required this.id,
    required this.courtHeader,
    required this.factsSummary,
    required this.factsSummaryUr,
    required this.timeline,
    required this.parties,
    required this.law,
    required this.evidence,
    required this.strategy,
    required this.keyPrecedents,
    required this.witness,
  });
}

class RoundDef {
  final int n;
  final String title, titleUr, phase;
  const RoundDef(this.n, this.title, this.titleUr, this.phase);
}

/// Who is speaking / what kind of dialogue line this is.
enum Speaker { judge, opponent, witness, player }

/// A single line shown in the dialogue box.
class DialogueLine {
  final Speaker who;
  final String expr; // expression key (e.g. neutral, questioning, arguing…)
  final String text;
  final String? textUr;
  final List<Citation> citations;
  const DialogueLine({
    required this.who,
    this.expr = 'neutral',
    required this.text,
    this.textUr,
    this.citations = const [],
  });
}

class Citation {
  final String ref, note;
  const Citation(this.ref, this.note);
}

/// Verdict result from the agent backend.
class VerdictResult {
  final String outcome; // conviction | acquittal
  final String text;
  final String? textUr;
  const VerdictResult({required this.outcome, required this.text, this.textUr});
}

/// One metered score on the in-chambers scorecard.
class ScoreItem {
  final int score;
  final String note;
  const ScoreItem(this.score, this.note);
}

class Scorecard {
  final ScoreItem legal, precedent, persuasion, procedure;
  final int total;
  final String grade, overall, zara;
  const Scorecard({
    required this.legal,
    required this.precedent,
    required this.persuasion,
    required this.procedure,
    required this.total,
    required this.grade,
    required this.overall,
    required this.zara,
  });
}
