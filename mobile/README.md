# Mobile (Flutter, Android)

Каркас приложения: библиотека конспектов, загрузка фото (камера/галерея, несколько страниц), экран конспекта с предметом, темой, выжимкой, текстом и чатом по лекции. По умолчанию работает на мок-ответах (`MockNotesApi`), реальный клиент `HttpNotesApi` готов под backend.

## Первый запуск (Windows, PowerShell)

Нужны Flutter SDK и Android Studio (эмулятор). Из папки `mobile`:

```powershell
flutter create --platforms=android --project-name students_notes .
```
Команда добавит папку `android/`, существующие файлы не тронет. Затем:

```powershell
flutter pub get
flutter test
flutter run
```

Для камеры в `android/app/src/main/AndroidManifest.xml` (перед `<application>`) добавить:
```xml
<uses-permission android:name="android.permission.CAMERA"/>
```

## Подключение к бэкенду

```powershell
flutter run --dart-define=USE_MOCK=false --dart-define=API_BASE_URL=http://10.0.2.2:8000
```
Эмулятор видит компьютер как `10.0.2.2`; для http (не https) на Android 9+ в `AndroidManifest.xml` в тег `<application>` добавить `android:usesCleartextTraffic="true"` (только для разработки).

## Структура
```
lib/
  main.dart, config.dart, models.dart
  api/ notes_api.dart (интерфейс), mock_notes_api.dart, http_notes_api.dart
  screens/ notes_list_screen.dart, upload_screen.dart, note_detail_screen.dart
test/mock_api_test.dart
```
Формат ответов соответствует согласованному `../shared/api_spec.md` v0.2. Реальный клиент отправляет повторяющееся multipart-поле `files`, сохраняет MIME-типы фото и разбирает JSON `detail` у ошибок.

