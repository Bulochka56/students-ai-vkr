import 'package:flutter_test/flutter_test.dart';
import 'package:students_notes/api/mock_notes_api.dart';
import 'package:students_notes/main.dart';

void main() {
  testWidgets('главный экран открывается', (tester) async {
    await tester.pumpWidget(NotesApp(api: MockNotesApi(delay: Duration.zero)));
    await tester.pumpAndSettle();
    expect(find.text('Мои конспекты'), findsOneWidget);
    expect(find.text('Загрузить'), findsOneWidget);
  });
}
