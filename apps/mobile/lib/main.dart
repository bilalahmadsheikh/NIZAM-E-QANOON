import 'dart:ui' show PointerDeviceKind;
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'design/embroidery.dart';
import 'design/theme.dart';
import 'domain/diary.dart';
import 'domain/documents_models.dart';
import 'domain/limits.dart';
import 'domain/server_address.dart';
import 'data/courtroom_launcher.dart' show nomosphereBaseUrl;
import 'presentation/course.dart';
import 'presentation/catalogue.dart';
import 'presentation/constitution.dart';
import 'presentation/court_fee.dart';
import 'presentation/diary.dart';
import 'presentation/discover.dart';
import 'presentation/document_checklist.dart';
import 'presentation/document_form.dart';
import 'presentation/documents.dart';
import 'presentation/documents_manage.dart';
import 'presentation/heritage.dart';
import 'presentation/judgment.dart';
import 'presentation/library.dart';
import 'presentation/settings.dart';
import 'presentation/simulation.dart';
import 'presentation/start_here.dart';
import 'presentation/time_limits.dart';
import 'presentation/search.dart';
import 'presentation/where_to_go.dart';
import 'presentation/sign_in.dart';
import 'presentation/chat.dart';
import 'presentation/precedent.dart';
import 'presentation/reader.dart';
import 'state/library_state.dart';

void main() {
  for (final address in const [apiBaseUrl, nomosphereBaseUrl]) {
    if (!serverAddressAllowed(address)) return runApp(UnprotectedServer(address: address));
  }
  runApp(const ProviderScope(child: NizamApp()));
}

/// Shown in place of the app by a build whose server would be reached without https (D-467).
class UnprotectedServer extends StatelessWidget {
  final String address;
  const UnprotectedServer({super.key, required this.address});
  @override
  Widget build(BuildContext context) => MaterialApp(
        home: Scaffold(
          body: Center(
            child: Padding(
              padding: const EdgeInsets.all(28),
              child: Text('This copy of Nizam was built for $address, a connection that is not protected, so it will not send '
                  'anything there. Install a copy built for an https address.'),
            ),
          ),
        ),
      );
}

const _jurisdictions = ['fed', 'punjab', 'sindh', 'kp', 'balochistan', 'ict', 'ajk', 'gb'];
const _kinds = ['act', 'ordinance', 'constitution', 'rules', 'regulation', 'order', 'sro', 'notification'];

/// Every page comes in through a stitched seam (D-084): the page fades up while a thread is run across its top.
Page<void> _stitched(GoRouterState state, Widget child) => CustomTransitionPage<void>(
      key: state.pageKey,
      child: child,
      transitionDuration: const Duration(milliseconds: 380),
      reverseTransitionDuration: const Duration(milliseconds: 200),
      transitionsBuilder: (context, animation, secondary, child) => StitchTransition(animation: animation, child: child),
    );

