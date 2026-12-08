import 'package:flutter/material.dart';
import '../theme.dart';
import '../data/cases.dart';
import '../models/models.dart';

/// Screen 2 — Case briefing with tabs: Facts, Law, Evidence, Strategy.
class BriefingScreen extends StatefulWidget {
  final String lang;
  final String side;
  final VoidCallback onEnter;
  const BriefingScreen(
      {super.key,
      required this.lang,
      required this.side,
      required this.onEnter});

  @override
  State<BriefingScreen> createState() => _BriefingScreenState();
}

class _BriefingScreenState extends State<BriefingScreen>
    with SingleTickerProviderStateMixin {
  late TabController _tabs;
  final c = kCase1;

  @override
  void initState() {
    super.initState();
    _tabs = TabController(length: 4, vsync: this);
  }

  @override
  void dispose() {
    _tabs.dispose();
    super.dispose();
  }

  String get sideLabel => widget.side == 'defense' ? 'Defence' : 'Prosecution';

  @override
  Widget build(BuildContext context) {
    return Column(children: [
      // Court header
      Container(
        width: double.infinity,
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
        color: AppScheme.light.surface2,
        child: Column(children: [
          Text(c.courtHeader.court,
              textAlign: TextAlign.center,
              style: AppType.serif(size: 14, color: AppColors.green)),
          Text(c.courtHeader.jurisdiction.toUpperCase(),
              textAlign: TextAlign.center,
              style: AppType.sans(size: 10.5, color: AppScheme.light.text3)
                  .copyWith(letterSpacing: 1.5)),
          Text(c.courtHeader.number,
              textAlign: TextAlign.center,
              style: AppType.sans(size: 11, color: AppScheme.light.text2)),
          const SizedBox(height: 9),
          RichText(
              text: TextSpan(
                  style: AppType.sans(size: 12.5, color: AppScheme.light.text2),
                  children: [
                const TextSpan(text: 'You appear for the '),
                TextSpan(
                    text: sideLabel,
                    style: const TextStyle(
                        fontWeight: FontWeight.w700, color: AppColors.green)),
              ])),
        ]),
      ),
      // Tabs
      TabBar(
        controller: _tabs,
        isScrollable: true,
        labelColor: Colors.white,
        unselectedLabelColor: AppScheme.light.text3,
        indicator: BoxDecoration(
            color: AppColors.green, borderRadius: BorderRadius.circular(9)),
        indicatorPadding:
            const EdgeInsets.symmetric(vertical: 4, horizontal: -6),
        labelStyle: AppType.sans(size: 13, weight: FontWeight.w700),
        tabAlignment: TabAlignment.start,
        tabs: const [
          Tab(icon: Icon(Icons.description_outlined, size: 17), text: 'Facts'),
          Tab(icon: Icon(Icons.balance, size: 17), text: 'Law'),
          Tab(icon: Icon(Icons.science_outlined, size: 17), text: 'Evidence'),
          Tab(icon: Icon(Icons.lightbulb_outline, size: 17), text: 'Strategy'),
        ],
      ),
      // Tab bodies
      Expanded(
        child: TabBarView(controller: _tabs, children: [
          _FactsTab(c: c, lang: widget.lang),
          _LawTab(c: c),
          _EvidenceTab(c: c),
          _StrategyTab(c: c, sideLabel: sideLabel),
        ]),
      ),
      // Enter courtroom button
      Container(
        padding: const EdgeInsets.all(13),
        decoration: BoxDecoration(
          color: Colors.white,
          border: Border(top: BorderSide(color: AppScheme.light.border)),
        ),
        child: SizedBox(
          width: double.infinity,
          child: ElevatedButton.icon(
            onPressed: widget.onEnter,
            icon: const Icon(Icons.gavel),
            label: const Text('Enter Courtroom',
                style: TextStyle(fontWeight: FontWeight.w700, fontSize: 15)),
            style: ElevatedButton.styleFrom(
              backgroundColor: AppColors.green,
              foregroundColor: Colors.white,
              padding: const EdgeInsets.symmetric(vertical: 14),
              shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(AppRadii.card)),
            ),
          ),
        ),
      ),
    ]);
  }
}

class _FactsTab extends StatelessWidget {
  final CaseDetail c;
  final String lang;
  const _FactsTab({required this.c, required this.lang});

