/// Whether this build may talk to [address] (D-467; docs/11 §6): https anywhere, and plain http only to the phone itself or
/// to a machine on the same private network, which is how the app is run in development. A build pointed at a public
/// server without https would send a person's legal question in the clear, so it refuses to start instead.
bool serverAddressAllowed(String address) {
  final uri = Uri.tryParse(address);
  if (uri == null || uri.host.isEmpty) return false;
  if (uri.scheme == 'https') return true;
  if (uri.scheme != 'http') return false;
  final host = uri.host.toLowerCase();
  if (host == 'localhost' || host == '::1') return true;
  final parts = host.split('.').map(int.tryParse).toList();
  if (parts.length != 4 || parts.any((p) => p == null || p < 0 || p > 255)) return false;
  final a = parts[0]!, b = parts[1]!;
  return a == 10 || a == 127 || (a == 172 && b >= 16 && b <= 31) || (a == 192 && b == 168);
}
