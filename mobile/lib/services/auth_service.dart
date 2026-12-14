import '../core/network/api_client.dart';
import '../core/storage/storage_service.dart';
import '../models/token.dart';
import '../models/user.dart';
import 'push_notification_service.dart';

/// Service handling authentication operations: login, registration,
/// current user profile fetching, and session management.
class AuthService {
  final ApiClient _apiClient;
  final StorageService _storageService;
  final PushNotificationService? pushNotificationService;

  AuthService({
    ApiClient? apiClient,
    StorageService? storageService,
    this.pushNotificationService,
  })  : _apiClient = apiClient ?? ApiClient(),
        _storageService = storageService ?? const StorageService();

  /// Synchronizes device push notification token with backend if configured.
  Future<void> syncPushToken() async {
    try {
      await pushNotificationService?.syncToken();
    } catch (_) {
      // Failure to sync push token must not block application or auth features
    }
  }

  /// Authenticates user with phone number or email and password.
  ///
  /// Calls `POST /auth/login`, saves the returned JWT token to secure storage,
  /// synchronizes push notification token with backend, and returns the [Token] model.
  Future<Token> login(String identifier, String password) async {
    final response = await _apiClient.post(
      '/auth/login',
      body: {
        'identifier': identifier.trim(),
        'password': password,
      },
      requiresAuth: false,
    );

    final token = Token.fromJson(response as Map<String, dynamic>);
    await _storageService.saveAccessToken(token.accessToken);
    await syncPushToken();
    return token;
  }

  /// Registers a new citizen user account.
  ///
  /// Calls `POST /auth/register`. Does not store a token because registration
  /// returns a user profile without a JWT token.
  Future<User> register({
    required String fullName,
    required String phoneNumber,
    String? email,
    required String password,
    String role = 'CITIZEN',
  }) async {
    final trimmedEmail = email?.trim();
    final body = {
      'full_name': fullName.trim(),
      'phone_number': phoneNumber.trim(),
      if (trimmedEmail != null && trimmedEmail.isNotEmpty)
        'email': trimmedEmail.toLowerCase(),
      'password': password,
      'role': role,
    };

    final response = await _apiClient.post(
      '/auth/register',
      body: body,
      requiresAuth: false,
    );

    return User.fromJson(response as Map<String, dynamic>);
  }

  /// Fetches the profile of the currently authenticated user.
  ///
  /// Calls `GET /auth/me` with automatic `Authorization: Bearer <token>` header.
  Future<User> getCurrentUser() async {
    final response = await _apiClient.get(
      '/auth/me',
      requiresAuth: true,
    );

    return User.fromJson(response as Map<String, dynamic>);
  }

  /// Logs out the user by deregistering the device push token and deleting
  /// the JWT access token from secure storage.
  ///
  /// Guarantees that local credentials are deleted even if push token deregistration fails.
  Future<void> logout() async {
    try {
      await pushNotificationService?.deregisterToken();
    } catch (_) {
      // Failure to deregister push token must not block local session destruction
    } finally {
      await _storageService.deleteAccessToken();
    }
  }

  /// Checks if a JWT access token currently exists in secure storage.
  Future<bool> hasStoredToken() async {
    return await _storageService.hasAccessToken();
  }

  /// Clears local session credentials.
  Future<void> clearSession() async {
    await logout();
  }
}
