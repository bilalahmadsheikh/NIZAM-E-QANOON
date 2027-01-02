import 'dart:async';
import 'package:flutter/material.dart' show AppLifecycleListener, ThemeMode;
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:http/http.dart' as http;
import '../contracts/library_models.g.dart';
import '../data/area_store.dart';
import '../data/library_repository.dart';
import '../domain/course.dart';
import '../domain/court_fee.dart';
import '../domain/forum.dart';
import '../domain/limits.dart';
import '../domain/reading_mode.dart';
import '../platform/source_actions.dart';
export '../domain/reading_mode.dart';
export '../data/library_repository.dart' show LibraryFailure, SseEvent, unavailableMessage;

String pakistanDate() => DateTime.now()
    .toUtc()
    .add(const Duration(hours: 5))
    .toIso8601String()
    .substring(0, 10);

/// The date the law is read at (INV-5). It is never remembered: a past date left over from last week would be a wrong answer today. An app
/// left open overnight moves to the new day when it is next looked at, unless the reader chose a date (D-468).
final asOfProvider = StateProvider<String>((ref) {
  final opened = pakistanDate();
  final life = AppLifecycleListener(onResume: () {
    if (ref.controller.state == opened && pakistanDate() != opened) ref.invalidateSelf();
  });
  ref.onDispose(life.dispose);
  return opened;
});
/// The phone's own light or dark until the reader keeps one (D-468).
final appearanceProvider = StateNotifierProvider<Kept<ThemeMode>, ThemeMode>((ref) =>
    Kept(Remembered.appearance, ThemeMode.system, (m) => m.name, (word) => ThemeMode.values.where((m) => m.name == word).firstOrNull));
final readerSizeProvider = StateNotifierProvider<Kept<double>, double>((ref) => Kept(Remembered.textSize, 19.0, (v) => '${v.round()}', (word) {
      final size = double.tryParse(word);
      return size != null && size >= 15 && size <= 29 ? size : null;
    }));
final urduContentProvider = StateProvider<bool>((ref) => false);
final sourceActionsProvider = Provider<SourceActions>((ref) => SourceActions());
/// The one backend address: the library and the document factory (state/documents_state.dart) both read it.
const apiBaseUrl = String.fromEnvironment('API_BASE_URL', defaultValue: 'http://10.0.2.2:8080');
final repositoryProvider = Provider<LibraryRepository>((ref) {
  final client = http.Client();
  ref.onDispose(client.close);
  return LibraryRepository(client, apiBaseUrl);
});

typedef CatalogueQuery = ({String q, String jurisdiction, String kind});
typedef ChildQuery = ({String instrument, String? parent});

class Paged<T> {
  final List<T> items;
  final String? next;
  final bool loadingMore;
  final Object? moreError;
  const Paged(
    this.items,
    this.next, {
    this.loadingMore = false,
    this.moreError,
  });
}

/// One request in flight; dispose prevents stale searches updating a new screen.
class Pager<T> extends StateNotifier<AsyncValue<Paged<T>>> {
  final Future<(List<T>, String?)> Function(String?) fetch;
  bool _closed = false;
  Pager(this.fetch) : super(const AsyncLoading()) {
    reload();
  }
  Future<void> reload() async {
    state = const AsyncLoading();
    try {
      final (items, next) = await fetch(null);
      if (!_closed) state = AsyncData(Paged(items, next));
    } catch (e, s) {
      if (!_closed) state = AsyncError(e, s);
    }
  }

  Future<void> more() async {
    final previous = state.valueOrNull;
    if (previous == null || previous.next == null || previous.loadingMore) {
      return;
    }
    state = AsyncData(Paged(previous.items, previous.next, loadingMore: true));
    try {
      final (items, next) = await fetch(previous.next);
      if (!_closed) {
        state = AsyncData(Paged([...previous.items, ...items], next));
      }
    } catch (e) {
      if (!_closed) {
        state = AsyncData(Paged(previous.items, previous.next, moreError: e));
      }
    }
  }

  @override
  void dispose() {
    _closed = true;
    super.dispose();
  }
}

