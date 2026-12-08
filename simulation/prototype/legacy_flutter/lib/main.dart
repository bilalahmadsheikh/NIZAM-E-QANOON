import 'package:flutter/material.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'theme.dart';
import 'models/models.dart';
import 'services/agent_service.dart';
import 'services/voice_service.dart';
import 'engine/trial_engine.dart';
import 'screens/case_selection_screen.dart';
import 'screens/briefing_screen.dart';
import 'screens/courtroom_screen.dart';
import 'screens/verdict_screen.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(const NizamApp());
}

class NizamApp extends StatefulWidget {
  const NizamApp({super.key});
  @override
  State<NizamApp> createState() => _NizamAppState();
}

class _NizamAppState extends State<NizamApp> {
  bool _dark = false;

  @override
  void initState() {
    super.initState();
    _loadTheme();
  }

  Future<void> _loadTheme() async {
    final prefs = await SharedPreferences.getInstance();
    setState(() => _dark = prefs.getBool('nq_dark') ?? false);
  }

  Future<void> _toggleTheme() async {
    final prefs = await SharedPreferences.getInstance();
    setState(() => _dark = !_dark);
    await prefs.setBool('nq_dark', _dark);
  }

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Virtual Courtroom — Nizam-e-Qanoon',
      debugShowCheckedModeBanner: false,
      theme: buildTheme(Brightness.light),
      darkTheme: buildTheme(Brightness.dark),
      themeMode: _dark ? ThemeMode.dark : ThemeMode.light,
      home: AppShell(dark: _dark, onToggleTheme: _toggleTheme),
    );
  }
}

/// The main app shell: app bar + screen routing.
class AppShell extends StatefulWidget {
  final bool dark;
  final VoidCallback onToggleTheme;
  const AppShell({super.key, required this.dark, required this.onToggleTheme});
  @override
  State<AppShell> createState() => _AppShellState();
}

enum _Screen { select, brief, court, verdict }

class _AppShellState extends State<AppShell> {
  _Screen _screen = _Screen.select;
  String _lang = 'both'; // en | ur | both
  String? _caseId;
  String _side = 'defense';
  VerdictResult? _verdict;
  int _trialKey = 0;

  late final AgentService _agent;
  late final VoiceService _voice;
  TrialEngine? _engine;

  @override
  void initState() {
    super.initState();
    _agent = AgentService();
    _voice = VoiceService(_agent);
    _loadLang();
  }

  Future<void> _loadLang() async {
    final prefs = await SharedPreferences.getInstance();
    setState(() => _lang = prefs.getString('nq_lang') ?? 'both');
  }

  Future<void> _setLang(String lang) async {
    final prefs = await SharedPreferences.getInstance();
    setState(() => _lang = lang);
    await prefs.setString('nq_lang', lang);
  }

  void _begin(String caseId, String side) {
    setState(() { _caseId = caseId; _side = side; _screen = _Screen.brief; });
  }

  void _enterCourt() {
    _engine?.dispose();
    _engine = TrialEngine(side: _side, agent: _agent, voice: _voice);
    setState(() { _screen = _Screen.court; _trialKey++; });
  }

  void _onVerdict(VerdictResult result) {
    setState(() { _verdict = result; _screen = _Screen.verdict; });
  }

  void _retry() {
    _engine?.dispose();
    _engine = TrialEngine(side: _side, agent: _agent, voice: _voice);
    setState(() { _verdict = null; _screen = _Screen.court; _trialKey++; });
  }

  void _newCase() {
    _engine?.dispose();
    _engine = null;
    setState(() { _verdict = null; _caseId = null; _screen = _Screen.select; });
  }

  void _back() {
    switch (_screen) {
      case _Screen.brief:
        setState(() => _screen = _Screen.select);
        break;
      case _Screen.court:
        setState(() => _screen = _Screen.brief);
        break;
      case _Screen.verdict:
        setState(() => _screen = _Screen.select);
        break;
      default:
        break;
    }
  }

  @override
  void dispose() {
    _engine?.dispose();
    _voice.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: SafeArea(
        child: Column(children: [
          // App bar
          _AppBar(
            screen: _screen,
            lang: _lang,
            dark: widget.dark,
            onBack: _back,
            onSetLang: _setLang,
            onToggleTheme: widget.onToggleTheme,
          ),
          Expanded(child: _buildScreen()),
        ]),
      ),
    );
  }

  Widget _buildScreen() {
    switch (_screen) {
      case _Screen.select:
        return CaseSelectionScreen(lang: _lang, onBegin: _begin);
      case _Screen.brief:
        return BriefingScreen(lang: _lang, side: _side, onEnter: _enterCourt);
      case _Screen.court:
        return CourtroomScreen(
          key: ValueKey(_trialKey),
          lang: _lang,
          engine: _engine!,
          voice: _voice,
          onVerdict: _onVerdict,
        );
      case _Screen.verdict:
        return VerdictScreen(
          lang: _lang,
          side: _side,
          verdict: _verdict!,
          engine: _engine!,
          onRetry: _retry,
          onNewCase: _newCase,
        );
    }
  }
}

