import 'dart:typed_data';
import 'package:flutter/material.dart';
import '../domain/documents_models.dart';

/// The filled document, page by page, before anything is saved. It needs no other app on the phone, and it keeps
/// nothing: the images live only as long as this screen.
class DocumentPreviewScreen extends StatelessWidget {
  final DocumentPreview preview;
  const DocumentPreviewScreen({super.key, required this.preview});

  @override
  Widget build(BuildContext context) {
    final shown = preview.pages.length;
    final total = preview.pageCount;
    return Scaffold(
      appBar: AppBar(title: Text('Preview · $total ${total == 1 ? 'page' : 'pages'}')),
      body: ListView(
        key: const Key('preview-pages'),
        padding: const EdgeInsets.all(12),
        children: [
          const Padding(
            padding: EdgeInsets.only(bottom: 12),
            child: Text('Check every detail before you print. Tap a page to zoom.', textAlign: TextAlign.center),
          ),
          for (var i = 0; i < shown; i++)
            Padding(
              padding: const EdgeInsets.only(bottom: 12),
              child: GestureDetector(
                onTap: () => Navigator.of(context).push(
                  MaterialPageRoute<void>(builder: (_) => _ZoomedPage(preview.pages[i], i + 1)),
                ),
                child: DecoratedBox(
                  position: DecorationPosition.foreground,
                  decoration: BoxDecoration(border: Border.all(color: Theme.of(context).dividerColor)),
                  child: Image.memory(
                    preview.pages[i],
                    key: Key('preview-page-${i + 1}'),
                    fit: BoxFit.fitWidth,
                    semanticLabel: 'Page ${i + 1} of the filled document',
                  ),
                ),
              ),
            ),
          if (total > shown)
            Text('Only the first $shown pages are shown. Download the file to see all $total.', textAlign: TextAlign.center),
        ],
      ),
    );
  }
}

class _ZoomedPage extends StatelessWidget {
  final Uint8List page;
  final int number;
  const _ZoomedPage(this.page, this.number);

  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(title: Text('Page $number')),
        body: InteractiveViewer(maxScale: 5, child: Center(child: Image.memory(page))),
      );
}
