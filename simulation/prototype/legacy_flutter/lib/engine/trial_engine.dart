import 'package:flutter/foundation.dart';
import '../models/models.dart';
import '../data/cases.dart';
import '../services/agent_service.dart';
import '../services/voice_service.dart';

/// Script step types that drive the courtroom flow.
enum StepKind { speaker, input, witnessStep, roundMarker, verdict }

class ScriptStep {
  final StepKind kind;
  final Speaker? who;       // speaker steps
  final String? phase;      // opening, substantive, probing, cross, closing, etc.
  final String? key;        // scripted fallback key (openingIntro, witnessCall, …)
  final int? round;         // roundMarker
  final bool canObject;
  const ScriptStep({
    required this.kind,
    this.who,
    this.phase,
    this.key,
    this.round,
    this.canObject = false,
  });
}

/// The pre-built script for Case 1 (mirrors the JS SCRIPT array).
const List<ScriptStep> kScript = [
  ScriptStep(kind: StepKind.speaker, who: Speaker.judge, phase: 'opening', key: 'openingIntro'),
  ScriptStep(kind: StepKind.speaker, who: Speaker.opponent, phase: 'opening'),
  ScriptStep(kind: StepKind.input, round: 1),
  ScriptStep(kind: StepKind.speaker, who: Speaker.judge, phase: 'opening'),
  ScriptStep(kind: StepKind.roundMarker, round: 2),
  ScriptStep(kind: StepKind.input, round: 2),
  ScriptStep(kind: StepKind.speaker, who: Speaker.opponent, phase: 'substantive'),
  ScriptStep(kind: StepKind.speaker, who: Speaker.judge, phase: 'substantive'),
  ScriptStep(kind: StepKind.roundMarker, round: 3),
  ScriptStep(kind: StepKind.input, round: 3),
  ScriptStep(kind: StepKind.speaker, who: Speaker.opponent, phase: 'probing'),
  ScriptStep(kind: StepKind.speaker, who: Speaker.judge, phase: 'probing'),
  ScriptStep(kind: StepKind.roundMarker, round: 4),
  ScriptStep(kind: StepKind.speaker, who: Speaker.judge, phase: 'witnessCall', key: 'witnessCall'),
  ScriptStep(kind: StepKind.witnessStep, round: 4),
  ScriptStep(kind: StepKind.speaker, who: Speaker.opponent, phase: 'cross'),
  ScriptStep(kind: StepKind.input, round: 4, canObject: true),
  ScriptStep(kind: StepKind.speaker, who: Speaker.judge, phase: 'cross', canObject: true),
  ScriptStep(kind: StepKind.roundMarker, round: 5),
  ScriptStep(kind: StepKind.speaker, who: Speaker.judge, phase: 'closing', key: 'closing'),
  ScriptStep(kind: StepKind.input, round: 5),
  ScriptStep(kind: StepKind.speaker, who: Speaker.opponent, phase: 'closing'),
  ScriptStep(kind: StepKind.speaker, who: Speaker.judge, phase: 'deliberate', key: 'deliberate'),
  ScriptStep(kind: StepKind.verdict),
];

/// Court session modes that determine which UI is shown.
enum CourtMode { boot, thinking, play, input, witnessInput, roundCard, objection, verdictPending }

/// The main courtroom state machine. Drives the round-by-round flow,
/// talks to the AgentService, and notifies the UI on every state change.
class TrialEngine extends ChangeNotifier {
  final String side;          // 'defense' | 'prosecution'
  final AgentService agent;
  final VoiceService voice;

  TrialEngine({required this.side, required this.agent, required this.voice});

  // ---- observable state ----
  int ptr = 0;
  int round = 1;
  CourtMode mode = CourtMode.boot;
  DialogueLine? currentLine;
  String? thinkingMessage;
  Speaker? thinkingWho;
  RoundDef? roundCardDef;
  String? scoreToast;           // Strong | Moderate | Weak | Concession
  bool witnessActive = false;
  int witnessQuestions = 0;
  int witnessConcessions = 0;
  bool shaking = false;         // objection screen-shake
  bool objectionFlash = false;

  // ---- internal tracking ----
  final List<String> _transcript = [];
  final List<String> _userArgs = [];
  final List<String> _witnessHistory = [];
  String _lastZara = '';
  String? _lastScore;
  bool _objected = false;
  bool _repeated = false;

