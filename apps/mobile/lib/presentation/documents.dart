import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../design/components.dart';
import '../domain/documents_models.dart';
import '../state/documents_state.dart';

/// The documents tab (D-320): search or browse reviewed templates, fill one, then follow the steps that come after.
/// The scope band (research date, territory) is for reading law and is not shown here.

const documentsNotAdvice =
    'This prepares documents and explains the process. It is not legal advice. A filled document is a draft '
    'until you have checked every name, number and date against your own papers.';

/// The server names an icon for each category (data/documents/categories.yaml); an unknown name is a folder, so a
/// new category needs no app change.
const _icons = <String, IconData>{
  'description': Icons.description_outlined,
  'account_balance': Icons.account_balance_outlined,
  'business_center': Icons.business_center_outlined,
  'balance': Icons.balance,
  'menu_book': Icons.menu_book_outlined,
  'shopping_cart': Icons.shopping_cart_outlined,
  'gavel': Icons.gavel,
  'local_police': Icons.local_police_outlined,
  'school': Icons.school_outlined,
  'eco': Icons.eco_outlined,
  'folder': Icons.folder_open,
};

IconData documentCategoryIcon(String name) => _icons[name] ?? Icons.folder_open;

class DocumentsScreen extends ConsumerStatefulWidget {
  final String initialCategory;
  final String initialQuery;
  const DocumentsScreen({super.key, this.initialCategory = '', this.initialQuery = ''});
  @override
  ConsumerState<DocumentsScreen> createState() => _DocumentsScreenState();
}

const _tries = ['affidavit', 'rent agreement', 'legal notice', 'loan', 'CNIC', 'partnership'];

class _DocumentsScreenState extends ConsumerState<DocumentsScreen> {
  late final TextEditingController search = TextEditingController(text: widget.initialQuery);
  late String q = widget.initialQuery;
  late String category = widget.initialCategory;

  @override
  void dispose() {
    search.dispose();
    super.dispose();
  }

