import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import 'models.dart';
import 'services/agent_service.dart';
import 'session_controller.dart';
import 'theme.dart';

void main() => runApp(const CourtroomApp());

class CourtroomApp extends StatelessWidget {
  const CourtroomApp({super.key, this.agent});
  final AgentGateway? agent;

  @override
  Widget build(BuildContext context) => MaterialApp(
    title: 'Nizam-e-Qanoon: Nomosphere',
    debugShowCheckedModeBanner: false,
    theme: courtroomTheme(),
    home: CaseSelectionScreen(agent: agent ?? AgentService()),
  );
}

class CaseSelectionScreen extends StatelessWidget {
  const CaseSelectionScreen({required this.agent, super.key});
  final AgentGateway agent;

  void _brief(BuildContext context, String side) => Navigator.of(context).push(
    MaterialPageRoute(
      builder: (_) => BriefingScreen(side: side, agent: agent),
    ),
  );

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: const _CourtAppBar(subtitle: 'Evidence-grounded advocacy practice'),
    body: Center(
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 1050),
        child: ListView(
          padding: const EdgeInsets.all(24),
          children: [
            LayoutBuilder(
              builder: (context, constraints) {
                final compact = constraints.maxWidth < 760;
                final copy = Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const _Pill('FICTIONAL EDUCATIONAL CASE'),
                    const SizedBox(height: 14),
                    Text(
                      'Ahmed Khan v. The State',
                      style: Theme.of(context).textTheme.headlineMedium,
                    ),
                    const SizedBox(height: 8),
                    const Text(
                      'Lahore High Court | Criminal Appellate Jurisdiction\nCriminal Appeal No. 247/2026',
                    ),
                    const SizedBox(height: 18),
                    const Text(
                      'Argue whether a circumstantial-evidence conviction under section 302 PPC can stand when material links remain disputed.',
                      style: TextStyle(fontSize: 16, height: 1.5),
                    ),
                  ],
                );
                final art = ClipRRect(
                  borderRadius: BorderRadius.circular(18),
                  child: SizedBox(
                    height: 240,
                    child: Image.asset(
                      'assets/img/scene-bench.png',
                      fit: BoxFit.cover,
                    ),
                  ),
                );
                return Card(
                  clipBehavior: Clip.antiAlias,
                  child: Padding(
                    padding: const EdgeInsets.all(22),
                    child: compact
                        ? Column(
                            children: [art, const SizedBox(height: 20), copy],
                          )
                        : Row(
                            children: [
                              Expanded(child: copy),
                              const SizedBox(width: 26),
                              Expanded(child: art),
                            ],
                          ),
                  ),
                );
              },
            ),
            const SizedBox(height: 12),
            const _ScopeNotice(),
            const SizedBox(height: 16),
            Text(
              'Choose your appearance',
              style: Theme.of(context).textTheme.titleLarge,
            ),
            const SizedBox(height: 8),
            Wrap(
              spacing: 12,
              runSpacing: 12,
              children: [
                FilledButton.icon(
                  onPressed: () => _brief(context, 'appellant'),
                  icon: const Icon(Icons.balance),
                  label: const Padding(
                    padding: EdgeInsets.symmetric(vertical: 14),
                    child: Text('Counsel for the Appellant'),
                  ),
                ),
                OutlinedButton.icon(
                  onPressed: () => _brief(context, 'state'),
                  icon: const Icon(Icons.account_balance),
                  label: const Padding(
                    padding: EdgeInsets.symmetric(vertical: 14),
                    child: Text('Counsel for the State / Respondent'),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 24),
            const Text(
              'Educational research prototype - not legal advice and not a validated institutional examination tool.',
              textAlign: TextAlign.center,
              style: TextStyle(color: Colors.black54),
            ),
          ],
        ),
      ),
    ),
  );
}