  @override
  Widget build(BuildContext context) {
    return ListView(padding: const EdgeInsets.all(16), children: [
      Text('Case Facts', style: AppType.serif(size: 19)),
      const SizedBox(height: 12),
      Text(c.factsSummary, style: AppType.sans(size: 14)),
      if (lang != 'en') ...[
        const SizedBox(height: 10),
        Directionality(
            textDirection: TextDirection.rtl,
            child: Text(c.factsSummaryUr,
                style: AppType.urdu(size: 14, color: AppScheme.light.text2))),
      ],
      const SizedBox(height: 22),
      Text('TIMELINE',
          style: AppType.sans(
                  size: 13,
                  weight: FontWeight.w700,
                  color: AppScheme.light.text3)
              .copyWith(letterSpacing: 0.7)),
      const SizedBox(height: 10),
      ...c.timeline.asMap().entries.map((e) =>
          _TimelineRow(event: e.value, isLast: e.key == c.timeline.length - 1)),
      const SizedBox(height: 22),
      Text('PARTIES',
          style: AppType.sans(
                  size: 13,
                  weight: FontWeight.w700,
                  color: AppScheme.light.text3)
              .copyWith(letterSpacing: 0.7)),
      const SizedBox(height: 10),
      GridView.count(
        crossAxisCount: 2,
        crossAxisSpacing: 10,
        mainAxisSpacing: 10,
        shrinkWrap: true,
        physics: const NeverScrollableScrollPhysics(),
        childAspectRatio: 1.6,
        children: c.parties.map((p) => _PartyCard(p: p)).toList(),
      ),
    ]);
  }
}

class _TimelineRow extends StatelessWidget {
  final TimelineEvent event;
  final bool isLast;
  const _TimelineRow({required this.event, this.isLast = false});
  @override
  Widget build(BuildContext context) {
    return IntrinsicHeight(
      child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
        SizedBox(
            width: 20,
            child: Column(children: [
              Container(
                  width: 11,
                  height: 11,
                  decoration: BoxDecoration(
                    shape: BoxShape.circle,
                    color: AppColors.green,
                    boxShadow: [
                      BoxShadow(
                          color: AppColors.green.withOpacity(0.18),
                          blurRadius: 6)
                    ],
                  )),
              if (!isLast)
                Expanded(
                    child: Container(width: 2, color: AppScheme.light.border)),
            ])),
        const SizedBox(width: 13),
        Expanded(
            child: Padding(
                padding: const EdgeInsets.only(bottom: 16),
                child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(event.date,
                          style: TextStyle(
                              fontSize: 11.5,
                              fontWeight: FontWeight.w800,
                              color: AppColors.green,
                              letterSpacing: 0.4)),
                      const SizedBox(height: 2),
                      Text(event.text,
                          style: AppType.sans(
                              size: 13.5, color: AppScheme.light.text2)),
                    ]))),
      ]),
    );
  }
}

class _PartyCard extends StatelessWidget {
  final Party p;
  const _PartyCard({required this.p});
  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(AppRadii.card),
        border: Border.all(color: AppScheme.light.border),
        boxShadow: [
          BoxShadow(color: Colors.black.withOpacity(0.04), blurRadius: 4)
        ],
      ),
      child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          mainAxisSize: MainAxisSize.min,
          children: [
            Text(p.role.toUpperCase(),
                style: TextStyle(
                    fontSize: 10.5,
                    fontWeight: FontWeight.w800,
                    color: AppScheme.light.text3,
                    letterSpacing: 0.5)),
            Text(p.name, style: AppType.serif(size: 15)),
            const SizedBox(height: 3),
            Text(p.note,
                style: AppType.sans(size: 12, color: AppScheme.light.text2)),
          ]),
    );
  }
}

class _LawTab extends StatelessWidget {
  final CaseDetail c;
  const _LawTab({required this.c});
  @override
  Widget build(BuildContext context) {
    return ListView(padding: const EdgeInsets.all(16), children: [
      Text('Applicable Law', style: AppType.serif(size: 19)),
      const SizedBox(height: 12),
      ...c.law.map((s) => Container(
            margin: const EdgeInsets.only(bottom: 11),
            padding: const EdgeInsets.all(14),
            decoration: BoxDecoration(
                color: Colors.white,
                borderRadius: BorderRadius.circular(AppRadii.card),
                border: Border.all(color: AppScheme.light.border),
                boxShadow: [
                  BoxShadow(
                      color: Colors.black.withOpacity(0.04), blurRadius: 4)
                ]),
            child:
                Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Row(children: [
                Icon(Icons.menu_book, size: 18, color: AppColors.green),
                const SizedBox(width: 9),
                Expanded(child: Text(s.name, style: AppType.serif(size: 14.5))),
                if (s.section != '—')
                  Container(
                    padding:
                        const EdgeInsets.symmetric(horizontal: 9, vertical: 3),
                    decoration: BoxDecoration(
                        color: AppColors.green.withOpacity(0.12),
                        borderRadius: BorderRadius.circular(99)),
                    child: Text(s.section,
                        style: TextStyle(
                            fontSize: 11.5,
                            fontWeight: FontWeight.w800,
                            color: AppColors.green)),
                  ),
              ]),
              const SizedBox(height: 9),
              Text(s.prov,
                  style: AppType.sans(size: 13, color: AppScheme.light.text2)),
            ]),
          )),
    ]);
  }
}