  String get sideLabel => side == 'defense' ? 'Defence' : 'Prosecution';
  RoundDef get currentRound => kRounds[round - 1];
  String get transcriptText => _transcript.length > 8
      ? _transcript.sublist(_transcript.length - 8).join('\n')
      : _transcript.join('\n');
  String get fullTranscript => _transcript.join('\n');

  // ---- run ----

  Future<void> start() async {
    ptr = 0;
    round = 1;
    _transcript.clear();
    _userArgs.clear();
    _witnessHistory.clear();
    await _runStep();
  }

  Future<void> _runStep() async {
    if (ptr >= kScript.length) return;
    final step = kScript[ptr];

    // round markers: update round, advance
    if (step.kind == StepKind.roundMarker) {
      if (step.round != null) round = step.round!;
      ptr++;
      notifyListeners();
      await _runStep();
      return;
    }

    // verdict
    if (step.kind == StepKind.verdict) {
      mode = CourtMode.verdictPending;
      thinkingMessage = 'The Court is composing the order…';
      thinkingWho = Speaker.judge;
      notifyListeners();
      return; // caller (screen) will request verdict via getVerdict()
    }

    // player input
    if (step.kind == StepKind.input) {
      if (step.round != null) round = step.round!;
      mode = CourtMode.input;
      notifyListeners();
      return;
    }

    // witness examination
    if (step.kind == StepKind.witnessStep) {
      witnessActive = true;
      witnessQuestions = 0;
      witnessConcessions = 0;
      _witnessHistory.clear();
      mode = CourtMode.thinking;
      thinkingWho = Speaker.witness;
      thinkingMessage = '${kCase1.witness.name} takes the stand and is sworn…';
      notifyListeners();

      await Future.delayed(const Duration(milliseconds: 1100));
      final reply = await agent.witness(
        side: side,
        question: 'Introduce yourself to the Court.',
        history: '',
        witnessId: kCase1.witness.id,
        intro: true,
      );
      final text = reply.text.isNotEmpty
          ? reply.text
          : 'I am ${kCase1.witness.name}, ${kCase1.witness.role}. I am ready to answer counsel\'s questions.';
      _pushTranscript('WITNESS (${kCase1.witness.name})', text);
      _witnessHistory.add('WITNESS: $text');

      currentLine = DialogueLine(
        who: Speaker.witness,
        expr: reply.expr,
        text: text,
        textUr: reply.textUr,
      );
      mode = CourtMode.play;
      _speakLine(text, 'witness');
      notifyListeners();
      return;
    }

    // speaker step (judge / opponent)
    if (step.kind == StepKind.speaker) {
      final who = step.who!;
      mode = CourtMode.thinking;
      thinkingWho = who;
      thinkingMessage = who == Speaker.judge
          ? 'The Court is considering the submission…'
          : 'Opposing counsel is consulting her brief…';
      notifyListeners();

      await Future.delayed(Duration(milliseconds: who == Speaker.judge ? 950 : 1150));

      AgentReply reply;
      final userArg = _userArgs.isNotEmpty ? _userArgs.last : '';

      if (who == Speaker.opponent) {
        reply = await agent.opponent(
          side: side,
          round: round,
          phase: step.phase ?? 'substantive',
          userArg: userArg,
          transcript: transcriptText,
        );
        if (reply.score != null && reply.score!.isNotEmpty) {
          _lastScore = reply.score;
          _flashScore(reply.score!);
        }
        _lastZara = reply.text;
      } else {
        // judge — structural beats are scripted on the backend; live reactions for the rest
        reply = await agent.judge(
          side: side,
          round: round,
          phase: step.phase ?? 'substantive',
          userArg: userArg,
          zaraText: _lastZara,
          transcript: transcriptText,
          repeated: _repeated,
        );
        _objected = false;
        _repeated = false;
      }

      final label = who == Speaker.judge ? 'JUDGE' : 'OPPOSING COUNSEL';
      _pushTranscript(label, reply.text);

      currentLine = DialogueLine(
        who: who,
        expr: reply.expr,
        text: reply.text,
        textUr: reply.textUr,
        citations: reply.citations,
      );
      mode = CourtMode.play;
      _speakLine(reply.text, who == Speaker.judge ? 'judge' : 'opponent');
      notifyListeners();
    }
  }

  // ---- user actions ----

