class Turn {
  const Turn(this.speaker, this.text);
  final String speaker;
  final String text;
  Map<String, String> toJson() => {'speaker': speaker, 'text': text};
}

class AgentResult {
  const AgentResult({required this.speaker, required this.text, this.banner});
  final String speaker;
  final String text;
  final String? banner;
}

class FeedbackItem {
  const FeedbackItem({
    required this.quote,
    required this.issue,
    required this.explanation,
    required this.reference,
    required this.improvement,
  });
  final String quote;
  final String issue;
  final String explanation;
  final String reference;
  final String improvement;
}

class RubricItem {
  const RubricItem({
    required this.criterion,
    required this.score,
    required this.explanation,
    required this.nextStep,
  });
  final String criterion;
  final int score;
  final String explanation;
  final String nextStep;
}

class ScorecardResult {
  const ScorecardResult({required this.items, required this.rubric});
  final List<FeedbackItem> items;
  final List<RubricItem> rubric;
}

class RoundSpec {
  const RoundSpec(this.id, this.title, this.instruction);
  final String id;
  final String title;
  final String instruction;
}

const rounds = [
  RoundSpec(
    'opening',
    'Opening and relief',
    'State your appearance, position, and precise relief requested.',
  ),
  RoundSpec(
    'grounds',
    'Grounds of appeal',
    'Address the decisive evidentiary weaknesses and the standing burden.',
  ),
  RoundSpec(
    'bench',
    'Questions from the bench',
    'Answer directly and connect the fixed record to the legal standard.',
  ),
  RoundSpec(
    'response_rebuttal',
    'State response and rebuttal',
    'Meet the opposing submission without adding evidence to the record.',
  ),
  RoundSpec(
    'closing_order',
    'Closing and appellate order',
    'Close concisely and request relief available under section 423 CrPC.',
  ),
];
