// Модели по shared/api_spec.md v0.1 и предложению backend для v0.2
// (см. backend/README.md, «Вопросы к контракту»). Поля, которых нет в
// контракте, читаются терпимо (null допустим), чтобы переход на v0.2 не ломал UI.

class PageText {
  final int index;
  final String text;
  final String? ocrEngine;
  final double? confidence;

  const PageText({required this.index, required this.text, this.ocrEngine, this.confidence});

  factory PageText.fromJson(Map<String, dynamic> j) => PageText(
        index: (j['index'] as num?)?.toInt() ?? 0,
        text: (j['text'] as String?) ?? '',
        ocrEngine: j['ocr_engine'] as String?,
        confidence: (j['confidence'] as num?)?.toDouble(),
      );
}

class Note {
  final String id;
  final String status; // processing | ready | failed
  final DateTime? createdAt;
  final String text;
  final List<PageText> pages;
  final String? subject;
  final String? topic;
  final String? summary;

  const Note({
    required this.id,
    required this.status,
    this.createdAt,
    this.text = '',
    this.pages = const [],
    this.subject,
    this.topic,
    this.summary,
  });

  factory Note.fromJson(Map<String, dynamic> j) => Note(
        id: (j['note_id'] ?? j['id']) as String,
        status: (j['status'] as String?) ?? 'ready',
        createdAt: j['created_at'] == null ? null : DateTime.tryParse(j['created_at'] as String),
        text: (j['text'] as String?) ?? '',
        pages: ((j['pages'] as List?) ?? const [])
            .whereType<Map<String, dynamic>>()
            .map(PageText.fromJson)
            .toList(),
        subject: j['subject'] as String?,
        topic: j['topic'] as String?,
        summary: j['summary'] as String?,
      );
}

class ChatSource {
  final int? page;
  final String fragment;
  const ChatSource({this.page, required this.fragment});

  factory ChatSource.fromJson(Map<String, dynamic> j) =>
      ChatSource(page: (j['page'] as num?)?.toInt(), fragment: (j['fragment'] as String?) ?? '');
}

/// Ответ чата: {answer, sources[], answerable}. Если answerable == false,
/// в лекции ответа нет, answer содержит текст-отказ.
class ChatAnswer {
  final String answer;
  final List<ChatSource> sources;
  final bool answerable;
  const ChatAnswer({required this.answer, required this.sources, required this.answerable});

  factory ChatAnswer.fromJson(Map<String, dynamic> j) => ChatAnswer(
        answer: (j['answer'] as String?) ?? '',
        sources: ((j['sources'] as List?) ?? const [])
            .whereType<Map<String, dynamic>>()
            .map(ChatSource.fromJson)
            .toList(),
        answerable: (j['answerable'] as bool?) ?? false,
      );
}