class BriefingScreen extends StatelessWidget {
  const BriefingScreen({required this.side, required this.agent, super.key});
  final String side;
  final AgentGateway agent;

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: const _CourtAppBar(subtitle: 'Case briefing'),
    body: Center(
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 900),
        child: ListView(
          padding: const EdgeInsets.all(22),
          children: [
            Text(
              'Your brief: ${side == 'appellant' ? 'Appellant' : 'State / Respondent'}',
              style: Theme.of(context).textTheme.headlineMedium,
            ),
            const SizedBox(height: 12),
            const _BriefCard(
              icon: Icons.fact_check,
              title: 'Fixed record',
              body:
                  'Ahmed Khan was convicted under section 302 PPC. There is no eyewitness. The disputed chain includes motive, broad-area CDR evidence, an unidentified dark sedan, and challenged recovery evidence.',
            ),
            const _BriefCard(
              icon: Icons.rule,
              title: 'Controlling question and burden',
              body:
                  'The State retains the burden to prove a complete, unbroken circumstantial chain beyond reasonable doubt. The appeal tests whether material weaknesses create reasonable doubt.',
            ),
            const _BriefCard(
              icon: Icons.menu_book,
              title: 'Packet authorities',
              body:
                  'Section 302 PPC; section 423 CrPC; Articles 117 and 122 Qanun-e-Shahadat Order; Naveed Asghar v. State (PLD 2021 SC 600); Asia Bibi v. State (PLD 2019 SC 64); Raja Khurram Ali Khan v. Tayyaba Bibi (PLD 2020 SC 146).',
            ),
            const _ScopeNotice(),
            const SizedBox(height: 14),
            FilledButton.icon(
              onPressed: () => Navigator.of(context).push(
                MaterialPageRoute(
                  builder: (_) => SessionScreen(side: side, agent: agent),
                ),
              ),
              icon: const Icon(Icons.meeting_room),
              label: const Padding(
                padding: EdgeInsets.symmetric(vertical: 14),
                child: Text('Enter appellate courtroom'),
              ),
            ),
          ],
        ),
      ),
    ),
  );
}

class SessionScreen extends StatefulWidget {
  const SessionScreen({required this.side, required this.agent, super.key});
  final String side;
  final AgentGateway agent;

  @override
  State<SessionScreen> createState() => _SessionScreenState();
}

class _SessionScreenState extends State<SessionScreen> {
  final _text = TextEditingController();
  final _scroll = ScrollController();
  late final SessionController session;

  @override
  void initState() {
    super.initState();
    session = SessionController(side: widget.side, agent: widget.agent)
      ..addListener(_changed);
    session.checkReadiness();
  }

  void _changed() {
    if (!mounted) return;
    setState(() {});
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (_scroll.hasClients) {
        _scroll.animateTo(
          _scroll.position.maxScrollExtent,
          duration: const Duration(milliseconds: 220),
          curve: Curves.easeOut,
        );
      }
    });
  }

  Future<void> _submit() async {
    final value = _text.text;
    if (value.trim().isEmpty) return;
    _text.clear();
    await session.submit(value);
  }

  Future<void> _copyHearingRecord() async {
    await Clipboard.setData(ClipboardData(text: session.hearingRecord()));
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(
      const SnackBar(content: Text('Educational hearing record copied to clipboard.')),
    );
  }

  @override
  void dispose() {
    session.removeListener(_changed);
    session.dispose();
    _text.dispose();
    _scroll.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: _CourtAppBar(
      subtitle:
          'You appear for the ${widget.side == 'appellant' ? 'Appellant' : 'State / Respondent'}',
    ),
    body: Column(
      children: [
        if (session.banner != null)
          _StatusBanner(
            text: session.banner!,
            color: Colors.deepOrange.shade900,
          ),
        if (session.error != null)
          _StatusBanner(
            text: 'LIVE MODEL UNAVAILABLE - ${session.error}',
            color: Colors.red.shade900,
            action: TextButton(
              onPressed: session.busy ? null : session.retryFailure,
              style: TextButton.styleFrom(foregroundColor: Colors.white),
              child: const Text('Retry'),
            ),
          ),
        if (!session.finished)
          _RoundStrip(index: session.roundIndex, side: widget.side),
        Expanded(
          child: session.finished && session.scorecard != null
              ? _ScorecardView(
                  items: session.scorecard!.items,
                  rubric: session.scorecard!.rubric,
                  controller: _scroll,
                  onCopyRecord: _copyHearingRecord,
                )
              : _CourtroomBody(session: session, controller: _scroll),
        ),
        if (session.scoreLoading) const LinearProgressIndicator(),
        if (!session.finished)
          _SubmissionBox(
            controller: _text,
            busy: session.busy,
            onSubmit: _submit,
          ),
        if (session.finished &&
            session.scorecard == null &&
            !session.scoreLoading)
          Padding(
            padding: const EdgeInsets.all(12),
            child: FilledButton.icon(
              onPressed: session.loadScorecard,
              icon: const Icon(Icons.refresh),
              label: const Text('Retry scorecard'),
            ),
          ),
      ],
    ),
  );
}

