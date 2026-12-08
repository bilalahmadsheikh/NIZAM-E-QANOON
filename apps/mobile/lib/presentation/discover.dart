import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:video_player/video_player.dart';
import '../data/courtroom_launcher.dart';
import '../state/library_state.dart';
import '../design/components.dart';
import '../design/embroidery.dart';
import '../design/heritage_art.dart';
import '../domain/heritage.dart';
import '../design/theme.dart';
import 'popular.dart';

/// The moving courtroom picture. A still poster shows first, and stays if the video cannot play.
class _NomosphereMotion extends StatefulWidget {
  const _NomosphereMotion();
  @override
  State<_NomosphereMotion> createState() => _NomosphereMotionState();
}

class _NomosphereMotionState extends State<_NomosphereMotion> with WidgetsBindingObserver {
  // D-336: a phone-sized encode (720p H.264, ~0.6 MB) instead of the 4K master, which froze an emulator decoding
  // it in software. It is decoded only while the card is on screen and the app is in front; one controller is kept
  // for the life of the page, so scrolling back resumes it without opening the file again.
  static const _asset = 'assets/video/nomosphere_courtroom_720p.mp4';
  VideoPlayerController? _video;
  ScrollPosition? _scroll;
  bool _ready = false, _onScreen = false, _foreground = true;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _scroll?.removeListener(_track);
    _scroll = Scrollable.maybeOf(context)?.position;
    _scroll?.addListener(_track);
    WidgetsBinding.instance.addPostFrameCallback((_) => _track());
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    _foreground = state == AppLifecycleState.resumed;
    _apply();
  }

  void _track() {
    if (!mounted) return;
    final box = context.findRenderObject() as RenderBox?;
    if (box == null || !box.attached || !box.hasSize) return;
    final top = box.localToGlobal(Offset.zero).dy;
    final seen = top < MediaQuery.sizeOf(context).height && top + box.size.height > 0;
    if (seen != _onScreen) {
      _onScreen = seen;
      _apply();
    }
  }

  void _apply() {
    // reduced motion (docs/12): the poster only, and the video is never opened
    if (!mounted || MediaQuery.disableAnimationsOf(context)) return;
    final want = _onScreen && _foreground;
    final video = _video;
    if (video == null) {
      if (want) _open();
      return;
    }
    if (!_ready) return;
    want ? video.play() : video.pause();
  }

  void _open() {
    final video = _video = VideoPlayerController.asset(_asset,
        videoPlayerOptions: VideoPlayerOptions(mixWithOthers: true));
    video.initialize().then((_) async {
      await video.setVolume(0);
      await video.setLooping(true);
      if (!mounted) return;
      setState(() => _ready = true);
      _apply();
    }).catchError((Object e) {
      // keep the poster; say why in the console
      // ignore: avoid_print
      print('Nomosphere video could not play: $e');
    });
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    _scroll?.removeListener(_track);
    _video?.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => Stack(
    fit: StackFit.expand,
    children: [
      Image.asset(
        'assets/images/nomosphere_courtroom_poster.jpg',
        fit: BoxFit.cover,
        filterQuality: FilterQuality.high,
        semanticLabel: 'A view of the Nomosphere courtroom',
      ),
      if (_ready && _video != null)
        FittedBox(
          fit: BoxFit.cover,
          clipBehavior: Clip.hardEdge,
          child: SizedBox(
            width: _video!.value.size.width,
            height: _video!.value.size.height,
            child: VideoPlayer(_video!),
          ),
        ),
    ],
  );
}