final routerProvider = Provider<GoRouter>((ref) {
  final router = GoRouter(
    routes: [
      GoRoute(path: '/', pageBuilder: (context, state) => _stitched(state, const DiscoverScreen())),
      // D-465: where a reader starts, by what brought them
      GoRoute(path: '/start/:id', pageBuilder: (context, state) => _stitched(state, StartingPointScreen(id: state.pathParameters['id']!))),
      GoRoute(
        path: '/library',
        pageBuilder: (context, state) {
          final p = state.uri.queryParameters;
          return _stitched(
            state,
            CatalogueScreen(
              key: ValueKey(state.uri.toString()),
              initialQuery: p['q'] ?? '',
              initialJurisdiction: _jurisdictions.contains(p['jurisdiction']) ? p['jurisdiction']! : '',
              initialKind: _kinds.contains(p['kind']) ? p['kind']! : '',
            ),
          );
        },
      ),
      GoRoute(path: '/where', pageBuilder: (context, state) => _stitched(state, const WhereToGoScreen()), routes: [
        GoRoute(path: ':trouble', pageBuilder: (context, state) => _stitched(state, PlaceScreen(trouble: state.pathParameters['trouble']!))),
      ]),
      GoRoute(path: '/course/:key', pageBuilder: (context, state) => _stitched(state, CourseScreen(course: state.pathParameters['key']!))),
      GoRoute(path: '/dates', pageBuilder: (context, state) => _stitched(state, const DiaryScreen()), routes: [
        GoRoute(path: 'new', pageBuilder: (context, state) => _stitched(state, DiaryEntryScreen(given: state.extra is DiaryDate ? state.extra as DiaryDate : null))),
      ]),
      GoRoute(path: '/fees', pageBuilder: (context, state) => _stitched(state, CourtFeeScreen(kind: state.uri.queryParameters['kind'] ?? ''))),
      GoRoute(
        path: '/limits',
        pageBuilder: (context, state) => _stitched(state, const TimeLimitsScreen()),
        routes: [
          GoRoute(
              path: 'cases',
              pageBuilder: (context, state) =>
                  _stitched(state, LimitCasesScreen(about: state.uri.queryParameters['about'] ?? '', q: state.uri.queryParameters['q'] ?? ''))),
          GoRoute(
              path: 'day/:id',
              pageBuilder: (context, state) => _stitched(
                  state, LastDayScreen(id: state.pathParameters['id']!, chosen: state.extra is LimitCase ? state.extra as LimitCase : null))),
        ],
      ),
      GoRoute(path: '/constitution', pageBuilder: (context, state) => _stitched(state, const ConstitutionScreen())),
      GoRoute(
        path: '/instrument/:id',
        pageBuilder: (context, state) => _stitched(state, InstrumentScreen(
            id: state.pathParameters['id']!, find: state.uri.queryParameters['find'] ?? '')),
      ),
      GoRoute(
        path: '/provision/:id',
        pageBuilder: (context, state) => _stitched(
            state,
            ProvisionScreen(
                key: ValueKey(state.uri.toString()),
                id: state.pathParameters['id']!,
                quotes: state.uri.queryParametersAll['quote'] ?? const [])),
      ),
      // Nomosphere, the courtroom practice service (D-323)
      GoRoute(path: '/search', pageBuilder: (context, state) => _stitched(state, SearchScreen(initial: state.uri.queryParameters['q'] ?? ''))),
      GoRoute(path: '/settings', pageBuilder: (context, state) => _stitched(state, const SettingsScreen())),
      // accounts, proposed (D-343): drawn, wired to nothing until the sign-in method is chosen
      GoRoute(path: '/sign-in', pageBuilder: (context, state) => _stitched(state, const SignInScreen())),
      GoRoute(path: '/chat', pageBuilder: (context, state) => _stitched(state, ChatScreen(initial: state.uri.queryParameters['q'] ?? ''))),
      // D-421: the Simulation tab opens or installs Nomosphere, the 3D courtroom app; the text hearing is gone (owner)
      GoRoute(path: '/simulation', pageBuilder: (context, state) => _stitched(state, const SimulationScreen())),
      GoRoute(path: '/nomosphere', redirect: (context, state) => '/simulation'),
      // precedent (D-184): the Judgments tab, a court's decisions, one judgment, and the decisions citing a law
      GoRoute(path: '/judgments', pageBuilder: (context, state) => _stitched(state, PrecedentScreen(initial: state.uri.queryParameters['q'] ?? ''))),
      GoRoute(
        path: '/court/:code',
        pageBuilder: (context, state) => _stitched(state, CourtScreen(code: state.pathParameters['code']!)),
      ),
      GoRoute(
        path: '/judgment/:id',
        pageBuilder: (context, state) => _stitched(
            state,
            JudgmentScreen(
                key: ValueKey(state.uri.toString()),
                id: state.pathParameters['id']!,
                paragraph: state.uri.queryParameters['paragraph'])),
      ),
      GoRoute(
        path: '/citing/:scope/:id',
        pageBuilder: (context, state) => _stitched(
            state,
            CitingScreen(
              scope: state.pathParameters['scope'] == 'instrument' ? 'instrument' : 'provision',
              id: state.pathParameters['id']!,
              order: state.uri.queryParameters['order'] ?? 'recent',
              noun: state.uri.queryParameters['noun'] ?? 'law',
            )),
      ),
      // the document factory (D-320): the Documents tab, one document's form, its checklist, and template management.
      // /documents/manage is listed before /documents/:id so that "manage" is not read as a document id.
      GoRoute(
        path: '/documents',
        pageBuilder: (context, state) {
          final p = state.uri.queryParameters;
          return _stitched(
            state,
            DocumentsScreen(
              key: ValueKey(state.uri.toString()),
              initialCategory: p['category'] ?? '',
              initialQuery: p['q'] ?? '',
            ),
          );
        },
      ),
      GoRoute(path: '/documents/manage', pageBuilder: (context, state) => _stitched(state, const DocumentsManageScreen())),
      GoRoute(
        path: '/documents/:id',
        pageBuilder: (context, state) =>
            _stitched(state, DocumentFormScreen(
                key: ValueKey(state.pathParameters['id']),
                documentId: state.pathParameters['id']!,
                draft: state.extra is DocumentDraft ? state.extra! as DocumentDraft : null)),
      ),
      GoRoute(
        path: '/documents/:id/checklist',
        pageBuilder: (context, state) => _stitched(state, DocumentChecklistScreen(documentId: state.pathParameters['id']!)),
      ),
      // ?region= opens a region's panel (the home page's craft of the day, D-079)
      GoRoute(
        path: '/heritage',
        pageBuilder: (context, state) => _stitched(
            state,
            HeritageScreen(
                key: ValueKey(state.uri.queryParameters['region']), region: state.uri.queryParameters['region'])),
      ),
    ],
  );
  ref.onDispose(router.dispose);
  return router;
});

/// Lists scroll by drag from any pointer. Flutter's default leaves mouse and trackpad out of the drag devices, so on
/// an emulator driven by a mouse, a desktop build or a laptop touchpad a sideways list (the home shelf) could not be
/// dragged at all -- a vertical wheel never scrolls a horizontal list.
class _AnyPointerScroll extends MaterialScrollBehavior {
  const _AnyPointerScroll();
  @override
  Set<PointerDeviceKind> get dragDevices => PointerDeviceKind.values.toSet();
}

final _messenger = GlobalKey<ScaffoldMessengerState>();

class NizamApp extends ConsumerWidget {
  const NizamApp({super.key});
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    // D-436: an answer takes a minute or two and the reader may be reading a section by then; they are told once
    ref.listen(chatDoneProvider, (_, ex) {
      final router = ref.read(routerProvider);
      if (ex == null || router.routerDelegate.currentConfiguration.last.matchedLocation == '/chat') return;
      _messenger.currentState?.showSnackBar(SnackBar(
        duration: const Duration(seconds: 8),
        content: Text(ex.answer?['outcome'] == 'answer' ? 'Your answer is ready.' : 'Your question has a reply.'),
        action: SnackBarAction(label: 'Open', onPressed: () => router.push('/chat')),
      ));
    });
    return MaterialApp.router(
        scaffoldMessengerKey: _messenger,
        title: 'Nizam-e-Qanoon',
        debugShowCheckedModeBanner: false,
        scrollBehavior: const _AnyPointerScroll(),
        theme: Stamp.theme(false),
        darkTheme: Stamp.theme(true),
        themeMode: ref.watch(appearanceProvider),
        routerConfig: ref.watch(routerProvider),
      );
  }
}
