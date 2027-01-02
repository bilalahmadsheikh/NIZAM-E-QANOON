import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:http/http.dart' as http;
import '../data/documents_repository.dart';
import '../domain/documents_models.dart';
import '../platform/document_files.dart';
import 'library_state.dart' show apiBaseUrl, territoryProvider;

export '../data/documents_repository.dart' show DocumentFailure;

/// The document factory shares the library's one base address (`--dart-define=API_BASE_URL=...`).
final documentsRepositoryProvider = Provider<DocumentsRepository>((ref) {
  final client = http.Client();
  ref.onDispose(client.close);
  return DocumentsRepository(client, apiBaseUrl);
});

final documentFilesProvider = Provider<DocumentFiles>((ref) => DeviceDocumentFiles());

/// The steps start from the reader's own area (Settings, D-468), else Punjab, which has the most process data; the server says what
/// it covers.
final documentProvinceProvider = StateProvider<String>((ref) {
  final area = ref.watch(territoryProvider);
  return area.isEmpty ? 'punjab' : area;
});

final documentsHealthProvider = FutureProvider.autoDispose<DocumentsHealth>(
  (ref) => ref.watch(documentsRepositoryProvider).health(),
);

final documentCategoriesProvider = FutureProvider.autoDispose<List<DocumentCategory>>(
  (ref) => ref.watch(documentsRepositoryProvider).categories(),
);

typedef DocumentQuery = ({String category, String q});

final documentSearchProvider = FutureProvider.autoDispose.family<List<DocumentSummary>, DocumentQuery>(
  (ref, query) => ref.watch(documentsRepositoryProvider).templates(category: query.category, q: query.q),
);

final documentDetailProvider = FutureProvider.autoDispose.family<DocumentDetail, String>(
  (ref, id) => ref.watch(documentsRepositoryProvider).detail(id),
);

typedef ChecklistQuery = ({String id, String province});

final documentChecklistProvider = FutureProvider.autoDispose.family<DocumentChecklist, ChecklistQuery>(
  (ref, query) => ref.watch(documentsRepositoryProvider).checklist(query.id, province: query.province),
);

/// The management token, typed by the person who manages templates. Held in memory only: it is never written to
/// disk, and it is gone when the app closes.
final documentAdminTokenProvider = StateProvider<String>((ref) => '');

/// Every template with its review status; needs a token. Reloaded after each change.
final managedDocumentsProvider = FutureProvider.autoDispose<List<ManagedDocument>>((ref) {
  final token = ref.watch(documentAdminTokenProvider);
  return ref.watch(documentsRepositoryProvider).adminTemplates(token);
});