class DiscoverScreen extends StatelessWidget {
  const DiscoverScreen({super.key});
  @override
  Widget build(BuildContext context) => LibraryScaffold(
    title: 'Nizam-e-Qanoon',
    selected: 0,
    body: ReadingWidth(
      child: ListView(
        padding: const EdgeInsets.all(24),
        children: [
          // a truck-art patch stitched beside the headline (D-084)
          PatchedHeader(
            motif: Motif.truckArt,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Eyebrow('A living library of Pakistani law'),
                const SizedBox(height: 16),
                Text('The law.\nA little closer.', style: Theme.of(context).textTheme.displaySmall),
              ],
            ),
          ),
          const SizedBox(height: 16),
          Text(
            'Find the instrument. Follow its structure. Read the source.',
            style: Theme.of(context).textTheme.bodyLarge,
          ),
          const SizedBox(height: 24),
          // the main chat (D-336): ask in your own words; answered from the law found for it, with sources
          const _AskCard(),
          const SizedBox(height: 28),
          // Nomosphere intro: a moving view of the courtroom with the option to open the
          // simulation on top of it. It sits on the plain page, not in the green card.
          LayoutBuilder(
            builder: (context, box) => ClipRRect(
              borderRadius: BorderRadius.circular(20),
              child: AspectRatio(
                aspectRatio: box.maxWidth < 640 ? 1.5 : 2.4,
                child: Stack(
                  fit: StackFit.expand,
                  children: [
                    // a 720p loop (4K master kept in design/): the camera drifts slowly across the courtroom
                    const _NomosphereMotion(),
                    const DecoratedBox(
                      decoration: BoxDecoration(
                        gradient: LinearGradient(
                          begin: Alignment.topCenter,
                          end: Alignment.bottomCenter,
                          stops: [.35, 1],
                          colors: [Color(0x00000000), Color(0xE6101E1A)],
                        ),
                      ),
                    ),
                    Positioned(
                      left: 20,
                      right: 20,
                      bottom: 18,
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          const Text(
                            'INTRODUCING NOMOSPHERE',
                            style: TextStyle(
                              color: Color(0xFFD4A557),
                              fontSize: 10,
                              letterSpacing: 1.7,
                              fontWeight: FontWeight.w700,
                            ),
                          ),
                          const SizedBox(height: 6),
                          const Text(
                            'Practise a hearing in our virtual courtroom. It is optional.',
                            style: TextStyle(color: Stamp.parchment, fontSize: 13, height: 1.3),
                          ),
                          const SizedBox(height: 12),
                          FilledButton.icon(
                            style: FilledButton.styleFrom(
                              backgroundColor: Stamp.parchment,
                              foregroundColor: Stamp.pine,
                            ),
                            onPressed: () async {
                              final opened = await openCourtroom();
                              if (!opened && context.mounted) context.push('/nomosphere');
                            },
                            icon: const Icon(Icons.gavel_outlined),
                            label: const Text('Continue to Nomosphere'),
                          ),
                        ],
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ),
          const SizedBox(height: 28),
          Container(
            clipBehavior: Clip.antiAlias,
            decoration: BoxDecoration(
              color: Stamp.pine,
              borderRadius: BorderRadius.circular(28),
            ),
            child: Stack(
             children: [
              // a blue-pottery patch stitched on the card's corner, clear of its heading and button (D-084)
              const Positioned(right: -26, top: -22, child: EmbroideredPatch(Motif.kashi, size: 116, angle: -.2)),
              Column(
              children: [
                Padding(
                  padding: const EdgeInsets.fromLTRB(24, 34, 24, 24),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const Text(
                        'BEGIN WITH THE CONSTITUTION',
                        style: TextStyle(
                          color: Color(0xFFD4A557),
                          fontSize: 10,
                          letterSpacing: 1.7,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                      const SizedBox(height: 12),
                      const Text(
                        'The foundations\nof our republic.',
                        style: TextStyle(
                          fontFamily: 'Spectral',
                          fontSize: 30,
                          height: 1.15,
                          color: Stamp.parchment,
                        ),
                      ),
                      const SizedBox(height: 18),
                      FilledButton.icon(
                        style: FilledButton.styleFrom(
                          backgroundColor: Stamp.parchment,
                          foregroundColor: Stamp.pine,
                        ),
                        onPressed: () => context.push('/constitution'),
                        icon: const Icon(Icons.arrow_forward),
                        label: const Text('Explore constitutional texts'),
                      ),
                      const SizedBox(height: 12),
                      const Text(
                        'The Constitution, its Parts and amendments, and the constitutions before it, on one page.',
                        style: TextStyle(
                          color: Color(0xFFD2DBD3),
                          fontSize: 12,
                        ),
                      ),
                    ],
                  ),
                ),
                // the card's hem: truck art's colours in satin stitch with mirrors (D-082)
                const EmbroideredBorder(Motif.truckArt, height: 16),
              ],
            ),
             ],
            ),
          ),
          const SizedBox(height: 32),
          const _DocumentsCard(),
          const SizedBox(height: 26),
          const StitchRule(),
          const SizedBox(height: 26),
          const PopularCarousel(),
          const SizedBox(height: 26),
          const StitchRule(),
          const SizedBox(height: 26),
          const _FindByTitle(),
          const SizedBox(height: 26),
          const StitchRule(),
          const SizedBox(height: 26),
          Text('Browse by jurisdiction', style: Theme.of(context).textTheme.titleLarge),
          const SizedBox(height: 6),
          const Text(
            'Federal law applies across Pakistan; each province and territory also makes its own.',
            style: TextStyle(fontSize: 13, height: 1.4),
          ),
          const SizedBox(height: 14),
          LayoutBuilder(
            builder: (context, box) {
              final columns = box.maxWidth >= 640 ? 4 : 2;
              final width = (box.maxWidth - 12 * (columns - 1)) / columns;
              return Wrap(
                spacing: 12,
                runSpacing: 12,
                children: [
                  for (final (key, note) in const [
                    ('fed', 'Acts of Parliament, Ordinances, Orders'),
                    ('punjab', 'Provincial Assembly'),
                    ('sindh', 'Provincial Assembly'),
                    ('kp', 'Provincial Assembly'),
                    ('balochistan', 'Provincial Assembly'),
                    ('ict', 'Islamabad Capital Territory'),
                    ('ajk', 'Azad Jammu and Kashmir'),
                    ('gb', 'Gilgit-Baltistan'),
                  ])
                    SizedBox(width: width, child: _Tile(jurisdiction: key, note: note)),
                ],
              );
            },
          ),
          const SizedBox(height: 16),
          const _CraftOfTheDay(),
          const SizedBox(height: 26),
          const StitchRule(),
          const SizedBox(height: 26),
          Text('Browse by kind of law', style: Theme.of(context).textTheme.titleLarge),
          const SizedBox(height: 14),
          Wrap(
            spacing: 10,
            runSpacing: 10,
            children: [
              for (final (kind, label) in const [
                ('act', 'Acts'),
                ('ordinance', 'Ordinances'),
                ('order', 'Orders'),
                ('rules', 'Rules'),
                ('regulation', 'Regulations'),
                ('notification', 'Notifications'),
              ])
                ActionChip(
                  label: Text(label),
                  onPressed: () => context.push('/library?kind=$kind'),
                ),
            ],
          ),
          const SizedBox(height: 36),
          Text('Topics', style: Theme.of(context).textTheme.titleLarge),
          const SizedBox(height: 6),
          const Text(
            'Each topic searches law titles. It is a way in, not a complete list of the laws that apply.',
            style: TextStyle(fontSize: 13, height: 1.4),
          ),
          const SizedBox(height: 14),
          Wrap(
            spacing: 10,
            runSpacing: 10,
            children: [
              for (final (q, label) in const [
                ('Family', 'Family'),
                ('Rent', 'Rent and tenancy'),
                ('Land Revenue', 'Land revenue'),
                ('Police', 'Police'),
                ('Income Tax', 'Income tax'),
                ('Labour', 'Labour'),
                ('Consumer', 'Consumers'),
                ('Economic Corridor', 'CPEC'),
              ])
                ActionChip(
                  avatar: const Icon(Icons.search, size: 16),
                  label: Text(label),
                  onPressed: () => context.push('/library?q=${Uri.encodeQueryComponent(q)}'),
                ),
            ],
          ),
          const SizedBox(height: 32),
          const Notice(
            'Development preview: the corpus is still being qualified. A record passing current gates is not a legal accuracy certification. Always inspect its official source.',
          ),
          const SizedBox(height: 20),
        ],
      ),
    ),
  );
}

/// The document factory's way in from the home page (D-320): a reviewed template to fill, and what to do with it.
class _DocumentsCard extends StatelessWidget {
  const _DocumentsCard();
  @override
  Widget build(BuildContext context) => PaperCard(
        onTap: () => context.go('/documents'),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Icon(Icons.description_outlined, size: 32),
            const SizedBox(width: 16),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Eyebrow('Prepare a legal document'),
                  const SizedBox(height: 8),
                  Text('Need an affidavit, agreement or notice?', style: Theme.of(context).textTheme.titleLarge),
                  const SizedBox(height: 6),
                  const Text(
                    'Fill a reviewed template, download it as a Word file or PDF, and follow the steps: stamp paper, '
                    'signing, witnesses, attestation and where to submit.',
                    style: TextStyle(fontSize: 13, height: 1.5),
                  ),
                ],
              ),
            ),
            const Padding(padding: EdgeInsets.only(left: 8, top: 4), child: Icon(Icons.arrow_forward)),
          ],
        ),
      );
}