/// Green app bar with gavel, title, language toggle, and theme toggle.
class _AppBar extends StatelessWidget {
  final _Screen screen;
  final String lang;
  final bool dark;
  final VoidCallback onBack, onToggleTheme;
  final void Function(String) onSetLang;

  const _AppBar({
    required this.screen,
    required this.lang,
    required this.dark,
    required this.onBack,
    required this.onSetLang,
    required this.onToggleTheme,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
      decoration: BoxDecoration(
        gradient: const LinearGradient(begin: Alignment.topCenter, end: Alignment.bottomCenter,
            colors: [AppColors.greenLight, AppColors.green]),
        boxShadow: [
          const BoxShadow(color: AppColors.gold, offset: Offset(0, 2), blurRadius: 0),
          BoxShadow(color: Colors.black.withOpacity(0.1), blurRadius: 8),
        ],
      ),
      child: Row(children: [
        // Back or gavel
        if (screen != _Screen.select)
          _BarButton(icon: Icons.arrow_back, onTap: onBack)
        else
          Container(
            width: 38, height: 38,
            decoration: BoxDecoration(
              color: Colors.white.withOpacity(0.14),
              borderRadius: BorderRadius.circular(11),
              border: Border.all(color: Colors.white.withOpacity(0.25)),
            ),
            alignment: Alignment.center,
            child: const Icon(Icons.gavel, size: 20, color: Colors.white),
          ),
        const SizedBox(width: 12),
        // Title
        Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, mainAxisSize: MainAxisSize.min, children: [
          Text('Virtual Courtroom', style: AppType.serif(size: 18, color: Colors.white)),
          Directionality(textDirection: TextDirection.rtl,
              child: Text('مجازی عدالت', style: AppType.urdu(size: 13, color: Colors.white.withOpacity(0.9)))),
        ])),
        // Language toggle
        _LangToggle(lang: lang, onSet: onSetLang),
        const SizedBox(width: 8),
        // Theme toggle
        _BarButton(icon: dark ? Icons.wb_sunny : Icons.dark_mode, onTap: onToggleTheme),
      ]),
    );
  }
}

class _BarButton extends StatelessWidget {
  final IconData icon;
  final VoidCallback onTap;
  const _BarButton({required this.icon, required this.onTap});
  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      child: Container(
        width: 34, height: 34,
        decoration: BoxDecoration(
          color: Colors.white.withOpacity(0.12),
          borderRadius: BorderRadius.circular(10),
          border: Border.all(color: Colors.white.withOpacity(0.22)),
        ),
        alignment: Alignment.center,
        child: Icon(icon, size: 18, color: Colors.white),
      ),
    );
  }
}

class _LangToggle extends StatelessWidget {
  final String lang;
  final void Function(String) onSet;
  const _LangToggle({required this.lang, required this.onSet});
  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(2),
      decoration: BoxDecoration(
        color: Colors.black.withOpacity(0.18),
        borderRadius: BorderRadius.circular(9),
      ),
      child: Row(mainAxisSize: MainAxisSize.min, children: [
        _LangBtn(label: 'EN', active: lang == 'en', onTap: () => onSet('en')),
        _LangBtn(label: 'EN·UR', active: lang == 'both', onTap: () => onSet('both')),
        _LangBtn(label: 'اردو', active: lang == 'ur', onTap: () => onSet('ur'), urdu: true),
      ]),
    );
  }
}

class _LangBtn extends StatelessWidget {
  final String label;
  final bool active;
  final VoidCallback onTap;
  final bool urdu;
  const _LangBtn({required this.label, required this.active, required this.onTap, this.urdu = false});
  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 5),
        decoration: BoxDecoration(
          color: active ? AppColors.gold : Colors.transparent,
          borderRadius: BorderRadius.circular(7),
        ),
        child: Text(label, style: TextStyle(
          fontSize: 11.5, fontWeight: FontWeight.w700, letterSpacing: 0.4,
          color: active ? const Color(0xFF3A2C00) : Colors.white.withOpacity(0.7),
        )),
      ),
    );
  }
}
