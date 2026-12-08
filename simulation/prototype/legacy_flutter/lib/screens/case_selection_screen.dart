import 'package:flutter/material.dart';
import '../theme.dart';
import '../data/cases.dart';
import '../models/models.dart';
import '../widgets/widgets.dart';

/// Screen 1 — Case selection, role picker, disclaimer.
class CaseSelectionScreen extends StatefulWidget {
  final String lang;
  final void Function(String caseId, String side) onBegin;
  const CaseSelectionScreen({super.key, required this.lang, required this.onBegin});

  @override
  State<CaseSelectionScreen> createState() => _CaseSelectionScreenState();
}

class _CaseSelectionScreenState extends State<CaseSelectionScreen> {
  CaseSummary? _picked;
  String? _side;

  Color _catColor(String key) => switch (key) {
        'criminal' => AppColors.catCriminal,
        'family' => AppColors.catFamily,
        'civil' => AppColors.catCivil,
        'constitution' => AppColors.catConstitution,
        'labour' => AppColors.catLabour,
        _ => AppColors.green,
      };

  Color _diffColor(String d) => switch (d.toLowerCase()) {
        'beginner' => AppColors.diffBeginner,
        'intermediate' => AppColors.diffIntermediate,
        'advanced' => AppColors.diffAdvanced,
        _ => AppColors.green,
      };

  void _openCase(CaseSummary c) {
    if (!c.playable) return;
    setState(() { _picked = c; _side = null; });
    _showRolePicker();
  }

  void _showRolePicker() {
    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (_) => _RoleSheet(
        cs: _picked!,
        lang: widget.lang,
        onBegin: (side) {
          Navigator.pop(context);
          widget.onBegin(_picked!.id, side);
        },
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        // Hero
        BiText(
          en: 'Choose your case',
          ur: 'اپنا مقدمہ منتخب کریں',
          lang: widget.lang,
          enStyle: AppType.serif(size: 26, weight: FontWeight.w800),
        ),
        const SizedBox(height: 8),
        Text(
          'Step into the High Court of Lahore and argue live before Justice Malik and Barrister Jehangir.',
          style: AppType.sans(size: 14, color: AppScheme.light.text2),
        ),
        const SizedBox(height: 16),

        // Case cards
        ...kCases.map((c) => Padding(
              padding: const EdgeInsets.only(bottom: 12),
              child: _CaseCard(c: c, lang: widget.lang, catColor: _catColor(c.catKey), diffColor: _diffColor(c.difficulty), onTap: () => _openCase(c)),
            )),

        // Disclaimer
        Container(
          margin: const EdgeInsets.only(top: 6),
          padding: const EdgeInsets.all(12),
          decoration: BoxDecoration(
            color: AppColors.green.withOpacity(0.07),
            borderRadius: BorderRadius.circular(AppRadii.card),
            border: Border.all(color: AppColors.green.withOpacity(0.3), style: BorderStyle.solid),
          ),
          child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Icon(Icons.shield_outlined, size: 15, color: AppColors.green),
            const SizedBox(width: 9),
            Expanded(
              child: Text(
                'This is a practice simulation for educational purposes only. No real legal advice is provided.',
                style: AppType.sans(size: 11.5, color: AppScheme.light.text2),
              ),
            ),
          ]),
        ),
      ],
    );
  }
}

class _CaseCard extends StatelessWidget {
  final CaseSummary c;
  final String lang;
  final Color catColor, diffColor;
  final VoidCallback onTap;
  const _CaseCard({required this.c, required this.lang, required this.catColor, required this.diffColor, required this.onTap});

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      child: AnimatedOpacity(
        duration: const Duration(milliseconds: 200),
        opacity: c.playable ? 1.0 : 0.62,
        child: Container(
          padding: const EdgeInsets.all(14),
          decoration: BoxDecoration(
            color: Colors.white,
            borderRadius: BorderRadius.circular(AppRadii.card),
            border: Border.all(color: AppScheme.light.border),
            boxShadow: [BoxShadow(color: Colors.black.withOpacity(0.05), blurRadius: 8, offset: const Offset(0, 2))],
          ),
          child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
            // icon
            Container(
              width: 50, height: 50,
              decoration: BoxDecoration(color: catColor.withOpacity(0.12), borderRadius: BorderRadius.circular(12)),
              alignment: Alignment.center,
              child: Text(c.icon, style: const TextStyle(fontSize: 25)),
            ),
            const SizedBox(width: 13),
            Expanded(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(c.title, style: AppType.serif(size: 16)),
                if (lang != 'en') Text(c.titleUr, style: AppType.urdu(size: 15, color: AppScheme.light.text2)),
                const SizedBox(height: 7),
                Wrap(spacing: 7, runSpacing: 4, children: [
                  CategoryBadge(category: c.category, color: catColor),
                  DifficultyBadge(difficulty: c.difficulty, color: diffColor),
                  if (lang != 'en') Text(c.kindUr, style: AppType.urdu(size: 13, color: AppScheme.light.text3)),
                ]),
                const SizedBox(height: 6),
                Text(c.desc, style: AppType.sans(size: 13, color: AppScheme.light.text2)),
                if (lang != 'en') Padding(
                  padding: const EdgeInsets.only(top: 4),
                  child: Directionality(
                    textDirection: TextDirection.rtl,
                    child: Text(c.descUr, style: AppType.urdu(size: 13, color: AppScheme.light.text3)),
                  ),
                ),
              ]),
            ),
            const SizedBox(width: 6),
            c.playable
                ? Icon(Icons.chevron_right, size: 20, color: AppScheme.light.text3)
                : Container(
                    padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 6),
                    decoration: BoxDecoration(color: AppColors.gold.withOpacity(0.16), borderRadius: BorderRadius.circular(9)),
                    child: Text('Coming\nsoon', textAlign: TextAlign.center,
                        style: TextStyle(fontSize: 10, fontWeight: FontWeight.w800, color: AppColors.goldSoft, height: 1.1)),
                  ),
          ]),
        ),
      ),
    );
  }
}

