import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:http/http.dart' as http;
import 'package:open_filex/open_filex.dart';
import 'package:path_provider/path_provider.dart';

import '../data/courtroom_installer.dart';
import '../data/courtroom_launcher.dart';
import '../design/components.dart';
import '../design/theme.dart';
import '../state/library_state.dart';
import 'nomosphere_motion.dart';

/// D-421 (owner): the Simulation tab is the way into Nomosphere, the 3D courtroom, which is its own Android app.
/// Installed: one button opens it. Not installed: the same button downloads it from the Nizam server, checks it
/// against the server's sha256, and hands it to Android's installer, which asks the reader to confirm. The text
/// hearing that stood here before is gone (owner).
final courtroomInstallerProvider = Provider<CourtroomInstaller>((ref) {
  final client = http.Client();
  ref.onDispose(client.close);
  return CourtroomInstaller(client, apiBaseUrl);
});

/// Where the tab stands; one button follows it.
enum CourtroomStep { checking, installed, update, offer, unavailable, downloading, install, notAndroid }

class SimulationScreen extends ConsumerStatefulWidget {
  /// tests pass their own: whether this is Android, what the device holds, and how a file is installed
  final bool? android;
  final Future<CourtroomOnDevice> Function()? onDevice;
  final Future<bool> Function(String path)? installFile;
  final Future<Directory> Function()? downloads;
  const SimulationScreen({super.key, this.android, this.onDevice, this.installFile, this.downloads});
  @override
  ConsumerState<SimulationScreen> createState() => _SimulationState();
}

class _SimulationState extends ConsumerState<SimulationScreen> with WidgetsBindingObserver {
  CourtroomStep _step = CourtroomStep.checking;
  CourtroomRelease? _release;
  CourtroomOnDevice _device = CourtroomOnDevice.absent;
  String? _note;
  File? _file;
  int _received = 0, _total = 0;

