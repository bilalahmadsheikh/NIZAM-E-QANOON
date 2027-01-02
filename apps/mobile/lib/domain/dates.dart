const _monthNames = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

const _monthsInFull = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
const _days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];

/// '2027-03-15' -> 'Monday, 15 March 2027'
String longDate(String iso) {
  final d = DateTime.tryParse(iso);
  return d == null ? iso : '${_days[d.weekday - 1]}, ${d.day} ${_monthsInFull[d.month - 1]} ${d.year}';
}

/// '2026-12-16' -> '16 Dec 2026'; anything else as given
String humanDate(String iso) {
  final m = RegExp(r'^(\d{4})-(\d{2})-(\d{2})').firstMatch(iso);
  if (m == null) return iso;
  return '${int.parse(m[3]!)} ${_monthNames[int.parse(m[2]!) - 1]} ${m[1]}';
}