class _RoleSheet extends StatefulWidget {
  final CaseSummary cs;
  final String lang;
  final void Function(String side) onBegin;
  const _RoleSheet({required this.cs, required this.lang, required this.onBegin});
  @override
  State<_RoleSheet> createState() => _RoleSheetState();
}

class _RoleSheetState extends State<_RoleSheet> {
  String? _side;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.fromLTRB(18, 10, 18, 20),
      decoration: const BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.vertical(top: Radius.circular(22)),
      ),
      child: Column(mainAxisSize: MainAxisSize.min, children: [
        Container(width: 40, height: 4, decoration: BoxDecoration(color: AppScheme.light.border, borderRadius: BorderRadius.circular(99))),
        const SizedBox(height: 14),
        Row(children: [
          Container(
            width: 40, height: 40,
            decoration: BoxDecoration(color: AppColors.catCriminal.withOpacity(0.12), borderRadius: BorderRadius.circular(10)),
            alignment: Alignment.center,
            child: Text(widget.cs.icon, style: const TextStyle(fontSize: 20)),
          ),
          const SizedBox(width: 11),
          Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(widget.cs.title, style: AppType.serif(size: 16)),
            if (widget.lang != 'en') Text(widget.cs.titleUr, style: AppType.urdu(size: 14, color: AppScheme.light.text2)),
          ])),
        ]),
        const SizedBox(height: 16),
        BiText(en: 'Choose your side', ur: 'اپنا فریق منتخب کریں', lang: widget.lang,
            enStyle: AppType.serif(size: 17)),
        const SizedBox(height: 12),
        Row(children: [
          Expanded(child: _SideBtn(
            label: 'Prosecution', sub: '/ Plaintiff',
            icon: Icons.gavel, color: AppColors.prosecution,
            selected: _side == 'prosecution',
            onTap: () => setState(() => _side = 'prosecution'),
          )),
          const SizedBox(width: 12),
          Expanded(child: _SideBtn(
            label: 'Defense', sub: '/ Defendant',
            icon: Icons.shield, color: AppColors.defense,
            selected: _side == 'defense',
            onTap: () => setState(() => _side = 'defense'),
          )),
        ]),
        const SizedBox(height: 16),
        SizedBox(
          width: double.infinity,
          child: ElevatedButton.icon(
            onPressed: _side != null ? () => widget.onBegin(_side!) : null,
            icon: const Icon(Icons.gavel),
            label: const Text('Begin Trial', style: TextStyle(fontWeight: FontWeight.w700)),
            style: ElevatedButton.styleFrom(
              backgroundColor: AppColors.green,
              foregroundColor: Colors.white,
              padding: const EdgeInsets.symmetric(vertical: 14),
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(AppRadii.card)),
            ),
          ),
        ),
      ]),
    );
  }
}

class _SideBtn extends StatelessWidget {
  final String label, sub;
  final IconData icon;
  final Color color;
  final bool selected;
  final VoidCallback onTap;
  const _SideBtn({required this.label, required this.sub, required this.icon, required this.color, required this.selected, required this.onTap});

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 160),
        padding: const EdgeInsets.symmetric(vertical: 20, horizontal: 12),
        decoration: BoxDecoration(
          color: selected ? color.withOpacity(0.09) : Colors.white,
          borderRadius: BorderRadius.circular(16),
          border: Border.all(color: selected ? color : AppScheme.light.border, width: 2),
        ),
        child: Column(children: [
          Icon(icon, size: 26, color: color),
          const SizedBox(height: 5),
          Text(label, style: TextStyle(fontSize: 15, fontWeight: FontWeight.w800)),
          Text(sub, style: TextStyle(fontSize: 11.5, color: AppScheme.light.text3)),
        ]),
      ),
    );
  }
}