  void _search(String value) => setState(() {
        q = value.trim();
        search.text = q;
      });

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final result = ref.watch(documentSearchProvider((category: category, q: q)));
    final categories = ref.watch(documentCategoriesProvider);
    final managed = ref.watch(documentsHealthProvider).valueOrNull?.managementEnabled ?? false;
    return LibraryScaffold(
      title: 'Documents',
      selected: 4,
      showScope: false,
      body: ReadingWidth(
        child: CustomScrollView(
          slivers: [
            SliverPadding(
              padding: const EdgeInsets.fromLTRB(24, 24, 24, 4),
              sliver: SliverToBoxAdapter(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Eyebrow('Prepare a legal document'),
                    const SizedBox(height: 12),
                    Text('Fill it in.\nThen know what comes next.', style: Theme.of(context).textTheme.headlineMedium),
                    const SizedBox(height: 10),
                    const Text(
                      'Pick a document, answer the questions, and download it as a Word file or PDF. A checklist '
                      'then says what to do with it: stamp paper, signing, witnesses, attestation and where to submit.',
                      style: TextStyle(height: 1.5),
                    ),
                    const SizedBox(height: 16),
                    const Notice(documentsNotAdvice, icon: Icons.gavel_outlined),
                    const SizedBox(height: 20),
                    TextField(
                      controller: search,
                      textInputAction: TextInputAction.search,
                      onSubmitted: _search,
                      decoration: InputDecoration(
                        hintText: 'A document or a situation — affidavit, loan, lost CNIC…',
                        prefixIcon: const Icon(Icons.search),
                        filled: true,
                        fillColor: scheme.surface,
                        border: OutlineInputBorder(borderRadius: BorderRadius.circular(28)),
                        suffixIcon: q.isEmpty
                            ? IconButton(
                                tooltip: 'Search', onPressed: () => _search(search.text), icon: const Icon(Icons.arrow_forward))
                            : IconButton(tooltip: 'Clear the search', onPressed: () => _search(''), icon: const Icon(Icons.close)),
                      ),
                    ),
                    if (q.isEmpty) ...[
                      const SizedBox(height: 12),
                      Wrap(
                        spacing: 8,
                        runSpacing: 4,
                        crossAxisAlignment: WrapCrossAlignment.center,
                        children: [
                          Text('Try', style: TextStyle(fontSize: 12, color: scheme.secondary)),
                          for (final t in _tries)
                            ActionChip(
                              label: Text(t, style: const TextStyle(fontSize: 13)),
                              visualDensity: VisualDensity.compact,
                              onPressed: () => _search(t),
                            ),
                        ],
                      ),
                    ],
                    const SizedBox(height: 18),
                    categories.when(
                      data: (items) => Wrap(
                        spacing: 8,
                        runSpacing: 4,
                        children: [
                          FilterChip(
                            key: const Key('category-all'),
                            label: const Text('All'),
                            selected: category.isEmpty,
                            onSelected: (_) => setState(() => category = ''),
                          ),
                          for (final c in items)
                            FilterChip(
                              key: Key('category-${c.id}'),
                              avatar: Icon(documentCategoryIcon(c.icon), size: 18),
                              label: Text('${c.name} (${c.count})'),
                              selected: category == c.id,
                              onSelected: (on) => setState(() => category = on ? c.id : ''),
                            ),
                        ],
                      ),
                      loading: () => const SizedBox(height: 40),
                      error: (_, __) => const SizedBox.shrink(),
                    ),
                    const SizedBox(height: 18),
                  ],
                ),
              ),
            ),
            ...result.when(
              data: (items) => items.isEmpty
                  ? [
                      const SliverPadding(
                        padding: EdgeInsets.fromLTRB(24, 8, 24, 24),
                        sliver: SliverToBoxAdapter(
                          child: Text('No document matches. Try other words, or choose All.', key: Key('documents-empty')),
                        ),
                      ),
                    ]
                  : [
                      SliverPadding(
                        padding: const EdgeInsets.fromLTRB(24, 0, 24, 8),
                        sliver: SliverList.separated(
                          itemCount: items.length,
                          separatorBuilder: (_, __) => const SizedBox(height: 12),
                          itemBuilder: (context, i) => DocumentTile(items[i]),
                        ),
                      ),
                    ],
              loading: () => const [
                SliverPadding(padding: EdgeInsets.fromLTRB(24, 0, 24, 24), sliver: SliverToBoxAdapter(child: LoadingStructure())),
              ],
              error: (error, _) => [
                SliverPadding(
                  padding: const EdgeInsets.fromLTRB(24, 0, 24, 24),
                  sliver: SliverToBoxAdapter(
                    child: LoadFailure(error, onRetry: () => ref.invalidate(documentSearchProvider)),
                  ),
                ),
              ],
            ),
            if (managed)
              SliverPadding(
                padding: const EdgeInsets.fromLTRB(24, 8, 24, 32),
                sliver: SliverToBoxAdapter(
                  child: Align(
                    alignment: Alignment.centerLeft,
                    child: TextButton.icon(
                      key: const Key('manage-templates'),
                      onPressed: () => context.push('/documents/manage'),
                      icon: const Icon(Icons.library_add_outlined),
                      label: const Text('Manage templates'),
                    ),
                  ),
                ),
              ),
            const SliverPadding(padding: EdgeInsets.only(bottom: 24)),
          ],
        ),
      ),
    );
  }
}

class DocumentTile extends StatelessWidget {
  final DocumentSummary document;
  const DocumentTile(this.document, {super.key});

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Semantics(
      button: true,
      label: '${document.title}. ${document.categoryName}.${document.needsLawyer ? ' An advocate usually drafts this.' : ''}',
      child: PaperCard(
        onTap: () => context.push('/documents/${document.id}'),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Eyebrow('${document.categoryName} · ${document.kindLabel}'),
            const SizedBox(height: 8),
            Text(document.title, style: Theme.of(context).textTheme.titleLarge),
            const SizedBox(height: 6),
            Text(document.purpose, maxLines: 3, overflow: TextOverflow.ellipsis, style: const TextStyle(height: 1.45)),
            if (document.needsLawyer || document.isDraft) ...[
              const SizedBox(height: 12),
              Wrap(
                spacing: 8,
                runSpacing: 4,
                children: [
                  if (document.needsLawyer)
                    Chip(
                      avatar: Icon(Icons.gavel, size: 16, color: scheme.error),
                      label: const Text('Usually drafted by an advocate'),
                      visualDensity: VisualDensity.compact,
                    ),
                  if (document.isDraft) const DraftChip(),
                ],
              ),
            ],
          ],
        ),
      ),
    );
  }
}

/// A draft has not been reviewed by a person; the server serves one only when it runs with drafts allowed.
class DraftChip extends StatelessWidget {
  const DraftChip({super.key});
  @override
  Widget build(BuildContext context) => const Chip(
        key: Key('draft-chip'),
        avatar: Icon(Icons.edit_note, size: 16),
        label: Text('Draft: not yet reviewed'),
        visualDensity: VisualDensity.compact,
      );
}