class _CourtroomBody extends StatelessWidget {
  const _CourtroomBody({required this.session, required this.controller});
  final SessionController session;
  final ScrollController controller;

  @override
  Widget build(BuildContext context) => ListView(
    controller: controller,
    padding: const EdgeInsets.all(16),
    children: [
      _CourtScene(
        activeSpeaker: session.transcript.isEmpty
            ? 'judge'
            : session.transcript.last.speaker,
      ),
      const SizedBox(height: 10),
      if (session.transcript.isEmpty)
        const Card(
          child: Padding(
            padding: EdgeInsets.all(16),
            child: Text(
              'The court is constituted. Make your opening submission when ready.',
            ),
          ),
        ),
      for (final turn in session.transcript) _TurnCard(turn: turn),
      if (session.busy)
        const Card(
          child: Padding(
            padding: EdgeInsets.all(16),
            child: Row(
              children: [
                SizedBox(
                  width: 18,
                  height: 18,
                  child: CircularProgressIndicator(strokeWidth: 2),
                ),
                SizedBox(width: 12),
                Text('The court is considering the submission...'),
              ],
            ),
          ),
        ),
    ],
  );
}

class _CourtScene extends StatelessWidget {
  const _CourtScene({required this.activeSpeaker});
  final String activeSpeaker;

  @override
  Widget build(BuildContext context) => AspectRatio(
    aspectRatio: 3.2,
    child: Stack(
      fit: StackFit.expand,
      children: [
        ClipRRect(
          borderRadius: BorderRadius.circular(16),
          child: Image.asset('assets/img/scene-bench.png', fit: BoxFit.cover),
        ),
        DecoratedBox(
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(16),
            gradient: LinearGradient(
              begin: Alignment.topCenter,
              end: Alignment.bottomCenter,
              colors: [
                Colors.transparent,
                Colors.black.withValues(alpha: 0.65),
              ],
            ),
          ),
        ),
        Align(
          alignment: const Alignment(0, -0.1),
          child: _Portrait(
            asset: 'assets/img/judge-neutral.png',
            label: 'THE COURT',
            active: activeSpeaker == 'judge',
            color: CourtColors.gold,
          ),
        ),
        Align(
          alignment: const Alignment(0.78, 0.3),
          child: _Portrait(
            asset: 'assets/img/zara-confident.png',
            label: 'STATE COUNSEL',
            active: activeSpeaker == 'state_counsel',
            color: CourtColors.red,
          ),
        ),
      ],
    ),
  );
}

class _Portrait extends StatelessWidget {
  const _Portrait({
    required this.asset,
    required this.label,
    required this.active,
    required this.color,
  });
  final String asset;
  final String label;
  final bool active;
  final Color color;

  @override
  Widget build(BuildContext context) => AnimatedOpacity(
    duration: const Duration(milliseconds: 200),
    opacity: active ? 1 : 0.68,
    child: Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        Container(
          width: 76,
          height: 76,
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(13),
            border: Border.all(color: color, width: active ? 3 : 1.5),
          ),
          clipBehavior: Clip.antiAlias,
          child: Image.asset(
            asset,
            fit: BoxFit.cover,
            alignment: const Alignment(0, -0.35),
          ),
        ),
        Container(
          padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 2),
          decoration: BoxDecoration(
            color: Colors.black87,
            borderRadius: BorderRadius.circular(20),
          ),
          child: Text(
            label,
            style: TextStyle(
              color: color,
              fontSize: 9,
              fontWeight: FontWeight.bold,
            ),
          ),
        ),
      ],
    ),
  );
}

class _TurnCard extends StatelessWidget {
  const _TurnCard({required this.turn});
  final Turn turn;

