import 'package:flutter_secure_storage/flutter_secure_storage.dart';

/// Service managing secure local persistence of authentication credentials.
///
/// Uses [FlutterSecureStorage] to store sensitive data in encrypted platform storage
/// (Android Keystore / iOS Keychain).
class StorageService {
  /// Centralized storage key for the JWT access token.
  static const String accessTokenKey = 'swayam_access_token';

  final FlutterSecureStorage _storage;

  /// Creates a [StorageService] with optional injected [FlutterSecureStorage].
  const StorageService([FlutterSecureStorage? storage])
      : _storage = storage ?? const FlutterSecureStorage();

  /// Persists the given JWT access token securely.
  Future<void> saveAccessToken(String token) async {
    await _storage.write(key: accessTokenKey, value: token);
  }

  /// Retrieves the stored JWT access token, or null if absent.
  Future<String?> getAccessToken() async {
    return await _storage.read(key: accessTokenKey);
  }

  /// Removes the stored JWT access token.
  Future<void> deleteAccessToken() async {
    await _storage.delete(key: accessTokenKey);
  }

  /// Checks whether a valid non-empty access token is present in storage.
  Future<bool> hasAccessToken() async {
    final token = await getAccessToken();
    return token != null && token.isNotEmpty;
  }
}