  /// Called when the user taps the dialogue box (advance / skip typewriter).
  void advance() {
    if (mode != CourtMode.play) return;

    // witness lines loop back to questioning
    if (witnessActive && currentLine?.who == Speaker.witness) {
      mode = CourtMode.witnessInput;
      notifyListeners();
      return;
    }

    // show round transition card if entering a new round
    ptr++;
    if (ptr < kScript.length) {
      final next = kScript[ptr];
      if (next.kind == StepKind.roundMarker && next.round != null && next.round! > 1) {
        round = next.round!;
        roundCardDef = kRounds[round - 1];
        mode = CourtMode.roundCard;
        notifyListeners();
        Future.delayed(const Duration(milliseconds: 1700), () {
          roundCardDef = null;
          currentLine = null;
          ptr++; // skip past the round marker
          notifyListeners();
          _runStep();
        });
        return;
      }
    }

    currentLine = null;
    notifyListeners();
    _runStep();
  }

  /// Player submits an argument (text input or transcribed voice).
  Future<void> submitArgument(String text, {bool forceObject = false}) async {
    if (text.trim().isEmpty && !forceObject) return;
    final txt = text.trim().isEmpty ? 'My Lord, I object.' : text.trim();
    final objecting = forceObject || RegExp(r'object', caseSensitive: false).hasMatch(txt);

    // repetition check
    final curWords = txt.toLowerCase().split(RegExp(r'\s+')).where((w) => w.length > 3).toSet();
    _repeated = _userArgs.any((prev) {
      final prevWords = prev.toLowerCase().split(RegExp(r'\s+')).where((w) => w.length > 3).toList();
      if (prevWords.isEmpty) return false;
      final hits = prevWords.where((w) => curWords.contains(w)).length;
      return hits / prevWords.length > 0.55;
    });
    _userArgs.add(txt);
    _objected = objecting;
    _pushTranscript('YOU ($sideLabel)', txt);

    if (objecting) {
      mode = CourtMode.objection;
      objectionFlash = true;
      shaking = true;
      notifyListeners();
      await Future.delayed(const Duration(milliseconds: 1500));
      objectionFlash = false;
      shaking = false;
    }

    // show the player's line in the dialogue box
    currentLine = DialogueLine(who: Speaker.player, text: txt);
    mode = CourtMode.play;
    notifyListeners();
  }

  /// Player asks the witness a question.
  Future<void> askWitness(String question) async {
    _pushTranscript('DEFENCE Q', question);
    _witnessHistory.add('COUNSEL: $question');
    witnessQuestions++;

    mode = CourtMode.thinking;
    thinkingWho = Speaker.witness;
    thinkingMessage = 'The witness considers the question…';
    notifyListeners();

    await Future.delayed(const Duration(milliseconds: 1050));

    final reply = await agent.witness(
      side: side,
      question: question,
      history: _witnessHistory.length > 8
          ? _witnessHistory.sublist(_witnessHistory.length - 8).join('\n')
          : _witnessHistory.join('\n'),
      witnessId: kCase1.witness.id,
    );

    final text = reply.text.isNotEmpty
        ? reply.text
        : 'I can only testify to what the record and the science show, counsel.';
    if (reply.conceded) witnessConcessions++;
    _pushTranscript('WITNESS (${kCase1.witness.name})', text);
    _witnessHistory.add('WITNESS: $text');

    if (reply.conceded) _flashScore('Concession');

    currentLine = DialogueLine(
      who: Speaker.witness,
      expr: reply.expr,
      text: text,
      textUr: reply.textUr,
    );
    mode = CourtMode.play;
    _speakLine(text, 'witness');
    notifyListeners();
  }

  /// End witness examination.
  void endWitnessExamination() {
    witnessActive = false;
    final note = witnessConcessions > 0
        ? '(The witness conceded $witnessConcessions point(s).)'
        : '(The witness conceded nothing of substance.)';
    _pushTranscript('THE COURT', 'Defence concludes examination. $note');
    currentLine = null;
    ptr++;
    notifyListeners();
    _runStep();
  }

  /// Get the verdict from the backend.
  Future<VerdictResult> getVerdict() async {
    return agent.verdict(side: side, transcript: fullTranscript);
  }

  /// Get the scorecard from the backend.
  Future<Scorecard> getScorecard() async {
    return agent.scorecard(side: side, transcript: fullTranscript);
  }

  // ---- helpers ----

  void _pushTranscript(String label, String text) {
    _transcript.add('$label: $text');
  }

  void _flashScore(String score) {
    scoreToast = score;
    notifyListeners();
    Future.delayed(const Duration(milliseconds: 2600), () {
      scoreToast = null;
      notifyListeners();
    });
  }

  Future<void> _speakLine(String text, String voiceKey) async {
    try {
      await voice.speak(text, voiceKey);
    } catch (_) {
      // voice is best-effort; don't crash the trial
    }
  }
}