class _EvidenceTab extends StatelessWidget {
  final CaseDetail c;
  const _EvidenceTab({required this.c});

  Color _typeColor(String t) => switch (t.toLowerCase()) {
        'physical' => const Color(0xFF1565C0),
        'documentary' => const Color(0xFF6A4C93),
        'testimonial' => const Color(0xFF00796B),
        _ => AppColors.green,
      };

  @override
  Widget build(BuildContext context) {
    return ListView(padding: const EdgeInsets.all(16), children: [
      Text('Evidence on Record', style: AppType.serif(size: 19)),
      const SizedBox(height: 12),
      ...c.evidence.map((e) {
        final bars = e.strength.toLowerCase() == 'strong'
            ? 3
            : (e.strength.toLowerCase() == 'moderate' ? 2 : 1);
        final sColor = bars == 3
            ? AppColors.diffBeginner
            : (bars == 2 ? AppColors.diffIntermediate : AppColors.diffAdvanced);
        return Container(
          margin: const EdgeInsets.only(bottom: 10),
          padding: const EdgeInsets.all(13),
          decoration: BoxDecoration(
              color: Colors.white,
              borderRadius: BorderRadius.circular(AppRadii.card),
              border: Border.all(color: AppScheme.light.border),
              boxShadow: [
                BoxShadow(color: Colors.black.withOpacity(0.04), blurRadius: 4)
              ]),
          child: Row(children: [
            Expanded(
                child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                  Text(e.item, style: AppType.sans(size: 13.5)),
                  const SizedBox(height: 7),
                  Container(
                    padding:
                        const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                    decoration: BoxDecoration(
                        color: _typeColor(e.type).withOpacity(0.12),
                        borderRadius: BorderRadius.circular(99)),
                    child: Text(e.type.toUpperCase(),
                        style: TextStyle(
                            fontSize: 10,
                            fontWeight: FontWeight.w800,
                            color: _typeColor(e.type),
                            letterSpacing: 0.5)),
                  ),
                ])),
            const SizedBox(width: 12),
            Column(children: [
              Row(
                  children: List.generate(
                      3,
                      (i) => Container(
                            width: 5,
                            height: 14,
                            margin: const EdgeInsets.symmetric(horizontal: 1),
                            decoration: BoxDecoration(
                                color:
                                    i < bars ? sColor : AppScheme.light.border,
                                borderRadius: BorderRadius.circular(2)),
                          ))),
              const SizedBox(height: 4),
              Text(e.strength.toUpperCase(),
                  style: TextStyle(
                      fontSize: 10.5,
                      fontWeight: FontWeight.w800,
                      color: sColor,
                      letterSpacing: 0.3)),
            ]),
          ]),
        );
      }),
    ]);
  }
}

class _StrategyTab extends StatelessWidget {
  final CaseDetail c;
  final String sideLabel;
  const _StrategyTab({required this.c, required this.sideLabel});
  @override
  Widget build(BuildContext context) {
    return ListView(padding: const EdgeInsets.all(16), children: [
      Text('Your Strategy — $sideLabel', style: AppType.serif(size: 19)),
      const SizedBox(height: 6),
      Text('Angles worth pressing. The Court rewards precision over volume.',
          style: AppType.sans(size: 13, color: AppScheme.light.text2)),
      const SizedBox(height: 14),
      ...c.strategy.asMap().entries.map((e) => Container(
            margin: const EdgeInsets.only(bottom: 11),
            padding: const EdgeInsets.all(14),
            decoration: BoxDecoration(
                color: Colors.white,
                borderRadius: BorderRadius.circular(AppRadii.card),
                border: Border.all(color: AppScheme.light.border),
                boxShadow: [
                  BoxShadow(
                      color: Colors.black.withOpacity(0.04), blurRadius: 4)
                ]),
            child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
              CircleAvatar(
                  radius: 13,
                  backgroundColor: AppColors.green,
                  child: Text('${e.key + 1}',
                      style: const TextStyle(
                          fontSize: 13,
                          fontWeight: FontWeight.w800,
                          color: Colors.white))),
              const SizedBox(width: 12),
              Expanded(
                  child: Text(e.value,
                      style: AppType.sans(
                          size: 13.5, color: AppScheme.light.text2))),
            ]),
          )),
    ]);
  }
}