/// Search law titles from the home page; the library opens with the query.
class _FindByTitle extends StatefulWidget {
  const _FindByTitle();
  @override
  State<_FindByTitle> createState() => _FindByTitleState();
}

class _FindByTitleState extends State<_FindByTitle> {
  final _query = TextEditingController();
  @override
  void dispose() {
    _query.dispose();
    super.dispose();
  }

  void _go() {
    final q = _query.text.trim();
    context.push(q.isEmpty ? '/library' : '/library?q=${Uri.encodeQueryComponent(q)}');
  }

  @override
  Widget build(BuildContext context) => Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text('Find a law by its title', style: Theme.of(context).textTheme.titleLarge),
          const SizedBox(height: 14),
          TextField(
            controller: _query,
            textInputAction: TextInputAction.search,
            onSubmitted: (_) => _go(),
            decoration: InputDecoration(
              hintText: 'Penal code, tenancy, evidence…',
              prefixIcon: const Icon(Icons.search),
              suffixIcon: IconButton(tooltip: 'Search titles', onPressed: _go, icon: const Icon(Icons.arrow_forward)),
            ),
          ),
        ],
      );
}

/// From the regions (D-079): one craft a day, in turn through every region, keyed to the reader's date (so the
/// same card all day, and in a test). It opens its region on the Heritage tab, where its law is.
class _CraftOfTheDay extends ConsumerWidget {
  const _CraftOfTheDay();
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final (region, craft) = craftOfDay(ref.watch(asOfProvider));
    final scheme = Theme.of(context).colorScheme;
    final where = [if (craft.town != null) craft.town!, jurisdictionName(region.jurisdiction)].join(', ');
    return Material(
      color: solidTint(context),
      borderRadius: BorderRadius.circular(18),
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: () => context.go('/heritage?region=${region.jurisdiction}'),
        child: Padding(
          padding: const EdgeInsets.all(14),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              MotifSwatch(craft.motif, size: 52),
              const SizedBox(width: 14),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text('FROM THE REGIONS · ${where.toUpperCase()}',
                        style: TextStyle(fontSize: 10, letterSpacing: 1.4, color: scheme.secondary,
                            fontWeight: FontWeight.w700)),
                    const SizedBox(height: 4),
                    Text(craft.name, style: const TextStyle(fontFamily: 'Spectral', fontSize: 19, height: 1.2)),
                    const SizedBox(height: 4),
                    Text(craft.note, style: const TextStyle(fontSize: 13, height: 1.45)),
                    const SizedBox(height: 6),
                    Text('Its region and the law that protects heritage there',
                        style: TextStyle(fontSize: 12, color: scheme.secondary, fontWeight: FontWeight.w600)),
                  ],
                ),
              ),
              const Icon(Icons.chevron_right, size: 20),
            ],
          ),
        ),
      ),
    );
  }
}

