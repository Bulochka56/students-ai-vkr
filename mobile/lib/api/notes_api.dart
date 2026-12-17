import 'package:image_picker/image_picker.dart';

import '../models.dart';

/// Клиент API бэкенда (shared/api_spec.md). Две реализации:
/// MockNotesApi (без сервера) и HttpNotesApi (настоящий бэкенд).
abstract class NotesApi {
  /// POST /notes: загрузить фото страниц по порядку, вернуть note_id.
  Future<NoteUpload> uploadNote(List<XFile> pages);

  /// GET /notes/{id}
  Future<Note> getNote(String id);

  /// GET /notes с фильтрами и поиском.
  Future<List<Note>> listNotes({String? subject, String? topic, String? query});

  /// POST /notes/{id}/chat
  Future<ChatAnswer> chat(String id, String question);

  /// DELETE /notes/{id}
  Future<void> deleteNote(String id);
}

class ApiException implements Exception {
  final int? statusCode;
  final String message;
  ApiException(this.message, {this.statusCode});
  @override
  String toString() => message;
}
