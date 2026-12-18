import 'package:flutter/material.dart';

import '../api/notes_api.dart';
import '../models.dart';

/// Конспект: предмет, тема, выжимка, распознанный текст и чат по лекции.
class NoteDetailScreen extends StatefulWidget {
  final NotesApi api;
  final String noteId;
  const NoteDetailScreen({super.key, required this.api, required this.noteId});

  @override
  State<NoteDetailScreen> createState() => _NoteDetailScreenState();
}

class _NoteDetailScreenState extends State<NoteDetailScreen> {
  late final Future<Note> _note = _loadNote();
  final _controller = TextEditingController();
  final List<(String, ChatAnswer?)> _chat = []; // (вопрос, ответ или null пока ждём)

  Future<Note> _loadNote() async {
    var note = await widget.api.getNote(widget.noteId);
    // Контракт v0.2 допускает асинхронную обработку OCR. Обновляем карточку,
    // пока backend не сообщит ready/failed, но не зависаем навсегда при сбое.
    for (var attempt = 0; note.status == 'processing' && attempt < 30; attempt++) {
      await Future<void>.delayed(const Duration(seconds: 1));
      note = await widget.api.getNote(widget.noteId);
    }
    return note;
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  Future<void> _ask() async {
    final q = _controller.text.trim();
    if (q.isEmpty) return;
    _controller.clear();
    setState(() => _chat.add((q, null)));
    final idx = _chat.length - 1;
    ChatAnswer a;
    try {
      a = await widget.api.chat(widget.noteId, q);
    } catch (e) {
      a = ChatAnswer(answer: 'Ошибка: $e', sources: const [], answerable: false);
    }
    if (mounted) setState(() => _chat[idx] = (q, a));
  }

  Future<void> _delete() async {
    final ok = await showDialog<bool>(
      context: context,
      builder: (_) => AlertDialog(
        title: const Text('Удалить конспект?'),
        content: const Text('Конспект и фото будут удалены.'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('Отмена')),
          TextButton(onPressed: () => Navigator.pop(context, true), child: const Text('Удалить')),
        ],
      ),
    );
    if (ok != true) return;
    await widget.api.deleteNote(widget.noteId);
    if (mounted) Navigator.of(context).pop();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Конспект'),
        actions: [IconButton(icon: const Icon(Icons.delete_outline), onPressed: _delete)],
      ),
      body: FutureBuilder<Note>(
        future: _note,
        builder: (context, snap) {
          if (snap.connectionState != ConnectionState.done) {
            return const Center(child: CircularProgressIndicator());
          }
          if (snap.hasError) return Center(child: Text('Ошибка: ${snap.error}'));
          final n = snap.data!;
          return Column(
            children: [
              Expanded(
                child: ListView(
                  padding: const EdgeInsets.all(16),
                  children: [
                    Text(n.subject ?? 'Предмет не определён', style: Theme.of(context).textTheme.titleLarge),
                    if (n.topic != null) Text('Тема: ${n.topic}'),
                    Text('Статус: ${n.status}'),
                    Text('Страниц: ${n.pages.length}'),
                    if (n.status == 'failed')
                      Text('Распознавание не удалось',
                          style: TextStyle(color: Theme.of(context).colorScheme.error)),
                    if (n.summary != null) ...[
                      const SizedBox(height: 12),
                      Text('Кратко', style: Theme.of(context).textTheme.titleMedium),
                      Text(n.summary!),
                    ],
                    const SizedBox(height: 12),
                    Text('Распознанный текст', style: Theme.of(context).textTheme.titleMedium),
                    SelectableText(n.text.isEmpty ? '(пусто)' : n.text),
                    const Divider(height: 32),
                    Text('Вопросы по лекции', style: Theme.of(context).textTheme.titleMedium),
                    for (final (q, a) in _chat) _ChatItem(question: q, answer: a),
                  ],
                ),
              ),
              SafeArea(
                child: Padding(
                  padding: const EdgeInsets.fromLTRB(12, 4, 12, 8),
                  child: Row(
                    children: [
                      Expanded(
                        child: TextField(
                          controller: _controller,
                          decoration: const InputDecoration(
                              hintText: 'Спросить по тексту лекции', border: OutlineInputBorder()),
                          onSubmitted: (_) => _ask(),
                        ),
                      ),
                      IconButton(icon: const Icon(Icons.send), onPressed: _ask),
                    ],
                  ),
                ),
              ),
            ],
          );
        },
      ),
    );
  }
}

class _ChatItem extends StatelessWidget {
  final String question;
  final ChatAnswer? answer;
  const _ChatItem({required this.question, required this.answer});

  @override
  Widget build(BuildContext context) {
    final a = answer;
    return Padding(
      padding: const EdgeInsets.only(top: 8),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(question, style: const TextStyle(fontWeight: FontWeight.bold)),
          if (a == null)
            const Padding(
                padding: EdgeInsets.only(top: 4),
                child: SizedBox(width: 16, height: 16, child: CircularProgressIndicator(strokeWidth: 2)))
          else ...[
            Text(a.answer,
                style: a.answerable ? null : TextStyle(color: Theme.of(context).colorScheme.outline)),
            for (final s in a.sources)
              Text('Источник${s.page != null ? ' (стр. ${s.page})' : ''}: «${s.fragment}»',
                  style: Theme.of(context).textTheme.bodySmall),
          ],
        ],
      ),
    );
  }
}