/// A jurisdiction: its name and what its laws are, opening the library filtered to it.
class _Tile extends StatelessWidget {
  final String jurisdiction;
  final String note;
  const _Tile({required this.jurisdiction, required this.note});
  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Material(
      color: scheme.surface,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16), side: BorderSide(color: scheme.outline)),
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: () => context.push('/library?jurisdiction=$jurisdiction'),
        child: Column(
          children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(14, 14, 10, 12),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  // a long name ('Khyber Pakhtunkhwa') shrinks to the tile rather than losing letters
                  FittedBox(
                    fit: BoxFit.scaleDown,
                    alignment: Alignment.centerLeft,
                    child: Text(jurisdictionName(jurisdiction),
                        maxLines: 1, style: const TextStyle(fontFamily: 'Spectral', fontSize: 19, height: 1.2)),
                  ),
                  const SizedBox(height: 4),
                  Row(
                    crossAxisAlignment: CrossAxisAlignment.end,
                    children: [
                      Expanded(
                        child: Text(note, maxLines: 2, overflow: TextOverflow.ellipsis,
                            style: TextStyle(fontSize: 12, height: 1.35, color: scheme.onSurface.withValues(alpha: .75))),
                      ),
                      const SizedBox(width: 6),
                      // the region's landmark (D-077): it names the jurisdiction at a glance; decorative to a screen
                      // reader, which reads the name above
                      RegionGlyph(jurisdiction, size: 30, color: scheme.secondary.withValues(alpha: .55)),
                    ],
                  ),
                ],
              ),
            ),
            if (heritageRegion(jurisdiction) case final region?) MotifBand(region.motif, height: 5),
          ],
        ),
      ),
    );
  }
}



