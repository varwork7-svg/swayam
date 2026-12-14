import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:mobile/core/network/api_client.dart';
import 'package:mobile/core/storage/storage_service.dart';
import 'package:mobile/services/auth_service.dart';

class FakeStorageService implements StorageService {
  String? _token;

  FakeStorageService([this._token]);

  @override
  Future<void> saveAccessToken(String token) async {
    _token = token;
  }

  @override
  Future<String?> getAccessToken() async {
    return _token;
  }

  @override
  Future<void> deleteAccessToken() async {
    _token = null;
  }

  @override
  Future<bool> hasAccessToken() async {
    return _token != null && _token!.isNotEmpty;
  }
}

void main() {
  group('AuthService Tests', () {
    test('login authenticates user, saves JWT token, and returns Token', () async {
      final fakeStorage = FakeStorageService();
      http.Request? capturedRequest;

      final mockClient = MockClient((request) async {
        capturedRequest = request;
        return http.Response(
          jsonEncode({
            'access_token': 'jwt_sample_token_xyz',
            'token_type': 'bearer',
          }),
          200,
        );
      });

      final apiClient = ApiClient(
        client: mockClient,
        storageService: fakeStorage,
      );

      final authService = AuthService(
        apiClient: apiClient,
        storageService: fakeStorage,
      );

      final token = await authService.login('+919876543210', 'password123');

      expect(token.accessToken, 'jwt_sample_token_xyz');
      expect(token.tokenType, 'bearer');
      expect(await fakeStorage.getAccessToken(), 'jwt_sample_token_xyz');
      expect(capturedRequest, isNotNull);
      expect(capturedRequest!.url.path, contains('/auth/login'));
      expect(capturedRequest!.headers['Authorization'], isNull);
    });

    test('register creates user account and does not persist JWT token', () async {
      final fakeStorage = FakeStorageService();
      http.Request? capturedRequest;

      final mockClient = MockClient((request) async {
        capturedRequest = request;
        return http.Response(
          jsonEncode({
            'id': 'user_id_created',
            'full_name': 'Jane Citizen',
            'phone_number': '+919876543210',
            'email': 'jane@example.com',
            'role': 'CITIZEN',
            'is_active': true,
            'created_at': '2026-09-26T16:20:00.000Z',
            'updated_at': '2026-09-26T16:20:00.000Z',
          }),
          201,
        );
      });

      final apiClient = ApiClient(
        client: mockClient,
        storageService: fakeStorage,
      );

      final authService = AuthService(
        apiClient: apiClient,
        storageService: fakeStorage,
      );

      final user = await authService.register(
        fullName: 'Jane Citizen',
        phoneNumber: '+919876543210',
        email: 'jane@example.com',
        password: 'password123',
      );

      expect(user.id, 'user_id_created');
      expect(user.fullName, 'Jane Citizen');
      expect(user.role, 'CITIZEN');
      expect(await fakeStorage.getAccessToken(), isNull);
      expect(capturedRequest, isNotNull);
      expect(capturedRequest!.url.path, contains('/auth/register'));
      expect(capturedRequest!.headers['Authorization'], isNull);
      final citizenBody = jsonDecode(capturedRequest!.body) as Map<String, dynamic>;
      expect(citizenBody['role'], 'CITIZEN');
    });

    test('register sends role VOLUNTEER when specified and returns created user', () async {
      final fakeStorage = FakeStorageService();
      http.Request? capturedRequest;

      final mockClient = MockClient((request) async {
        capturedRequest = request;
        return http.Response(
          jsonEncode({
            'id': 'volunteer_id_created',
            'full_name': 'John Responder',
            'phone_number': '+919876543220',
            'email': 'responder@example.com',
            'role': 'VOLUNTEER',
            'is_active': true,
            'created_at': '2026-09-26T16:20:00.000Z',
            'updated_at': '2026-09-26T16:20:00.000Z',
          }),
          201,
        );
      });

      final apiClient = ApiClient(
        client: mockClient,
        storageService: fakeStorage,
      );

      final authService = AuthService(
        apiClient: apiClient,
        storageService: fakeStorage,
      );

      final user = await authService.register(
        fullName: 'John Responder',
        phoneNumber: '+919876543220',
        email: 'responder@example.com',
        password: 'password123',
        role: 'VOLUNTEER',
      );

      expect(user.id, 'volunteer_id_created');
      expect(user.fullName, 'John Responder');
      expect(user.role, 'VOLUNTEER');
      expect(user.isVolunteer, isTrue);
      expect(await fakeStorage.getAccessToken(), isNull);
      expect(capturedRequest, isNotNull);
      expect(capturedRequest!.url.path, contains('/auth/register'));
      expect(capturedRequest!.headers['Authorization'], isNull);
      final volunteerBody = jsonDecode(capturedRequest!.body) as Map<String, dynamic>;
      expect(volunteerBody['role'], 'VOLUNTEER');
    });

    test('getCurrentUser calls /auth/me with Bearer token and returns User', () async {
      final fakeStorage = FakeStorageService('active_jwt_token_123');
      http.Request? capturedRequest;

      final mockClient = MockClient((request) async {
        capturedRequest = request;
        return http.Response(
          jsonEncode({
            'id': 'current_user_id',
            'full_name': 'Current Citizen',
            'phone_number': '+919876543299',
            'email': null,
            'role': 'CITIZEN',
            'is_active': true,
            'created_at': '2026-09-26T16:20:00.000Z',
            'updated_at': '2026-09-26T16:20:00.000Z',
          }),
          200,
        );
      });

      final apiClient = ApiClient(
        client: mockClient,
        storageService: fakeStorage,
      );

      final authService = AuthService(
        apiClient: apiClient,
        storageService: fakeStorage,
      );

      final user = await authService.getCurrentUser();

      expect(user.id, 'current_user_id');
      expect(user.fullName, 'Current Citizen');
      expect(capturedRequest, isNotNull);
      expect(capturedRequest!.url.path, contains('/auth/me'));
      expect(capturedRequest!.headers['Authorization'], 'Bearer active_jwt_token_123');
    });

    test('logout removes the stored access token', () async {
      final fakeStorage = FakeStorageService('token_to_remove');
      final authService = AuthService(
        storageService: fakeStorage,
      );

      expect(await authService.hasStoredToken(), isTrue);

      await authService.logout();

      expect(await authService.hasStoredToken(), isFalse);
      expect(await fakeStorage.getAccessToken(), isNull);
    });
  });
}