  @override
  Widget build(BuildContext context) {
    final labels = {
      'student': 'Counsel',
      'judge': 'The Court',
      'state_counsel': 'State Counsel',
    };
    final student = turn.speaker == 'student';
    return Align(
      alignment: student ? Alignment.centerRight : Alignment.centerLeft,
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 780),
        child: Card(
          color: student ? const Color(0xffe2efe8) : CourtColors.cream,
          child: Padding(
            padding: const EdgeInsets.all(14),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  labels[turn.speaker] ?? turn.speaker,
                  style: TextStyle(
                    fontWeight: FontWeight.bold,
                    color: student ? CourtColors.green : CourtColors.ink,
                  ),
                ),
                const SizedBox(height: 5),
                SelectableText(turn.text, style: const TextStyle(height: 1.45)),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class _RoundStrip extends StatelessWidget {
  const _RoundStrip({required this.index, required this.side});
  final int index;
  final String side;

  @override
  Widget build(BuildContext context) => Container(
    color: Colors.white,
    padding: const EdgeInsets.fromLTRB(16, 10, 16, 12),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          children: [
            Text(
              'ROUND ${index + 1} OF ${rounds.length}',
              style: const TextStyle(
                fontSize: 11,
                fontWeight: FontWeight.bold,
                color: CourtColors.green,
              ),
            ),
            const Spacer(),
            Text(
              rounds[index].title,
              style: const TextStyle(fontWeight: FontWeight.bold),
            ),
          ],
        ),
        const SizedBox(height: 7),
        LinearProgressIndicator(
          value: (index + 1) / rounds.length,
          color: CourtColors.gold,
        ),
        const SizedBox(height: 7),
        Text(
          index == 3
              ? side == 'appellant'
                    ? 'Review the State submission, then answer it without adding evidence to the record.'
                    : 'Answer the Appellant grounds and explain why the conviction should stand on the fixed record.'
              : rounds[index].instruction,
        ),
      ],
    ),
  );
}

class _SubmissionBox extends StatelessWidget {
  const _SubmissionBox({
    required this.controller,
    required this.busy,
    required this.onSubmit,
  });
  final TextEditingController controller;
  final bool busy;
  final VoidCallback onSubmit;

  @override
  Widget build(BuildContext context) => SafeArea(
    child: Material(
      elevation: 10,
      color: Colors.white,
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.end,
          children: [
            Expanded(
              child: TextField(
                controller: controller,
                enabled: !busy,
                minLines: 2,
                maxLines: 4,
                maxLength: 4000,
                decoration: const InputDecoration(
                  labelText: 'Address the appellate court',
                ),
              ),
            ),
            const SizedBox(width: 10),
            FilledButton(
              onPressed: busy ? null : onSubmit,
              child: Text(busy ? 'Waiting...' : 'Submit'),
            ),
          ],
        ),
      ),
    ),
  );
}

class _ScorecardView extends StatelessWidget {
  const _ScorecardView({
    required this.items,
    required this.rubric,
    required this.controller,
    required this.onCopyRecord,
  });
  final List<FeedbackItem> items;
  final List<RubricItem> rubric;
  final ScrollController controller;
  final VoidCallback onCopyRecord;

  @override
  Widget build(BuildContext context) => ListView(
    controller: controller,
    padding: const EdgeInsets.all(18),
    children: [
      Row(
        children: [
          Image.asset(
            'assets/img/judge-verdict.png',
            width: 74,
            height: 74,
            fit: BoxFit.cover,
          ),
          const SizedBox(width: 14),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  'Appellate advocacy scorecard',
                  style: Theme.of(context).textTheme.headlineMedium,
                ),
                const Text(
                  'Transcript-grounded formative feedback; not a prediction or professional competency grade.',
                ),
              ],
            ),
          ),
        ],
      ),
      const SizedBox(height: 12),
      Align(
        alignment: Alignment.centerLeft,
        child: OutlinedButton.icon(
          onPressed: onCopyRecord,
          icon: const Icon(Icons.content_copy),
          label: const Text('Copy educational hearing record'),
        ),
      ),
      const SizedBox(height: 4),
      const Text('Advocacy rubric', style: TextStyle(fontWeight: FontWeight.bold)),
      for (final item in rubric)
        Card(
          child: ListTile(
            title: Text('${item.criterion.replaceAll('_', ' ')}  ${item.score}/5'),
            subtitle: Text('${item.explanation}\nNext: ${item.nextStep}'),
          ),
        ),
      for (final item in items)
        Card(
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Container(
                  width: double.infinity,
                  padding: const EdgeInsets.all(11),
                  color: const Color(0xfffff5d6),
                  child: Text(
                    '"${item.quote}"',
                    style: const TextStyle(fontStyle: FontStyle.italic),
                  ),
                ),
                const SizedBox(height: 10),
                Text(
                  item.issue,
                  style: Theme.of(context).textTheme.titleMedium,
                ),
                const SizedBox(height: 6),
                Text(item.explanation),
                const SizedBox(height: 8),
                Text(
                  'Packet reference: ${item.reference}',
                  style: const TextStyle(
                    fontWeight: FontWeight.bold,
                    color: CourtColors.green,
                  ),
                ),
                const SizedBox(height: 6),
                Text('Try next: ${item.improvement}'),
              ],
            ),
          ),
        ),
    ],
  );
}

