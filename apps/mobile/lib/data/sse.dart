import 'dart:async';
import 'dart:convert';

/// One server-sent event: its name and its JSON data (D-358).
class SseEvent {
  final String event;
  final Map<String, dynamic> data;
  const SseEvent(this.event, this.data);
}

/// Reads a text/event-stream body line by line (the WHATWG event-stream format, as the API sends it: an `event:`
/// line, one or more `data:` lines, a blank line). Comments and unknown fields are skipped; an event whose data is
/// not a JSON object is dropped rather than guessed at.
Stream<SseEvent> parseSse(Stream<String> lines) async* {
  var event = 'message';
  final data = <String>[];
  SseEvent? take() {
    if (data.isEmpty) return null;
    final raw = data.join('\n');
    data.clear();
    final name = event;
    event = 'message';
    try {
      final decoded = jsonDecode(raw);
      return decoded is Map<String, dynamic> ? SseEvent(name, decoded) : null;
    } on FormatException {
      return null;
    }
  }

  await for (final line in lines) {
    if (line.isEmpty) {
      final e = take();
      if (e != null) yield e;
      event = 'message';
      continue;
    }
    if (line.startsWith(':')) continue;
    final colon = line.indexOf(':');
    final field = colon < 0 ? line : line.substring(0, colon);
    var value = colon < 0 ? '' : line.substring(colon + 1);
    if (value.startsWith(' ')) value = value.substring(1);
    if (field == 'event') event = value;
    if (field == 'data') data.add(value);
  }
  final e = take();
  if (e != null) yield e;
}

/// bytes -> lines, for parseSse
Stream<String> sseLines(Stream<List<int>> bytes) => bytes.transform(utf8.decoder).transform(const LineSplitter());
