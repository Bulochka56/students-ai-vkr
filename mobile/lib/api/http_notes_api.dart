import 'dart:convert';

import 'package:http/http.dart' as http;
import 'package:http_parser/http_parser.dart';
import 'package:image_picker/image_picker.dart';

import '../models.dart';
import 'notes_api.dart';

/// Реальный клиент. Формат по backend/README.md.
class HttpNotesApi implements NotesApi {
  final Uri base;
  final http.Client _client;

  HttpNotesApi(String baseUrl, {http.Client? client})
      : base = Uri.parse(baseUrl),
        _client = client ?? http.Client();

  Uri _u(String path, [Map<String, String>? query]) =>
      base.replace(path: path, queryParameters: query);

  Map<String, dynamic> _json(http.Response r) {
    if (r.statusCode < 200 || r.statusCode >= 300) {
      var detail = 'Ошибка сервера ${r.statusCode}';
      try {
        final body = jsonDecode(utf8.decode(r.bodyBytes));
        if (body is Map && body['detail'] is String) detail = body['detail'] as String;
      } catch (_) {}
      throw ApiException(detail, statusCode: r.statusCode);
    }
    return jsonDecode(utf8.decode(r.bodyBytes)) as Map<String, dynamic>;
  }

  @override
  Future<NoteUpload> uploadNote(List<XFile> pages) async {
    final req = http.MultipartRequest('POST', _u('/notes'));
    for (final p in pages) {
      final name = p.name.isEmpty ? 'page.jpg' : p.name;
      final extension = name.split('.').last.toLowerCase();
      final mimeType = switch (extension) {
        'jpg' || 'jpeg' => 'image/jpeg',
        'png' => 'image/png',
        'heic' => 'image/heic',
        'webp' => 'image/webp',
        _ => p.mimeType ?? 'application/octet-stream',
      };
      req.files.add(http.MultipartFile.fromBytes('files', await p.readAsBytes(),
          filename: name, contentType: MediaType.parse(mimeType)));
    }
    final r = await http.Response.fromStream(await _client.send(req));
    return NoteUpload.fromJson(_json(r));
  }

  @override
  Future<Note> getNote(String id) async => Note.fromJson(_json(await _client.get(_u('/notes/$id'))));

  @override
  Future<List<Note>> listNotes({String? subject, String? topic, String? query}) async {
    final qp = <String, String>{
      if (subject != null) 'subject': subject,
      if (topic != null) 'topic': topic,
      if (query != null && query.isNotEmpty) 'q': query,
    };
    final j = _json(await _client.get(_u('/notes', qp.isEmpty ? null : qp)));
    return ((j['items'] as List?) ?? const [])
        .whereType<Map<String, dynamic>>()
        .map(Note.fromJson)
        .toList();
  }

  @override
  Future<ChatAnswer> chat(String id, String question) async {
    final r = await _client.post(_u('/notes/$id/chat'),
        headers: {'Content-Type': 'application/json'}, body: jsonEncode({'question': question}));
    return ChatAnswer.fromJson(_json(r));
  }

  @override
  Future<void> deleteNote(String id) async {
    final r = await _client.delete(_u('/notes/$id'));
    if (r.statusCode != 204 && (r.statusCode < 200 || r.statusCode >= 300)) {
      throw ApiException('Ошибка сервера ${r.statusCode}', statusCode: r.statusCode);
    }
  }
}