/// The chat's door on Discover (D-336): type a question here, or open the conversation.
class _AskCard extends StatefulWidget {
  const _AskCard();
  @override
  State<_AskCard> createState() => _AskCardState();
}

class _AskCardState extends State<_AskCard> {
  final _q = TextEditingController();

  @override
  void dispose() {
    _q.dispose();
    super.dispose();
  }

  void _go() {
    final q = _q.text.trim();
    context.push(q.isEmpty ? '/chat' : '/chat?q=${Uri.encodeQueryComponent(q)}');
    _q.clear();
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Container(
      padding: const EdgeInsets.fromLTRB(20, 18, 20, 20),
      decoration: BoxDecoration(
        color: theme.colorScheme.surface,
        borderRadius: BorderRadius.circular(20),
        border: Border.all(color: theme.colorScheme.outline),
      ),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Row(children: [
          Icon(Icons.forum_outlined, color: theme.colorScheme.secondary),
          const SizedBox(width: 10),
          Text('ASK NIZAM',
              style: theme.textTheme.labelSmall?.copyWith(letterSpacing: 1.6, fontWeight: FontWeight.w700)),
        ]),
        const SizedBox(height: 8),
        Text('Ask a legal question in your own words.', style: theme.textTheme.titleMedium),
        const SizedBox(height: 4),
        Text('The answer is written from the law found for it, every sentence with its source.',
            style: theme.textTheme.bodySmall),
        const SizedBox(height: 14),
        TextField(
          controller: _q,
          textInputAction: TextInputAction.send,
          onSubmitted: (_) => _go(),
          decoration: InputDecoration(
            hintText: 'e.g. Can my landlord evict me without notice?',
            border: OutlineInputBorder(borderRadius: BorderRadius.circular(24)),
            contentPadding: const EdgeInsets.symmetric(horizontal: 18, vertical: 12),
            suffixIcon: IconButton(tooltip: 'Ask', onPressed: _go, icon: const Icon(Icons.send)),
          ),
        ),
      ]),
    );
  }
}
