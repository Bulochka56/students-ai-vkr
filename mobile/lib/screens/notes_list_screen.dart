import 'package:flutter/material.dart';

import '../api/notes_api.dart';
import '../models.dart';
import 'note_detail_screen.dart';
import 'upload_screen.dart';

/// Библиотека конспектов (GET /notes) с поиском.
class NotesListScreen extends StatefulWidget {
  final NotesApi api;
  const NotesListScreen({super.key, required this.api});

  @override
  State<NotesListScreen> createState() => _NotesListScreenState();
}

class _NotesListScreenState extends State<NotesListScreen> {
  late Future<List<Note>> _future;
  String _query = '';

  @override
  void initState() {
    super.initState();
    _reload();
  }

  void _reload() {
    _future = widget.api.listNotes(query: _query);
  }

  Future<void> _openUpload() async {
    final id = await Navigator.of(context)
        .push<String>(MaterialPageRoute(builder: (_) => UploadScreen(api: widget.api)));
    if (!mounted) return;
    setState(_reload);
    if (id != null) {
      await Navigator.of(context)
          .push(MaterialPageRoute(builder: (_) => NoteDetailScreen(api: widget.api, noteId: id)));
      if (mounted) setState(_reload);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Мои конспекты')),
      body: Column(
        children: [
          Padding(
            padding: const EdgeInsets.all(12),
            child: TextField(
              decoration: const InputDecoration(
                prefixIcon: Icon(Icons.search),
                hintText: 'Поиск по тексту',
                border: OutlineInputBorder(),
              ),
              onSubmitted: (v) => setState(() {
                _query = v;
                _reload();
              }),
            ),
          ),
          Expanded(
            child: FutureBuilder<List<Note>>(
              future: _future,
              builder: (context, snap) {
                if (snap.connectionState != ConnectionState.done) {
                  return const Center(child: CircularProgressIndicator());
                }
                if (snap.hasError) {
                  return Center(child: Text('Ошибка: ${snap.error}'));
                }
                final notes = snap.data!;
                if (notes.isEmpty) {
                  return const Center(child: Text('Пока пусто. Загрузите фото конспекта.'));
                }
                return ListView.separated(
                  itemCount: notes.length,
                  separatorBuilder: (_, __) => const Divider(height: 1),
                  itemBuilder: (_, i) {
                    final n = notes[i];
                    return ListTile(
                      title: Text(n.subject ?? 'Без предмета'),
                      subtitle: Text(n.topic ?? n.status),
                      trailing: const Icon(Icons.chevron_right),
                      onTap: () async {
                        await Navigator.of(context).push(MaterialPageRoute(
                            builder: (_) => NoteDetailScreen(api: widget.api, noteId: n.id)));
                        if (mounted) setState(_reload);
                      },
                    );
                  },
                );
              },
            ),
          ),
        ],
      ),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: _openUpload,
        icon: const Icon(Icons.add_a_photo),
        label: const Text('Загрузить'),
      ),
    );
  }
}
