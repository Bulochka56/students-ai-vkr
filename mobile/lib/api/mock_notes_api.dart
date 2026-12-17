import 'package:image_picker/image_picker.dart';

import '../models.dart';
import 'notes_api.dart';

/// Мок-реализация по api_spec.md: ответы выдуманы, задержки имитируют сеть.
class MockNotesApi implements NotesApi {
  final Duration delay;
  final Map<String, Note> _notes = {};
  int _counter = 0;

  MockNotesApi({this.delay = const Duration(milliseconds: 600)});

  Future<void> _wait() => Future<void>.delayed(delay);

  @override
  Future<NoteUpload> uploadNote(List<XFile> pages) async {
    if (pages.isEmpty) throw ApiException('Нет файлов', statusCode: 422);
    await _wait();
    final id = 'mock-${++_counter}';
    final texts = [
      for (var i = 0; i < pages.length; i++)
        PageText(
          index: i,
          text: 'Распознанный текст страницы ${i + 1} (мок). Производная функции '
              'характеризует скорость её изменения.',
          ocrEngine: 'mock',
          confidence: 0.9,
        ),
    ];
    _notes[id] = Note(
      id: id,
      status: 'ready',
      createdAt: DateTime.now(),
      text: texts.map((p) => p.text).join('\n\n'),
      pages: texts,
      subject: 'Математический анализ',
      topic: 'Производная',
      summary: 'Конспект о понятии производной и её смысле как скорости изменения (мок).',
    );
    return NoteUpload(noteId: id, status: 'ready', pages: pages.length);
  }

  @override
  Future<Note> getNote(String id) async {
    await _wait();
    final n = _notes[id];
    if (n == null) throw ApiException('Конспект не найден', statusCode: 404);
    return n;
  }

  @override
  Future<List<Note>> listNotes({String? subject, String? topic, String? query}) async {
    await _wait();
    final q = query?.toLowerCase();
    return _notes.values
        .where((n) => subject == null || n.subject == subject)
        .where((n) => topic == null || n.topic == topic)
        .where((n) => q == null || q.isEmpty || n.text.toLowerCase().contains(q))
        .toList()
      ..sort((a, b) => (b.createdAt ?? DateTime(0)).compareTo(a.createdAt ?? DateTime(0)));
  }

  @override
  Future<ChatAnswer> chat(String id, String question) async {
    await _wait();
    final n = _notes[id];
    if (n == null) throw ApiException('Конспект не найден', statusCode: 404);
    if (question.trim().isEmpty) throw ApiException('Пустой вопрос', statusCode: 422);
    if (question.toLowerCase().contains('производн')) {
      return const ChatAnswer(
        answer: 'Производная характеризует скорость изменения функции.',
        sources: [
          ChatSource(page: 1, fragment: 'Производная функции характеризует скорость её изменения.'),
        ],
        answerable: true,
      );
    }
    return const ChatAnswer(
      answer: 'В этой лекции ответа на вопрос нет.',
      sources: [],
      answerable: false,
    );
  }

  @override
  Future<void> deleteNote(String id) async {
    await _wait();
    if (_notes.remove(id) == null) throw ApiException('Конспект не найден', statusCode: 404);
  }
}