class _CourtAppBar extends StatelessWidget implements PreferredSizeWidget {
  const _CourtAppBar({required this.subtitle});
  final String subtitle;

  @override
  Size get preferredSize => const Size.fromHeight(64);

  @override
  Widget build(BuildContext context) => AppBar(
    toolbarHeight: 64,
    title: Row(
      children: [
        const Icon(Icons.gavel),
        const SizedBox(width: 11),
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Text(
                'Nomosphere',
                style: TextStyle(
                  fontFamily: 'serif',
                  fontWeight: FontWeight.bold,
                  fontSize: 18,
                ),
              ),
              Text(
                subtitle,
                style: const TextStyle(
                  fontSize: 11,
                  fontWeight: FontWeight.normal,
                  color: Colors.white70,
                ),
              ),
            ],
          ),
        ),
      ],
    ),
    bottom: const PreferredSize(
      preferredSize: Size.fromHeight(2),
      child: ColoredBox(
        color: CourtColors.gold,
        child: SizedBox(height: 2, width: double.infinity),
      ),
    ),
  );
}

class _StatusBanner extends StatelessWidget {
  const _StatusBanner({required this.text, required this.color, this.action});
  final String text;
  final Color color;
  final Widget? action;

  @override
  Widget build(BuildContext context) => Material(
    color: color,
    child: Padding(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 9),
      child: Row(
        children: [
          Expanded(
            child: Text(
              text,
              style: const TextStyle(
                color: Colors.white,
                fontWeight: FontWeight.bold,
              ),
            ),
          ),
          if (action != null) action!,
        ],
      ),
    ),
  );
}

class _Pill extends StatelessWidget {
  const _Pill(this.text);
  final String text;

  @override
  Widget build(BuildContext context) => Align(
    alignment: Alignment.centerLeft,
    child: Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
      decoration: BoxDecoration(
        color: const Color(0xfffff0c2),
        borderRadius: BorderRadius.circular(30),
      ),
      child: Text(
        text,
        style: const TextStyle(
          fontSize: 10,
          fontWeight: FontWeight.bold,
          color: CourtColors.green,
        ),
      ),
    ),
  );
}

class _BriefCard extends StatelessWidget {
  const _BriefCard({
    required this.icon,
    required this.title,
    required this.body,
  });
  final IconData icon;
  final String title;
  final String body;

  @override
  Widget build(BuildContext context) => Card(
    child: Padding(
      padding: const EdgeInsets.all(16),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(icon, color: CourtColors.green),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(title, style: Theme.of(context).textTheme.titleMedium),
                const SizedBox(height: 5),
                Text(body, style: const TextStyle(height: 1.45)),
              ],
            ),
          ),
        ],
      ),
    ),
  );
}

class _ScopeNotice extends StatelessWidget {
  const _ScopeNotice();

  @override
  Widget build(BuildContext context) => Container(
    padding: const EdgeInsets.all(14),
    decoration: BoxDecoration(
      color: const Color(0xffedf5f0),
      border: Border.all(color: const Color(0xffa9cbb8)),
      borderRadius: BorderRadius.circular(12),
    ),
    child: const Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Icon(Icons.info_outline, color: CourtColors.green),
        SizedBox(width: 10),
        Expanded(
          child: Text(
            'Appellate scope only: no witnesses, cross-examination, objections, new evidence, or trial-stage advocacy.',
          ),
        ),
      ],
    ),
  );
}
