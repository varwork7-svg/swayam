/// Centralized configuration for the SWAYAM backend API.
///
/// Contains base URLs, version prefixes, and URL resolution helpers.
/// In Android emulator local development, the host machine is reached via 10.0.2.2.
class ApiConfig {
  ApiConfig._();

  /// Base host URL for the backend API.
  /// Uses permanent ngrok tunnel domain so the backend is reachable across any Wi-Fi,
  /// mobile hotspot, or cellular network without changing IP addresses.
  static String baseUrl = const String.fromEnvironment(
    'BACKEND_URL',
    defaultValue: 'https://rocket-darkening-underling.ngrok-free.dev',
  );
  /// API version 1 route prefix.
  static const String apiV1Prefix = '/api/v1';

  /// Combined API v1 root endpoint (http://10.0.2.2:8000/api/v1).
  static String get apiBaseUrl => '$baseUrl$apiV1Prefix';

  // Endpoint path segments for future API calls
  static const String authEndpoint = '$apiV1Prefix/auth';
  static const String contactsEndpoint = '$apiV1Prefix/contacts';
  static const String incidentsEndpoint = '$apiV1Prefix/incidents';
  static const String volunteersEndpoint = '$apiV1Prefix/volunteers';
  static const String healthEndpoint = '$apiV1Prefix/health';

  /// Builds a fully-qualified URL for a given API v1 sub-path.
  ///
  /// Example:
  /// `ApiConfig.endpoint('/incidents/my')` returns `http://10.0.2.2:8000/api/v1/incidents/my`
  static String endpoint(String subPath) {
    final clean = subPath.startsWith('/') ? subPath : '/$subPath';
    if (clean.startsWith(apiV1Prefix)) {
      return '$baseUrl$clean';
    }
    return '$apiBaseUrl$clean';
  }

  /// Resolves relative media/static file paths returned by the backend into absolute URLs.
  ///
  /// Backend returns paths such as `/uploads/incidents/example.jpg`.
  /// This helper transforms them into `http://10.0.2.2:8000/uploads/incidents/example.jpg`.
  static String resolveStaticUrl(String? path) {
    if (path == null || path.trim().isEmpty) {
      return '';
    }
    final trimmed = path.trim();
    if (trimmed.startsWith('http://') || trimmed.startsWith('https://')) {
      return trimmed;
    }
    final clean = trimmed.startsWith('/') ? trimmed : '/$trimmed';
    return '$baseUrl$clean';
  }
}
