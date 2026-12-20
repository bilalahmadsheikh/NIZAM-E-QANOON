import 'dart:math' as math;
import 'package:flutter/material.dart';

/// One step of an answer being made, as the stream reported it (D-358, D-398): a finished step says what it found
/// and how long it took; the step at work says what it is doing.
class ThinkingStep {
  final String label;
  final bool done;
  final int? secs;
  const ThinkingStep(this.label, {this.done = false, this.secs});
}

/// The steps so far, from the stream's events only: `found` (the sections that passed the gate), `precedent` (what the
/// judgment search found) and `writing` (the writer has been asked, with how many records). Each finished step carries
/// the seconds it took (`marks`: seconds from the question to each event). Nothing here reads the writer's text: the
/// answer is shown only after the checks pass it.
List<ThinkingStep> thinkingSteps(Map<String, dynamic>? found, Map<String, dynamic>? precedent,
    Map<String, dynamic>? writing,
    {Map<String, dynamic>? reading, Map<String, dynamic>? drafting, bool explaining = false,
    Map<String, int> marks = const {}}) {
  final steps = <ThinkingStep>[];
  var last = 0;
  int? took(String event) {
    final at = marks[event];
    if (at == null) return null;
    final s = at - last;
    last = at;
    return s < 0 ? 0 : s;
  }

  if (found != null) {
    final n = ((found['items'] as List?) ?? const []).length;
    steps.add(ThinkingStep(n == 1 ? '1 section passed the check' : '$n sections passed the check',
        done: true, secs: took('found')));
  }
  if (precedent != null) {
    final j = (precedent['judgments'] as num?)?.toInt() ?? 0;
    final judged = switch ('${precedent['outcome']}') {
      'joined' => j == 1 ? '1 judgment applies them' : '$j judgments apply them',
      'none' => 'No judgment applies them to a situation like this',
      _ => 'The judgment search did not complete',
    };
    steps.add(ThinkingStep(judged, done: true, secs: took('precedent')));
  }
  if (writing != null) {
    took('writing');
    final s = (writing['sections'] as num?)?.toInt() ?? 0;
    final j = (writing['judgments'] as num?)?.toInt() ?? 0;
    final from = [
      if (s > 0) s == 1 ? '1 section' : '$s sections',
      if (j > 0) j == 1 ? '1 judgment' : '$j judgments',
    ].join(' and ');
    final urdu = writing['language'] == 'ur' ? ', then in Urdu' : '';
    if (drafting == null && reading != null) {
      // D-399: the writer reads its sources before it writes a word; how far, from the server's own count
      final pct = (reading['percent'] as num?)?.toInt() ?? 0;
      steps.add(ThinkingStep(from.isEmpty ? 'Reading the sources ($pct%)' : 'Reading $from ($pct%)'));
    } else if (drafting != null) {
      steps.add(ThinkingStep(from.isEmpty ? 'Read the sources' : 'Read $from', done: true, secs: took('drafting')));
      final points = (drafting['points'] as num?)?.toInt() ?? 0;
      final words = (drafting['words'] as num?)?.toInt() ?? 0;
      final count = [
        if (points > 0) points == 1 ? 'point 1' : 'point $points',
        if (words > 0) words == 1 ? '1 word' : '$words words',
      ].join(' · ');
      if (explaining) {
        steps.add(ThinkingStep(points == 1 ? 'Wrote and checked 1 point' : 'Wrote and checked $points points',
            done: true, secs: took('explaining')));
        steps.add(const ThinkingStep('Explaining it in Urdu'));
      } else {
        steps.add(ThinkingStep(count.isEmpty ? 'Writing the answer' : 'Writing the answer: $count'));
      }
    } else {
      steps.add(ThinkingStep(from.isEmpty ? 'Writing the answer$urdu' : 'Writing the answer from $from$urdu'));
    }
  } else if (found != null) {
    steps.add(const ThinkingStep('Searching the judgments that apply them'));
  } else {
    steps.add(const ThinkingStep('Searching the law'));
  }
  return steps;
}

/// What the reader sees while an answer is being made: the finished steps, each ticked with its time, and the step at
/// work beside a moving mark and the seconds since the question. Reduced motion stills the mark and the label.
class ThinkingIndicator extends StatefulWidget {
  final List<ThinkingStep> steps;
  final int secs;
  final bool writing;
  const ThinkingIndicator(this.steps, this.secs, {super.key, this.writing = false});
  @override
  State<ThinkingIndicator> createState() => _ThinkingIndicatorState();
}

class _ThinkingIndicatorState extends State<ThinkingIndicator> with SingleTickerProviderStateMixin {
  late final AnimationController _c = AnimationController(vsync: this, duration: const Duration(milliseconds: 1400));

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (MediaQuery.disableAnimationsOf(context)) {
      _c.stop();
      _c.value = 0;
    } else if (!_c.isAnimating) {
      _c.repeat();
    }
  }

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final small = theme.textTheme.bodySmall;
    final accent = theme.colorScheme.secondary;           // brass-deep on parchment, brass on dark
    final still = MediaQuery.disableAnimationsOf(context);
    final done = [for (final s in widget.steps) if (s.done) s];
    final now = widget.steps.lastWhere((s) => !s.done, orElse: () => widget.steps.last);
    return Semantics(
      liveRegion: true,
      label: '${now.label}, ${widget.secs} seconds',
      child: ExcludeSemantics(
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          for (final s in done)
            Padding(
              padding: const EdgeInsets.only(bottom: 6),
              child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Icon(Icons.check, size: 16, color: accent),
                const SizedBox(width: 10),
                Expanded(child: Text(s.label, style: small)),
                if (s.secs != null) Text('${s.secs}s', style: small),
              ]),
            ),
          Row(children: [
            SizedBox(width: 16, height: 16, child: _Dots(_c, accent, still)),
            const SizedBox(width: 10),
            Expanded(
              child: AnimatedBuilder(
                animation: _c,
                builder: (_, child) => Opacity(
                    opacity: still ? 1 : .62 + .38 * (0.5 + 0.5 * math.cos(_c.value * 2 * math.pi)), child: child),
                child: Text('${now.label}…', style: theme.textTheme.bodyMedium?.copyWith(fontWeight: FontWeight.w600)),
              ),
            ),
            Text('${widget.secs}s', style: small),
          ]),
          if (widget.writing)
            Padding(
              padding: const EdgeInsets.only(left: 26, top: 4),
              child: Text('Every sentence is checked against the law before it is shown.', style: small),
            ),
        ]),
      ),
    );
  }
}

/// three small marks rising in turn; still under reduced motion
class _Dots extends StatelessWidget {
  final Animation<double> a;
  final Color color;
  final bool still;
  const _Dots(this.a, this.color, this.still);
  @override
  Widget build(BuildContext context) => AnimatedBuilder(
        animation: a,
        builder: (_, __) => Row(mainAxisAlignment: MainAxisAlignment.spaceBetween, children: [
          for (var i = 0; i < 3; i++)
            Transform.translate(
              offset: Offset(0, still ? 0 : -3 * math.max(0, math.sin((a.value - i / 6) * 2 * math.pi))),
              child: Container(
                  width: 4, height: 4, decoration: BoxDecoration(color: color, shape: BoxShape.circle)),
            ),
        ]),
      );
}
