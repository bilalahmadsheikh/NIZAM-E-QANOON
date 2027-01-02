import 'dart:async';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../design/components.dart';
import '../domain/court_fee.dart';
import '../domain/limits.dart' show LimitRecord;
import '../state/library_state.dart';
import 'time_limits.dart' show LimitArea;

/// What it costs to file (docs/06 §8, D-476): where the case is, what is filed, how much is claimed; then the fee, each figure
/// with the law it is read from, or a plain sentence saying why none is given.
class CourtFeeScreen extends ConsumerStatefulWidget {
  final String kind;
  const CourtFeeScreen({super.key, this.kind = ''});
  @override
  ConsumerState<CourtFeeScreen> createState() => _CourtFeeScreenState();
}

class _CourtFeeScreenState extends ConsumerState<CourtFeeScreen> {
  late String _kind = widget.kind;
  final _amount = TextEditingController();
  Timer? _typing;
  String _asked = '';

  @override
  void dispose() {
    _typing?.cancel();
    _amount.dispose();
    super.dispose();
  }

  void _typed(String s) {
    _typing?.cancel();
    _typing = Timer(const Duration(milliseconds: 500), () => mounted ? setState(() => _asked = s) : null);
  }

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final area = ref.watch(territoryProvider);
    final kinds = ref.watch(feeKindsProvider);
    return LibraryScaffold(
      title: 'Court fee',
      selected: 0,
      showScope: false,
      body: ReadingWidth(
        child: ListView(padding: const EdgeInsets.fromLTRB(20, 20, 20, 32), children: [
          Text('What does it cost to file?', style: text.headlineSmall),
          const SizedBox(height: 6),
          Text('The fee the court itself takes. Many cases pay none, and a family case pays a few rupees.', style: text.bodyMedium),
          const SizedBox(height: 18),
          const LimitArea(),
          const SizedBox(height: 18),
          Text('What is being filed?', style: text.titleSmall),
          const SizedBox(height: 8),
          ...kinds.when(
            loading: () => const [LoadingStructure()],
            error: (e, _) => [LoadFailure(e, onRetry: () => ref.invalidate(feeKindsProvider))],
            data: (list) {
              final chosen = [for (final k in list) if (k.key == _kind) k].firstOrNull;
              final sum = typedAmount(_asked);
              return [
                // once one is chosen the others fold away, so the fee is on the same screen
                for (final k in list)
                  if (chosen == null || k == chosen)
                    _Kind(k, chosen: k == chosen, onTap: () => setState(() => _kind = chosen == null ? k.key : '')),
                if (chosen != null && chosen.amount) ...[
                  const SizedBox(height: 10),
                  TextField(
                    controller: _amount,
                    keyboardType: TextInputType.text,
                    textInputAction: TextInputAction.done,
                    onChanged: _typed,
                    onSubmitted: (s) => setState(() => _asked = s),
                    decoration: InputDecoration(
                      labelText: chosen.key == 'possession' ? 'What the place is worth, in rupees' : 'How much is claimed, in rupees',
                      hintText: '150,000 or 1.5 lakh',
                      errorText: _asked.trim().isNotEmpty && sum == null ? 'Write one amount, like 150,000' : null,
                    ),
                  ),
                ],
                const SizedBox(height: 18),
                if (chosen != null && area.isEmpty) const Notice('Choose where the case is. Each area has its own law on fees.', icon: Icons.place_outlined),
                if (chosen != null && area.isNotEmpty && (!chosen.amount || sum != null))
                  ref.watch(courtFeeProvider((kind: chosen.key, area: area, amount: chosen.amount ? sum! : ''))).when(
                        loading: () => const LoadingStructure(),
                        error: (e, _) => LoadFailure(e, onRetry: () => ref.invalidate(courtFeeProvider)),
                        data: CourtFeeView.new,
                      ),
              ];
            },
          ),
        ]),
      ),
    );
  }
}

class _Kind extends StatelessWidget {
  final FeeKind k;
  final bool chosen;
  final VoidCallback onTap;
  const _Kind(this.k, {required this.chosen, required this.onTap});
  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Padding(
      padding: const EdgeInsets.only(bottom: 8),
      child: Semantics(
        button: true,
        selected: chosen,
        child: Material(
          color: chosen ? scheme.secondaryContainer : scheme.surface,
          shape: RoundedRectangleBorder(
              borderRadius: BorderRadius.circular(14), side: BorderSide(color: chosen ? scheme.primary : scheme.outline, width: chosen ? 1.6 : 1)),
          clipBehavior: Clip.antiAlias,
          child: InkWell(
            onTap: onTap,
            child: Padding(
              padding: const EdgeInsets.fromLTRB(16, 11, 14, 11),
              child: Row(children: [
                Expanded(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                    Text(k.say, style: const TextStyle(fontSize: 15.5, height: 1.35, fontWeight: FontWeight.w500)),
                    Text(k.about, style: Theme.of(context).textTheme.bodySmall),
                    Text(k.sayUr,
                        textDirection: TextDirection.rtl,
                        textAlign: TextAlign.right,
                        style: TextStyle(fontFamily: 'Noto Nastaliq Urdu', fontSize: 14, height: 2, color: scheme.onSurface.withValues(alpha: .75))),
                  ]),
                ),
                const SizedBox(width: 8),
                chosen
                    ? Text('Change', style: TextStyle(fontSize: 13.5, fontWeight: FontWeight.w600, color: scheme.primary))
                    : const Icon(Icons.chevron_right, size: 20),
              ]),
            ),
          ),
        ),
      ),
    );
  }
}

/// The fee and what each figure rests on.
class CourtFeeView extends StatelessWidget {
  final CourtFee fee;
  const CourtFeeView(this.fee, {super.key});
  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final quiet = theme.textTheme.bodySmall;
    final said = switch (fee.status) { 'none' => 'No court fee', 'fee' => 'Rs ${fee.amount}', _ => 'No figure can be given' };
    Widget law(LimitRecord r) => InkWell(
          onTap: () => context.push('/provision/${r.id}'),
          child: Padding(padding: const EdgeInsets.symmetric(vertical: 6), child: Text(r.citation, style: quiet?.copyWith(decoration: TextDecoration.underline))),
        );
    return Semantics(
      liveRegion: true,
      child: PaperCard(
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(said, style: theme.textTheme.headlineMedium?.copyWith(fontSize: fee.status == 'not_settled' ? 22 : 30)),
          if (fee.why != null) Padding(padding: const EdgeInsets.only(top: 8), child: Text(fee.why!, style: const TextStyle(height: 1.5))),
          for (final l in fee.lines)
            Padding(
              padding: const EdgeInsets.only(top: 12),
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(l.say, style: const TextStyle(height: 1.45)),
                if (l.law != null) law(l.law!),
              ]),
            ),
          for (final n in fee.notes) Padding(padding: const EdgeInsets.only(top: 10), child: Text(n, style: const TextStyle(height: 1.45))),
          if (fee.valuedBy != null) ...[
            const SizedBox(height: 12),
            const Text('How land, a house or a yearly sum is valued for the fee:', style: TextStyle(height: 1.45)),
            law(fee.valuedBy!),
          ],
          const Divider(height: 26),
          Text(fee.note, style: quiet?.copyWith(height: 1.5)),
        ]),
      ),
    );
  }
}
