import 'package:flutter/material.dart';

import 'api/http_notes_api.dart';
import 'api/mock_notes_api.dart';
import 'api/notes_api.dart';
import 'config.dart';
import 'screens/notes_list_screen.dart';

void main() {
  final NotesApi api = AppConfig.useMock ? MockNotesApi() : HttpNotesApi(AppConfig.apiBaseUrl);
  runApp(NotesApp(api: api));
}

class NotesApp extends StatelessWidget {
  final NotesApi api;
  const NotesApp({super.key, required this.api});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Конспекты',
      theme: ThemeData(colorSchemeSeed: Colors.indigo, useMaterial3: true),
      home: NotesListScreen(api: api),
    );
  }
}