  bool get _android => widget.android ?? Platform.isAndroid;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    WidgetsBinding.instance.addPostFrameCallback((_) => _check());
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    super.dispose();
  }

  /// back from Android's installer (or anywhere else): look again, so a finished install shows as installed
  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed && _step != CourtroomStep.downloading) _check();
  }

  Future<void> _check() async {
    if (!_android) {
      setState(() => _step = CourtroomStep.notAndroid);
      return;
    }
    final device = await (widget.onDevice ?? courtroomOnDevice)();
    CourtroomRelease? release;
    String? note;
    try {
      release = await ref.read(courtroomInstallerProvider).release();
    } on CourtroomInstallFailure catch (e) {
      note = device.installed ? null : e.message;
    }
    if (!mounted) return;
    setState(() {
      _device = device;
      _release = release;
      _note = note;
      final newer = release != null && release.available && release.versionCode != null &&
          (device.versionCode ?? 0) < release.versionCode!;
      if (device.installed) {
        _step = newer ? CourtroomStep.update : CourtroomStep.installed;
      } else if (_file != null && release?.available == true) {
        _step = CourtroomStep.install;          // downloaded and checked; the reader has not confirmed Android's prompt
      } else {
        _step = release?.available == true ? CourtroomStep.offer : CourtroomStep.unavailable;
      }
    });
  }

  Future<void> _open() async {
    if (!await openCourtroom() && mounted) {
      setState(() => _note = 'The courtroom app could not be opened. If it was just removed, install it again.');
      _check();
    }
  }

  Future<void> _download() async {
    final release = _release;
    if (release == null || !release.available) return;
    setState(() {
      _step = CourtroomStep.downloading;
      _note = null;
      _received = 0;
      _total = release.size ?? 0;
    });
    try {
      final dir = await (widget.downloads ?? getTemporaryDirectory)();
      final file = await ref.read(courtroomInstallerProvider).download(release, dir, (got, total) {
        if (mounted) {
          setState(() {
            _received = got;
            _total = total;
          });
        }
      });
      if (!mounted) return;
      setState(() {
        _file = file;
        _step = CourtroomStep.install;
      });
      await _install();
    } on CourtroomInstallFailure catch (e) {
      if (!mounted) return;
      setState(() {
        _note = e.message;
        _step = _device.installed ? CourtroomStep.update : CourtroomStep.offer;
      });
    }
  }

  Future<void> _install() async {
    final file = _file;
    if (file == null) return;
    final started = await (widget.installFile ?? _androidInstaller)(file.path);
    if (!started && mounted) {
      setState(() => _note = 'Android did not open its installer. Allow this app to install apps when Android asks, '
          'then tap Install again.');
    }
  }

  static Future<bool> _androidInstaller(String path) async =>
      (await OpenFilex.open(path, type: 'application/vnd.android.package-archive')).type == ResultType.done;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return LibraryScaffold(
      title: 'Simulation',
      selected: 3,
      showScope: false,
      body: ListView(
        padding: const EdgeInsets.fromLTRB(24, 20, 24, 120),
        children: [
          ClipRRect(
            borderRadius: BorderRadius.circular(20),
            child: const AspectRatio(aspectRatio: 16 / 10, child: NomosphereMotion()),
          ),
          const SizedBox(height: 24),
          Text('NOMOSPHERE',
              style: TextStyle(color: theme.colorScheme.secondary, fontSize: 11, letterSpacing: 1.7, fontWeight: FontWeight.w700)),
          const SizedBox(height: 8),
          Text('Argue a case in a courtroom',
              style: theme.textTheme.headlineSmall?.copyWith(fontFamily: 'Spectral', fontWeight: FontWeight.w600)),
          const SizedBox(height: 20),
          // the one action first, above the fold on a phone; what it is follows
          ..._action(context),
          if (_note != null) ...[
            const SizedBox(height: 16),
            Notice(_note!, icon: Icons.info_outline),
          ],
          const SizedBox(height: 24),
          const Text('Examine the witness, object when the other side oversteps, and close your case. The judgment turns on how '
              'you fought it, and the law it cites is read from the Nizam library.',
              style: TextStyle(fontSize: 15, height: 1.55)),
          const SizedBox(height: 28),
          _heading(context, 'Two trials to take'),
          for (final (title, about) in _trials)
            Padding(
              padding: const EdgeInsets.only(top: 12),
              child: Container(
                padding: const EdgeInsets.fromLTRB(16, 14, 16, 14),
                decoration: BoxDecoration(
                  color: theme.colorScheme.surface,
                  borderRadius: BorderRadius.circular(16),
                  border: Border.all(color: theme.colorScheme.outline),
                ),
                child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                  Text(title, style: const TextStyle(fontFamily: 'Spectral', fontSize: 18, height: 1.3)),
                  const SizedBox(height: 4),
                  Text(about, style: const TextStyle(fontSize: 14, height: 1.45)),
                ]),
              ),
            ),
          const SizedBox(height: 28),
          _heading(context, 'Choose your part'),
          for (final (icon, part, what) in _parts)
            Padding(
              padding: const EdgeInsets.only(top: 14),
              child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Icon(icon, size: 22, color: theme.colorScheme.secondary),
                const SizedBox(width: 14),
                Expanded(
                  child: Text.rich(TextSpan(children: [
                    TextSpan(text: '$part. ', style: const TextStyle(fontWeight: FontWeight.w700)),
                    TextSpan(text: what),
                  ]), style: const TextStyle(fontSize: 14.5, height: 1.45)),
                ),
              ]),
            ),
          const SizedBox(height: 28),
          _heading(context, 'As short or as long as you like'),
          const SizedBox(height: 8),
          const Text('One witness, two, or all four. The court speaks the mix of Urdu and English heard in Pakistani courts, or only '
              'one of them if you choose. You can type or speak.', style: TextStyle(fontSize: 14.5, height: 1.5)),
          const SizedBox(height: 24),
          Text('The people and the cases are fictional. This is practice, not legal advice.', style: theme.textTheme.bodySmall),
        ],
      ),
    );
  }

  /// The trials the courtroom holds, in its own words (simulation/legal/cases, D-466).
  static const _trials = [
    ('The State v. Ahmed Khan', 'Murder, Lahore. No one saw the stabbing: the case is a chain of circumstances and one '
        'identification in the dark.'),
    ('The State v. Rashid Iqbal', 'Narcotics. Parcels of charas under the floor of a van, and a driver who says he did not know.'),
    ('The State v. Danish Saleem', 'Online blackmail, Lahore. A teacher\'s pictures on a false profile, and a number in a repair '
        'boy\'s name.'),
  ];
  static const _parts = [
    (Icons.shield_outlined, 'Defence counsel', 'Find the gaps in the evidence and keep your client safe from it.'),
    (Icons.account_balance_outlined, 'State counsel', 'Prove the charge, and protect your witness.'),
    (Icons.gavel_outlined, 'The Judge', 'Rule on objections, hear both sides, then decide and give your reasons.'),
  ];

  Widget _heading(BuildContext context, String text) => Semantics(
      header: true, child: Text(text, style: Theme.of(context).textTheme.titleLarge?.copyWith(fontFamily: 'Spectral')));

  List<Widget> _action(BuildContext context) {
    final small = Theme.of(context).textTheme.bodySmall;
    final release = _release;
    switch (_step) {
      case CourtroomStep.checking:
        return [const _CourtButton(label: 'Checking this device…', icon: Icons.hourglass_empty)];
      case CourtroomStep.installed:
        return [_CourtButton(label: 'Enter the courtroom', icon: Icons.gavel_outlined, onPressed: _open)];
      case CourtroomStep.update:
        return [
          _CourtButton(label: 'Enter the courtroom', icon: Icons.gavel_outlined, onPressed: _open),
          const SizedBox(height: 10),
          OutlinedButton.icon(
            onPressed: _download,
            icon: const Icon(Icons.system_update_alt),
            label: Text('Update to ${release?.version ?? 'the newest version'} · ${release?.sizeLabel ?? ''}'),
          ),
        ];
      case CourtroomStep.offer:
        return [
          _CourtButton(label: 'Install Nomosphere · ${release?.sizeLabel ?? ''}', icon: Icons.download_outlined,
              onPressed: _download),
          const SizedBox(height: 8),
          Text('Downloaded from the Nizam server and checked before Android asks you to confirm the install.', style: small),
        ];
      case CourtroomStep.downloading:
        final fraction = _total > 0 ? (_received / _total).clamp(0.0, 1.0) : null;
        return [
          const _CourtButton(label: 'Downloading Nomosphere…', icon: Icons.downloading),
          const SizedBox(height: 12),
          LinearProgressIndicator(value: fraction),
          const SizedBox(height: 6),
          Text(_total > 0
              ? '${(_received / 1048576).toStringAsFixed(0)} of ${(_total / 1048576).toStringAsFixed(0)} MB'
              : '${(_received / 1048576).toStringAsFixed(0)} MB', style: small),
        ];
      case CourtroomStep.install:
        return [
          _CourtButton(label: 'Install', icon: Icons.install_mobile, onPressed: _install),
          const SizedBox(height: 8),
          Text('Downloaded and checked. Confirm the install when Android asks.', style: small),
        ];
      case CourtroomStep.unavailable:
        return [
          const _CourtButton(label: 'Not available yet', icon: Icons.schedule_outlined),
          const SizedBox(height: 8),
          Text('The courtroom app is not on the Nizam server yet. Try again later.', style: small),
          TextButton(onPressed: _check, child: const Text('Check again')),
        ];
      case CourtroomStep.notAndroid:
        return [
          const _CourtButton(label: 'Android only', icon: Icons.phone_android),
          const SizedBox(height: 8),
          Text('Nomosphere runs as its own app on Android phones.', style: small),
        ];
    }
  }
}

/// The tab's one large control: pine with a brass edge, 56 high (docs/12: 52 preferred, a one-pixel inner highlight)
class _CourtButton extends StatelessWidget {
  final String label;
  final IconData icon;
  final VoidCallback? onPressed;
  const _CourtButton({required this.label, required this.icon, this.onPressed});
  @override
  Widget build(BuildContext context) => SizedBox(
        height: 56,
        child: FilledButton.icon(
          style: FilledButton.styleFrom(
            backgroundColor: Stamp.pine,
            foregroundColor: Stamp.parchment,
            disabledBackgroundColor: Stamp.pine.withValues(alpha: .55),
            disabledForegroundColor: Stamp.parchment.withValues(alpha: .85),
            shape: RoundedRectangleBorder(
              borderRadius: BorderRadius.circular(14),
              side: const BorderSide(color: Stamp.brass, width: 1),
            ),
            shadowColor: Stamp.pine.withValues(alpha: .35),
            elevation: onPressed == null ? 0 : 3,
            textStyle: const TextStyle(fontFamily: 'Karla', fontSize: 16, fontWeight: FontWeight.w700),
          ),
          onPressed: onPressed,
          icon: Icon(icon),
          label: Text(label),
        ),
      );
}
