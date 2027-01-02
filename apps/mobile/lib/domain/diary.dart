/// D-480: the reader's own dates: the next hearing, and the last day to file. Kept on the phone and nowhere else.
library;

import 'dart:convert';

enum DateKind {
  hearing('Hearing'),
  lastDay('Last day to file');

  final String label;
  const DateKind(this.label);
}

class DiaryDate {
  /// told apart by the moment it was added; never shown
  final int id;
  final DateKind kind;
  final String title, where, note;

  /// 'YYYY-MM-DD': a day, with no time zone that could move it
  final String day;
  const DiaryDate({required this.id, required this.kind, required this.title, required this.day, this.where = '', this.note = ''});

  DiaryDate on(String newDay) => DiaryDate(id: id, kind: kind, title: title, day: newDay, where: where, note: note);

  Map<String, Object> toJson() => {'id': id, 'kind': kind.name, 'title': title, 'day': day, 'where': where, 'note': note};

  static DiaryDate fromJson(Map<String, dynamic> j) => DiaryDate(
        id: j['id'] as int,
        kind: DateKind.values.byName(j['kind'] as String),
        title: j['title'] as String,
        day: j['day'] as String,
        where: j['where'] as String? ?? '',
        note: j['note'] as String? ?? '',
      );
}

String dayOf(DateTime d) => '${d.year.toString().padLeft(4, '0')}-${d.month.toString().padLeft(2, '0')}-${d.day.toString().padLeft(2, '0')}';

/// whole days from [today] to [day]; negative once it has passed. Counted in UTC so a clock change never makes a short day.
int daysUntil(String day, DateTime today) {
  final d = DateTime.parse(day);
  return DateTime.utc(d.year, d.month, d.day).difference(DateTime.utc(today.year, today.month, today.day)).inDays;
}

List<DiaryDate> readDiary(String? words) =>
    words == null || words.isEmpty ? const [] : [for (final j in jsonDecode(words) as List) DiaryDate.fromJson(j as Map<String, dynamic>)];

String writeDiary(List<DiaryDate> dates) => jsonEncode([for (final d in dates) d.toJson()]);

/// what is coming, soonest first; what has passed, latest first
({List<DiaryDate> coming, List<DiaryDate> past}) inOrder(List<DiaryDate> dates, DateTime today) {
  final all = [...dates]..sort((a, b) => a.day == b.day ? a.id.compareTo(b.id) : a.day.compareTo(b.day));
  return (
    coming: [for (final d in all) if (daysUntil(d.day, today) >= 0) d],
    past: [for (final d in all.reversed) if (daysUntil(d.day, today) < 0) d],
  );
}
