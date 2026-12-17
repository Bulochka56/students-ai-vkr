import 'dart:typed_data';

import 'package:flutter_test/flutter_test.dart';
import 'package:image_picker/image_picker.dart';
import 'package:students_notes/api/mock_notes_api.dart';
import 'package:students_notes/api/notes_api.dart';
import 'package:students_notes/models.dart';

void main() {
  final api = MockNotesApi(delay: Duration.zero);
  final photo = XFile.fromData(Uint8List.fromList([1, 2, 3]), name: 'p.jpg');

  test('загрузка, чтение, список, удаление', () async {
    final id = (await api.uploadNote([photo, photo])).noteId;
    final note = await api.getNote(id);
    expect(note.pages.length, 2);
    expect((await api.listNotes()).length, 1);
    await api.deleteNote(id);
    expect(api.getNote(id), throwsA(isA<ApiException>()));
  });

  test('чат: ответ с источником и отказ', () async {
    final id = (await api.uploadNote([photo])).noteId;
    final ok = await api.chat(id, 'Что такое производная?');
    expect(ok.answerable, isTrue);
    expect(ok.sources, isNotEmpty);
    final no = await api.chat(id, 'Кто выиграл чемпионат?');
    expect(no.answerable, isFalse);
    expect(no.sources, isEmpty);
  });

  test('разбор JSON по формату backend', () {
    final n = Note.fromJson({
      'note_id': 'a',
      'status': 'ready',
      'created_at': '2026-12-05T10:00:00Z',
      'text': 'т',
      'pages': [
        {'index': 0, 'text': 'т', 'ocr_engine': 'stub', 'confidence': 1}
      ],
      'subject': null,
      'topic': null,
      'summary': null,
    });
    expect(n.id, 'a');
    expect(n.pages.single.confidence, 1.0);
    final c = ChatAnswer.fromJson({
      'answer': 'x',
      'sources': [
        {'page': 1, 'fragment': 'f'}
      ],
      'answerable': true
    });
    expect(c.sources.single.page, 1);
  });
}
