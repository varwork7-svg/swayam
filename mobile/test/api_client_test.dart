import 'dart:convert';
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:mobile/core/config/api_config.dart';
import 'package:mobile/core/network/api_client.dart';
import 'package:mobile/core/storage/storage_service.dart';

/// Test double simulating [StorageService] in memory without platform channel dependencies.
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
  group('ApiClient Tests', () {
    test('ApiClient builds API URLs using ApiConfig', () async {
      Uri? capturedUri;

      final mockClient = MockClient((request) async {
        capturedUri = request.url;
        return http.Response(jsonEncode({'status': 'ok'}), 200);
      });

      final apiClient = ApiClient(
        client: mockClient,
        storageService: FakeStorageService(),
      );

      await apiClient.get('/auth/me');

      expect(
        capturedUri.toString(),
        '${ApiConfig.baseUrl}${ApiConfig.apiV1Prefix}/auth/me',
      );
      expect(
        capturedUri?.path,
        '${ApiConfig.apiV1Prefix}/auth/me',
      );
    });

    test('JSON request construction has proper headers and encoded body', () async {
      http.Request? capturedRequest;

      final mockClient = MockClient((request) async {
        capturedRequest = request;
        return http.Response(jsonEncode({'id': 'new_id'}), 201);
      });

      final apiClient = ApiClient(
        client: mockClient,
        storageService: FakeStorageService(),
      );

      final payload = {
        'title': 'Gas Leak Incident',
        'severity': 'HIGH',
      };

      final response = await apiClient.post(
        '/incidents',
        body: payload,
        requiresAuth: false,
      );

      expect(response, {'id': 'new_id'});
      expect(capturedRequest, isNotNull);
      expect(capturedRequest!.method, 'POST');
      expect(capturedRequest!.headers['Content-Type'], 'application/json');
      expect(capturedRequest!.headers['Accept'], 'application/json');
      expect(capturedRequest!.body, jsonEncode(payload));
    });

    test('Authorization header is added when requiresAuth is true and token exists', () async {
      String? authHeader;

      final mockClient = MockClient((request) async {
        authHeader = request.headers['Authorization'];
        return http.Response(jsonEncode({'user': 'test'}), 200);
      });

      final storage = FakeStorageService('my_jwt_token_abc');
      final apiClient = ApiClient(
        client: mockClient,
        storageService: storage,
      );

      await apiClient.get('/incidents/my', requiresAuth: true);

      expect(authHeader, 'Bearer my_jwt_token_abc');
    });

    test('Authorization header is NOT added when requiresAuth is false', () async {
      String? authHeader;

      final mockClient = MockClient((request) async {
        authHeader = request.headers['Authorization'];
        return http.Response(jsonEncode({'token': 'abc'}), 200);
      });

      // Even if token is present in storage, unauthenticated call must omit it
      final storage = FakeStorageService('my_jwt_token_abc');
      final apiClient = ApiClient(
        client: mockClient,
        storageService: storage,
      );

      await apiClient.post('/auth/login', body: {}, requiresAuth: false);

      expect(authHeader, isNull);
    });

    test('Empty 204 No Content response does not fail JSON decoding and returns null', () async {
      final mockClient = MockClient((request) async {
        return http.Response('', 204);
      });

      final apiClient = ApiClient(
        client: mockClient,
        storageService: FakeStorageService(),
      );

      final result = await apiClient.delete('/contacts/test_id');

      expect(result, isNull);
    });

    test('Empty 200 response returns null cleanly', () async {
      final mockClient = MockClient((request) async {
        return http.Response('', 200);
      });

      final apiClient = ApiClient(
        client: mockClient,
        storageService: FakeStorageService(),
      );

      final result = await apiClient.get('/health', requiresAuth: false);

      expect(result, isNull);
    });

    test('Preserves backend 401 error message detail', () async {
      final mockClient = MockClient((request) async {
        return http.Response(
          jsonEncode({'detail': 'Could not validate credentials'}),
          401,
        );
      });

      final apiClient = ApiClient(
        client: mockClient,
        storageService: FakeStorageService(),
      );

      try {
        await apiClient.get('/auth/me');
        fail('Should have thrown ApiException');
      } on ApiException catch (e) {
        expect(e.statusCode, 401);
        expect(e.isUnauthorized, isTrue);
        expect(e.message, 'Could not validate credentials');
      }
    });

    test('Preserves backend 409 conflict detail for duplicate user', () async {
      final mockClient = MockClient((request) async {
        return http.Response(
          jsonEncode({'detail': 'Phone number is already registered'}),
          409,
        );
      });

      final apiClient = ApiClient(
        client: mockClient,
        storageService: FakeStorageService(),
      );

      try {
        await apiClient.post('/auth/register', body: {}, requiresAuth: false);
        fail('Should have thrown ApiException');
      } on ApiException catch (e) {
        expect(e.statusCode, 409);
        expect(e.isConflict, isTrue);
        expect(e.message, 'Phone number is already registered');
      }
    });

    test('Preserves backend 413 payload too large detail for media upload', () async {
      final mockClient = MockClient((request) async {
        return http.Response(
          jsonEncode({'detail': 'File exceeds maximum allowed size of 5 MB'}),
          413,
        );
      });

      final apiClient = ApiClient(
        client: mockClient,
        storageService: FakeStorageService(),
      );

      try {
        await apiClient.post('/incidents/123/media', body: {});
        fail('Should have thrown ApiException');
      } on ApiException catch (e) {
        expect(e.statusCode, 413);
        expect(e.isPayloadTooLarge, isTrue);
        expect(e.message, 'File exceeds maximum allowed size of 5 MB');
      }
    });

    test('Parses Pydantic 422 validation errors into readable format', () async {
      final mockClient = MockClient((request) async {
        return http.Response(
          jsonEncode({
            'detail': [
              {
                'loc': ['body', 'phone_number'],
                'msg': 'Phone number must not be empty',
                'type': 'value_error',
              },
              {
                'loc': ['body', 'password'],
                'msg': 'String should have at least 8 characters',
                'type': 'string_too_short',
              }
            ]
          }),
          422,
        );
      });

      final apiClient = ApiClient(
        client: mockClient,
        storageService: FakeStorageService(),
      );

      try {
        await apiClient.post('/auth/register', body: {}, requiresAuth: false);
        fail('Should have thrown ApiException');
      } on ApiException catch (e) {
        expect(e.statusCode, 422);
        expect(e.isValidationError, isTrue);
        expect(e.message, contains('body.phone_number: Phone number must not be empty'));
        expect(e.message, contains('body.password: String should have at least 8 characters'));
      }
    });

    test('Handles 500 server error preserving text and testing fallback', () async {
      // 1. Plain text server error
      final textClient = MockClient((request) async {
        return http.Response('Database connection failed', 500);
      });

      final apiClientA = ApiClient(
        client: textClient,
        storageService: FakeStorageService(),
      );

      try {
        await apiClientA.get('/incidents');
        fail('Should have thrown ApiException');
      } on ApiException catch (e) {
        expect(e.statusCode, 500);
        expect(e.isServerError, isTrue);
        expect(e.message, 'Database connection failed');
      }

      // 2. Empty body server error uses default fallback message
      final emptyClient = MockClient((request) async {
        return http.Response('', 500);
      });

      final apiClientB = ApiClient(
        client: emptyClient,
        storageService: FakeStorageService(),
      );

      try {
        await apiClientB.get('/incidents');
        fail('Should have thrown ApiException');
      } on ApiException catch (e) {
        expect(e.statusCode, 500);
        expect(e.isServerError, isTrue);
        expect(e.message, 'Server error. Please try again later.');
      }
    });

    test('Wraps client-side SocketException into ApiException with connection error status', () async {
      final mockClient = MockClient((request) async {
        throw const SocketException('Connection refused');
      });

      final apiClient = ApiClient(
        client: mockClient,
        storageService: FakeStorageService(),
      );

      try {
        await apiClient.get('/health', requiresAuth: false);
        fail('Should have thrown ApiException');
      } on ApiException catch (e) {
        expect(e.isConnectionError, isTrue);
        expect(e.statusCode, isNull);
        expect(e.message, contains('Unable to connect to backend server'));
        expect(e.originalException, isA<SocketException>());
      }
    });

    test('Multipart request attaches auth header, file, and fields correctly', () async {
      String? authHeader;
      String? contentType;

      final mockClient = MockClient((request) async {
        authHeader = request.headers['Authorization'];
        contentType = request.headers['content-type'];
        return http.Response(
          jsonEncode({
            'id': 'media_123',
            'file_url': '/uploads/incidents/test.jpg',
            'ai_status': 'SUCCESS',
          }),
          201,
        );
      });

      final storage = FakeStorageService('jwt_token_for_media');
      final apiClient = ApiClient(
        client: mockClient,
        storageService: storage,
      );

      final result = await apiClient.postMultipart(
        '/incidents/abc/media',
        fileFieldName: 'file',
        fileBytes: [1, 2, 3, 4],
        fileName: 'test.jpg',
        fields: {'caption': 'Smoke visible'},
        requiresAuth: true,
      );

      expect(result['id'], 'media_123');
      expect(result['ai_status'], 'SUCCESS');
      expect(authHeader, 'Bearer jwt_token_for_media');
      expect(contentType, contains('multipart/form-data'));
    });

    test('patch sends HTTP PATCH request with JSON body and auth header', () async {
      http.Request? capturedRequest;

      final mockClient = MockClient((request) async {
        capturedRequest = request;
        return http.Response(jsonEncode({'status': 'IN_PROGRESS'}), 200);
      });

      final storage = FakeStorageService('test_jwt_patch');
      final apiClient = ApiClient(client: mockClient, storageService: storage);

      final result = await apiClient.patch(
        '/incidents/inc-1/status',
        body: {'status': 'IN_PROGRESS'},
        requiresAuth: true,
      );

      expect(result['status'], 'IN_PROGRESS');
      expect(capturedRequest, isNotNull);
      expect(capturedRequest!.method, 'PATCH');
      expect(capturedRequest!.url.path, contains('/incidents/inc-1/status'));
      expect(capturedRequest!.headers['Authorization'], 'Bearer test_jwt_patch');
      expect(capturedRequest!.headers['Content-Type'], 'application/json');
      expect(jsonDecode(capturedRequest!.body), {'status': 'IN_PROGRESS'});
    });
  });
}

