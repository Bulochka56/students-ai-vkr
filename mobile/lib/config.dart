/// Настройки приложения. Переопределяются через --dart-define при запуске:
///   flutter run --dart-define=USE_MOCK=false --dart-define=API_BASE_URL=http://10.0.2.2:8000
class AppConfig {
  /// true: работаем на мок-ответах (бэкенд не нужен).
  static const bool useMock = bool.fromEnvironment('USE_MOCK', defaultValue: true);

  /// Адрес бэкенда. Эмулятор Android видит компьютер как 10.0.2.2.
  static const String apiBaseUrl =
      String.fromEnvironment('API_BASE_URL', defaultValue: 'http://10.0.2.2:8000');
}
