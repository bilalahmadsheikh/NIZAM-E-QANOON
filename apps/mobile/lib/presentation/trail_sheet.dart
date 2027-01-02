import 'package:flutter/material.dart';

/// "How this was found" (D-362, C3): the reply's trail, as the server built it from the records the answer's own
/// INV-3 record holds: the area and date, the law check's decision, the sections the answer was written from and
/// what was found but left out, the route, and the judgment search. Nothing here is the writer's.
void showTrail(BuildContext context, Map<String, dynamic> reply) {
  showModalBottomSheet<void>(
    context: context,
    isScrollControlled: true,
    showDragHandle: true,
    builder: (_) => DraggableScrollableSheet(
      expand: false,
      initialChildSize: .7,
      builder: (context, scroll) => ListView(
        controller: scroll,
        padding: const EdgeInsets.fromLTRB(24, 0, 24, 24),
        children: trailLines(reply).map((l) => _line(context, l)).toList(),
      ),
    ),
  );
}

Widget _line(BuildContext context, TrailLine l) {
  final theme = Theme.of(context);
  if (l.heading) {
    return Padding(
      padding: const EdgeInsets.only(top: 16, bottom: 4),
      child: Text(l.text, style: theme.textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w700)),
    );
  }
  return Padding(padding: const EdgeInsets.only(bottom: 4), child: Text(l.text, style: theme.textTheme.bodyMedium));
}

class TrailLine {
  final String text;
  final bool heading;
  const TrailLine(this.text, {this.heading = false});
}

String _pct(Object? x) => x is num ? '${(x * 100).toStringAsFixed(0)}%' : '—';

/// the sheet's lines, in reading order; a pure function so each line is tested against the trail it came from
List<TrailLine> trailLines(Map<String, dynamic> reply) {
  final t = reply['trail'] is Map ? reply['trail'] as Map : const {};
  final scope = reply['scope'] is Map ? reply['scope'] as Map : const {};
  final law = t['law'] is Map ? t['law'] as Map : const {};
  final out = <TrailLine>[const TrailLine('How this was found', heading: true)];
  final area = scope['all_areas'] == true ? 'every area (none chosen)' : '${scope['territory'] ?? 'federal law'}';
  out.add(TrailLine('The law as it stood on ${scope['as_of'] ?? '—'}, for $area.'));
  if (t['follow_up'] == true) {
    out.add(const TrailLine('Asked as a follow-up: the earlier question and the facts you gave were searched with it; '
        'nothing from the earlier answer was used.'));
  }
  // D-458: the English an Urdu or Roman Urdu question was also searched as, so the reader can see it was understood
  if ('${t['searched_in_english'] ?? ''}'.isNotEmpty) {
    out.add(TrailLine('Also searched in English, as: “${t['searched_in_english']}”'));
  }
  if ('${t['searched_in_law_words'] ?? ''}'.isNotEmpty) {
    out.add(TrailLine('Searched again in words a law would use: “${t['searched_in_law_words']}”'));
  }
  if (t['route'] == 'precedent') {
    final why = switch ('${t['route_why']}') {
      'case' => 'the question names a case',
      'judgments_on' => 'the question asks for judgments',
      _ => 'the question asks what a court decided',
    };
    out.add(TrailLine('Answered from judgments first, because $why.'));
  }
  out.add(const TrailLine('The law check', heading: true));
  if (law['decision'] == 'pass') {
    out.add(TrailLine(law['exact_citation'] == true
        ? 'Passed: the question cites the sections it asks about, and they were found exactly.'
        : 'Passed: the sections found scored ${_pct(law['p'])} against a bar of ${_pct(law['threshold'])}.'));
  } else {
    out.add(TrailLine('Not passed (${law['code'] ?? 'no code'}${law['stage'] == null ? '' : ', at ${law['stage']}'})'
        '${law['p'] is num ? ': the best sections scored ${_pct(law['p'])} against a bar of ${_pct(law['threshold'])}' : ''}. '
        'Nothing was written from them.'));
  }
  final used = (t['used'] as List?) ?? const [];
  if (used.isNotEmpty) {
    out.add(TrailLine('Written from ${used.length} ${used.length == 1 ? 'section' : 'sections'}', heading: true));
    for (final u in used) {
      out.add(TrailLine('${(u as Map)['citation']} (${'${u['role']}'.replaceAll('_', ' ')})'));
    }
  }
  final left = (t['left_out'] as List?) ?? const [];
  if (left.isNotEmpty) {
    out.add(const TrailLine('Found but left out', heading: true));
    for (final l in left) {
      out.add(TrailLine('${(l as Map)['count']}: ${l['why']}'));
    }
  }
  final p = t['precedent'] is Map ? t['precedent'] as Map : null;
  if (p != null) {
    out.add(const TrailLine('Judgments', heading: true));
    out.add(TrailLine(switch ('${p['outcome']}') {
      'joined' => '${p['judgments'] ?? p['kept'] ?? 0} passed the check and are shown with the answer.',
      'none' => 'None passed the check${p['candidates'] is num ? ' (${p['candidates']} looked at)' : ''}.',
      _ => 'The judgment search did not complete.',
    }));
    for (final c in (p['coverage'] as List?) ?? const []) {
      out.add(TrailLine('Searched: $c'));
    }
  }
  // D-366: each step's time, measured on this request
  final tm = t['timing_ms'] is Map ? t['timing_ms'] as Map : null;
  if (tm != null) {
    String sec(Object? ms) => ms is num ? '${(ms / 1000).toStringAsFixed(1)} s' : '—';
    out.add(const TrailLine('Time taken', heading: true));
    out.add(TrailLine([
      if (tm.containsKey('reading')) 'putting it into English ${sec(tm['reading'])}',
      'searching the law ${sec(tm['retrieve'])}',
      'the judgments ${sec(tm['precedent'])}',
      if (tm.containsKey('write_and_check')) 'writing and checking ${sec(tm['write_and_check'])}',
    ].join('; ')));
    out.add(TrailLine('In all ${sec(tm['total'])}.'));
  }
  if (t['request_id'] != null) out.add(TrailLine('Record: ${t['request_id']}'));
  return out;
}