final catalogueProvider = StateNotifierProvider.autoDispose
    .family<Pager<Instrument>, AsyncValue<Paged<Instrument>>, CatalogueQuery>((
      ref,
      query,
    ) {
      final repo = ref.watch(repositoryProvider);
      final day = ref.watch(asOfProvider);
      return Pager((after) async {
        final page = await repo.instruments(
          asOf: day,
          q: query.q,
          jurisdiction: query.jurisdiction,
          kind: query.kind,
          after: after,
        );
        return (page.items, page.next_cursor);
      });
    });
final childrenProvider = StateNotifierProvider.autoDispose
    .family<Pager<Node>, AsyncValue<Paged<Node>>, ChildQuery>((ref, query) {
      final repo = ref.watch(repositoryProvider);
      final day = ref.watch(asOfProvider);
      return Pager((after) async {
        final page = await repo.children(
          query.instrument,
          day,
          parent: query.parent,
          after: after,
        );
        return (page.items, page.next_cursor);
      });
    });
final instrumentProvider = FutureProvider.autoDispose
    .family<InstrumentResult, String>(
      (ref, id) =>
          ref.watch(repositoryProvider).instrument(id, ref.watch(asOfProvider)),
    );
final provisionProvider = FutureProvider.autoDispose
    .family<ProvisionResult, String>(
      (ref, id) =>
          ref.watch(repositoryProvider).provision(id, ref.watch(asOfProvider)),
    );

/// The reading mode (domain/reading_mode.dart): density and tools, never a different law or status.
final readingModeProvider = StateNotifierProvider<Kept<ReadingMode>, ReadingMode>((ref) => Kept(
    Remembered.reader, ReadingMode.everyday, (m) => m.name, (word) => ReadingMode.values.where((m) => m.name == word).firstOrNull));

/// One choice, remembered on the device (D-432, D-468): read once at start, written whenever the reader changes it. A choice made
/// before the device has answered is never overwritten by the older one.
class Kept<T> extends StateNotifier<T> {
  final Remembered _where;
  final String Function(T) _word;
  final T? Function(String) _read;
  /// told whether the reader has ever chosen, once the device has answered and again when they choose
  final void Function(bool chosen)? _known;
  bool _chosen = false;
  Kept(this._where, super.state, this._word, this._read, [this._known]) {
    _where.load().then((word) {
      if (!mounted || _chosen) return;
      final saved = word == null ? null : _read(word);
      if (saved != null) state = saved;
      _known?.call(saved != null);
    });
  }
  void choose(T value) {
    _chosen = true;
    state = value;
    _known?.call(true);
    _where.save(_word(value));
  }
}

/// A law's served sections, paged ahead of the reader's scroll. The served count and the law's serving record
/// arrive with the first page and are kept beside the list.
final sectionsHeadProvider = StateProvider.family<SectionPage?, SectionsQuery>((ref, q) => null);

/// A law's sections, or only those [find] names: '' for all of them.
typedef SectionsQuery = ({String law, String find});

final sectionsProvider = StateNotifierProvider.autoDispose
    .family<Pager<SectionItem>, AsyncValue<Paged<SectionItem>>, SectionsQuery>((ref, q) {
  final repo = ref.watch(repositoryProvider);
  final day = ref.watch(asOfProvider);
  final territory = ref.watch(territoryProvider);
  final link = ref.keepAlive();
  Timer? timer;
  ref.onCancel(() => timer = Timer(const Duration(minutes: 5), link.close));
  ref.onResume(() => timer?.cancel());
  ref.onDispose(() => timer?.cancel());
  return Pager((after) async {
    final page = await repo.sections(q.law, day, territory: territory, find: q.find, after: after);
    if (after == null) {
      Future.microtask(() => ref.read(sectionsHeadProvider(q).notifier).state = page);
    }
    return (page.items, page.next_cursor);
  });
});

/// The home carousel: one small request, kept for the session.
final popularProvider = FutureProvider<CollectionPage>(
  (ref) => ref.watch(repositoryProvider).popular(ref.watch(asOfProvider)),
);

