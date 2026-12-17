import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';

import '../api/notes_api.dart';

/// Экран загрузки: снять фото или выбрать из галереи (одна или несколько
/// страниц), проверить миниатюры, отправить (POST /notes).
class UploadScreen extends StatefulWidget {
  final NotesApi api;
  const UploadScreen({super.key, required this.api});

  @override
  State<UploadScreen> createState() => _UploadScreenState();
}

class _UploadScreenState extends State<UploadScreen> {
  static const int maxPages = 30; // лимит бэкенда (backend/README.md)

  final _picker = ImagePicker();
  final List<XFile> _pages = [];
  bool _uploading = false;
  String? _error;

  Future<void> _takePhoto() async {
    final x = await _picker.pickImage(source: ImageSource.camera, imageQuality: 90);
    if (x != null) setState(() => _pages.add(x));
  }

  Future<void> _pickFromGallery() async {
    final xs = await _picker.pickMultiImage(imageQuality: 90);
    if (xs.isNotEmpty) setState(() => _pages.addAll(xs.take(maxPages - _pages.length)));
  }

  Future<void> _upload() async {
    setState(() {
      _uploading = true;
      _error = null;
    });
    try {
      final receipt = await widget.api.uploadNote(List.of(_pages));
      if (mounted) Navigator.of(context).pop(receipt.noteId);
    } catch (e) {
      if (mounted) {
        setState(() {
          _uploading = false;
          _error = 'Не удалось загрузить: $e';
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final canAdd = !_uploading && _pages.length < maxPages;
    return Scaffold(
      appBar: AppBar(title: const Text('Новый конспект')),
      body: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Row(
              children: [
                Expanded(
                  child: OutlinedButton.icon(
                    onPressed: canAdd ? _takePhoto : null,
                    icon: const Icon(Icons.photo_camera),
                    label: const Text('Снять'),
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: OutlinedButton.icon(
                    onPressed: canAdd ? _pickFromGallery : null,
                    icon: const Icon(Icons.photo_library),
                    label: const Text('Из галереи'),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 12),
            Text('Страниц: ${_pages.length} из $maxPages'),
            const SizedBox(height: 8),
            Expanded(
              child: _pages.isEmpty
                  ? const Center(child: Text('Добавьте фото страниц по порядку'))
                  : GridView.builder(
                      gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
                          crossAxisCount: 3, mainAxisSpacing: 8, crossAxisSpacing: 8),
                      itemCount: _pages.length,
                      itemBuilder: (_, i) => _Thumb(
                        file: _pages[i],
                        index: i,
                        onRemove: _uploading ? null : () => setState(() => _pages.removeAt(i)),
                      ),
                    ),
            ),
            if (_error != null)
              Padding(
                padding: const EdgeInsets.only(bottom: 8),
                child: Text(_error!, style: TextStyle(color: Theme.of(context).colorScheme.error)),
              ),
            FilledButton.icon(
              onPressed: (_pages.isEmpty || _uploading) ? null : _upload,
              icon: _uploading
                  ? const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2))
                  : const Icon(Icons.cloud_upload),
              label: Text(_uploading ? 'Загрузка...' : 'Загрузить'),
            ),
          ],
        ),
      ),
    );
  }
}

class _Thumb extends StatelessWidget {
  final XFile file;
  final int index;
  final VoidCallback? onRemove;
  const _Thumb({required this.file, required this.index, this.onRemove});

  @override
  Widget build(BuildContext context) {
    return Stack(
      fit: StackFit.expand,
      children: [
        FutureBuilder<Uint8List>(
          future: file.readAsBytes(),
          builder: (_, s) => s.hasData
              ? Image.memory(s.data!, fit: BoxFit.cover)
              : const ColoredBox(color: Colors.black12),
        ),
        Positioned(
          left: 4,
          top: 4,
          child: CircleAvatar(radius: 11, child: Text('${index + 1}', style: const TextStyle(fontSize: 12))),
        ),
        Positioned(
          right: 0,
          top: 0,
          child: IconButton(
            icon: const Icon(Icons.close, color: Colors.white),
            style: IconButton.styleFrom(backgroundColor: Colors.black45),
            onPressed: onRemove,
          ),
        ),
      ],
    );
  }
}
