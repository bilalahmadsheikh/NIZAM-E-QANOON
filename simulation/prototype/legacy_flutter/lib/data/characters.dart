/// Maps character expression keys to asset image paths.

const Map<String, String> kJudgeExprs = {
  'neutral': 'assets/img/judge-neutral.png',
  'questioning': 'assets/img/judge-questioning.png',
  'pleased': 'assets/img/judge-impressed.png',
  'impressed': 'assets/img/judge-impressed.png',
  'displeased': 'assets/img/judge-displeased.png',
  'amused': 'assets/img/judge-amused.png',
  'verdict': 'assets/img/judge-verdict.png',
};

const Map<String, String> kZaraExprs = {
  'neutral': 'assets/img/zara-confident.png',
  'confident': 'assets/img/zara-confident.png',
  'arguing': 'assets/img/zara-arguing.png',
  'cross': 'assets/img/zara-cross.png',
  'conceding': 'assets/img/zara-conceding.png',
  'finalblow': 'assets/img/zara-confident.png',
  'thinking': 'assets/img/zara-conceding.png',
};

const Map<String, String> kWitnessExprs = {
  'neutral': 'assets/img/wit-forensic.png',
  'nervous': 'assets/img/wit-forensic.png',
  'firm': 'assets/img/wit-forensic.png',
  'conceding': 'assets/img/wit-forensic.png',
};

String judgeAsset(String expr) => kJudgeExprs[expr] ?? kJudgeExprs['neutral']!;
String zaraAsset(String expr) => kZaraExprs[expr] ?? kZaraExprs['neutral']!;
String witnessAsset(String expr) => kWitnessExprs[expr] ?? kWitnessExprs['neutral']!;