/// Laws dealing with a subject, with the units that say it; only for a query of two letters or more.
final subjectProvider = FutureProvider.autoDispose.family<SubjectPage, CatalogueQuery>((ref, query) =>
    ref.watch(repositoryProvider).subjectSearch(query.q, ref.watch(asOfProvider),
        jurisdiction: query.jurisdiction, kind: query.kind));

/// The reader's previous / next units, fetched beside the text (never in its way).
final neighboursProvider = FutureProvider.autoDispose.family<Neighbours, String>((ref, id) =>
    ref.watch(repositoryProvider).neighbours(id, ref.watch(asOfProvider), territory: ref.watch(territoryProvider)));

/// The Constitution's page: the Constitution, its amendments and the texts around it, as at the chosen date.
final constitutionProvider = FutureProvider<ConstitutionPage>(
  (ref) => ref.watch(repositoryProvider).constitution(ref.watch(asOfProvider)),
);

/// The Heritage tab: each region's heritage law and the questions it answers, as at the chosen date (D-077).
final heritageProvider = FutureProvider<HeritagePage>(
  (ref) => ref.watch(repositoryProvider).heritage(ref.watch(asOfProvider)),
);

/// The reader's territory ('' = none chosen: every law is returned, each with its own reach). Part of the scope,
/// like the date: a Punjab reader must not be served a law that does not run in Punjab (docs/04 Â§6).
/// Remembered on the device and read at start, so the library and the chat use it from the first page (D-468).
final territoryProvider = StateNotifierProvider<Kept<String>, String>((ref) => Kept(Remembered.area, '', (area) => area, (word) => word,
    (chosen) => ref.read(areaChosenProvider.notifier).state = chosen));

/// null until the device has been asked; then whether the reader has ever said where they live
final areaChosenProvider = StateProvider<bool?>((ref) => null);

/// The language answers are written in for this reader (D-367): 'en' or 'ur'. Remembered on the device
/// (Remembered.language). The law's own words stay in the enacted language whatever is chosen.
final answerLanguageProvider = StateNotifierProvider<Kept<String>, String>(
    (ref) => Kept(Remembered.language, 'en', (l) => l, (word) => word == 'ur' ? 'ur' : 'en'));

/// Which court or office a trouble goes to (docs/06 §8, D-477)
final troublesProvider = FutureProvider<List<TroubleGroup>>((ref) => ref.watch(repositoryProvider).troubles());
final placeProvider = FutureProvider.autoDispose.family<ForumAnswer, ({String trouble, String area})>(
    (ref, key) => ref.watch(repositoryProvider).place(key.trouble, key.area));

/// How a case goes, stage by stage (docs/06 §10, D-495)
final coursesProvider = FutureProvider<List<CourseAbout>>((ref) => ref.watch(repositoryProvider).courses());
final courseProvider =
    FutureProvider.autoDispose.family<Course, ({String key, String area})>((ref, k) => ref.watch(repositoryProvider).course(k.key, k.area));

/// The court fee (docs/06 §8, D-476)
final feeKindsProvider = FutureProvider<List<FeeKind>>((ref) => ref.watch(repositoryProvider).feeKinds());
final courtFeeProvider = FutureProvider.autoDispose.family<CourtFee, ({String kind, String area, String amount})>(
    (ref, key) => ref.watch(repositoryProvider).courtFee(key.kind, key.area, key.amount));

/// Time limits (docs/06 §7): what people ask one for, and the cases the law prints for it.
final limitSituationsProvider = FutureProvider<List<LimitGroup>>((ref) => ref.watch(repositoryProvider).limitSituations());
final limitCasesProvider = FutureProvider.autoDispose.family<LimitCases, ({String area, String about, String q})>(
    (ref, key) => ref.watch(repositoryProvider).limitCases(key.area, about: key.about, q: key.q));

// ------------------------------------------------------------------------------------------ precedent (D-184)

/// Keeps a read for five minutes after its last screen closes: going back to a judgment and forward again, or from a
/// judgment to a cited law and back, costs no request. The date is part of the key through ref.watch.
void _keepFiveMinutes(Ref ref) {
  final link = ref.keepAlive();
  Timer? timer;
  ref.onCancel(() => timer = Timer(const Duration(minutes: 5), link.close));
  ref.onResume(() => timer?.cancel());
  ref.onDispose(() => timer?.cancel());
}

