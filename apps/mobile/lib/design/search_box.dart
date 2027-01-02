import 'package:flutter/material.dart';

/// The one search box of the Library, Judgments and Documents pages (D-468): the same shape, the same arrow to search and the same
/// cross to clear, so a reader who has used one has used all three.
class SearchBox extends StatelessWidget {
  final TextEditingController controller;
  final String hint;
  /// what is being searched for now; '' when nothing is
  final String asked;
  final ValueChanged<String> onSearch;
  const SearchBox({super.key, required this.controller, required this.hint, required this.asked, required this.onSearch});
  @override
  Widget build(BuildContext context) => TextField(
        controller: controller,
        textInputAction: TextInputAction.search,
        onSubmitted: onSearch,
        decoration: InputDecoration(
          hintText: hint,
          hintMaxLines: 1,
          prefixIcon: const Icon(Icons.search),
          border: OutlineInputBorder(borderRadius: BorderRadius.circular(28)),
          contentPadding: const EdgeInsets.symmetric(vertical: 18),
          // the arrow returns as soon as the words differ from what was searched, so a changed search needs no keyboard key
          suffixIcon: ValueListenableBuilder(
            valueListenable: controller,
            builder: (context, value, _) => asked.isNotEmpty && value.text.trim() == asked
                ? IconButton(tooltip: 'Clear the search', onPressed: () => onSearch(''), icon: const Icon(Icons.close))
                : IconButton(tooltip: 'Search', onPressed: () => onSearch(value.text), icon: const Icon(Icons.arrow_forward)),
          ),
        ),
      );
}

/// Words to try, in one row that runs on past the edge of a phone.
class TryRow extends StatelessWidget {
  final List<String> words;
  final ValueChanged<String> onTry;
  const TryRow(this.words, this.onTry, {super.key});
  @override
  Widget build(BuildContext context) => SideRow(label: 'Try', children: [
        for (final w in words)
          ActionChip(label: Text(w, style: const TextStyle(fontSize: 13)), visualDensity: VisualDensity.compact, onPressed: () => onTry(w)),
      ]);
}

/// A labelled row that scrolls sideways.
class SideRow extends StatelessWidget {
  final String label;
  final List<Widget> children;
  const SideRow({super.key, required this.label, required this.children});
  @override
  Widget build(BuildContext context) => Row(children: [
        SizedBox(
          width: 46,
          child: Text(label.toUpperCase(),
              style: TextStyle(fontSize: 10, letterSpacing: 1.2, color: Theme.of(context).colorScheme.secondary)),
        ),
        Expanded(
          child: SingleChildScrollView(
            scrollDirection: Axis.horizontal,
            child: Row(children: [for (final c in children) Padding(padding: const EdgeInsets.only(right: 6), child: c)]),
          ),
        ),
      ]);
}