/// The courts and what is held of each: one small request, kept for the session.
final courtsProvider = FutureProvider<CourtsPage>((ref) => ref.watch(repositoryProvider).courts());

/// A court's judgments, newest first, a page at a time.
final courtJudgmentsProvider = StateNotifierProvider.autoDispose
    .family<Pager<JudgmentCard>, AsyncValue<Paged<JudgmentCard>>, String>((ref, court) {
  final repo = ref.watch(repositoryProvider);
  final day = ref.watch(asOfProvider);
  return Pager((after) async {
    final page = await repo.courtJudgments(court, day, after: after);
    return (page.items, page.next_cursor);
  });
});

final judgmentProvider = FutureProvider.autoDispose.family<JudgmentPage, String>((ref, id) {
  _keepFiveMinutes(ref);
  return ref.watch(repositoryProvider).judgment(id, ref.watch(asOfProvider));
});
final citedByProvider = FutureProvider.autoDispose.family<JudgmentList, String>((ref, id) {
  _keepFiveMinutes(ref);
  return ref.watch(repositoryProvider).citedBy(id, ref.watch(asOfProvider));
});
final historyProvider = FutureProvider.autoDispose.family<HistoryPage, String>((ref, id) {
  _keepFiveMinutes(ref);
  return ref.watch(repositoryProvider).history(id, ref.watch(asOfProvider));
});
final summaryProvider = FutureProvider.autoDispose.family<SummaryPage, String>((ref, id) {
  _keepFiveMinutes(ref);
  return ref.watch(repositoryProvider).summary(id, ref.watch(asOfProvider));
});

/// Which decisions citing a section or a law, and in which order ('recent' newest first, or 'relevant').
typedef CitingQuery = ({String scope, String id, String order});

/// The first few decisions citing a section or a law, shown beside its text: a preview, never in the text's way.
final citingPreviewProvider = FutureProvider.autoDispose.family<CitingPage, CitingQuery>((ref, q) {
  _keepFiveMinutes(ref);
  return ref.watch(repositoryProvider).citing(q.scope, q.id, ref.watch(asOfProvider), order: q.order, limit: 5);
});

/// The full list of decisions citing a section or a law, paged by offset.
final citingProvider = StateNotifierProvider.autoDispose
    .family<Pager<JudgmentCard>, AsyncValue<Paged<JudgmentCard>>, CitingQuery>((ref, q) {
  final repo = ref.watch(repositoryProvider);
  final day = ref.watch(asOfProvider);
  return Pager((after) async {
    final page = await repo.citing(q.scope, q.id, day, order: q.order, offset: int.tryParse(after ?? '') ?? 0);
    Future.microtask(() => ref.read(citingHeadProvider(q).notifier).state = page);
    return (page.items, page.next_offset?.toString());
  });
});
final citingHeadProvider = StateProvider.family<CitingPage?, CitingQuery>((ref, q) => null);

/// Judgments bearing on a question; only for a query of two letters or more.
final precedentSearchProvider = FutureProvider.autoDispose.family<PrecedentSearchPage, ({String q, String court})>(
    (ref, query) => ref.watch(repositoryProvider).precedentSearch(query.q, ref.watch(asOfProvider), court: query.court));

/// A unit and its served subtree. Kept for five minutes after the screen closes, so going back to a section and
/// forward again costs no request; the date and territory are part of the key through ref.watch.
final unitTextProvider = FutureProvider.autoDispose.family<UnitText, String>((ref, id) async {
  // the countdown starts only when the last screen showing this unit closes, and stops if one comes back
  final link = ref.keepAlive();
  Timer? timer;
  ref.onCancel(() => timer = Timer(const Duration(minutes: 5), link.close));
  ref.onResume(() => timer?.cancel());
  ref.onDispose(() => timer?.cancel());
  return ref.watch(repositoryProvider).unitText(
        id,
        ref.watch(asOfProvider),
        territory: ref.watch(territoryProvider),
      );
});
