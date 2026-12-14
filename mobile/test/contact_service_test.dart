import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:mobile/core/network/api_client.dart';
import 'package:mobile/core/storage/storage_service.dart';
import 'package:mobile/services/contact_service.dart';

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
  group('ContactService Tests', () {
    const testToken = 'valid_bearer_token_xyz';

    test('getContacts calls GET /contacts with Bearer token and returns contacts', () async {
      final fakeStorage = FakeStorageService(testToken);
      http.Request? capturedRequest;

      final mockClient = MockClient((request) async {
        capturedRequest = request;
        return http.Response(
          jsonEncode([
            {
              'id': 'contact-uuid-1',
              'user_id': 'user-uuid-1',
              'name': 'Mother',
              'phone_number': '+919876543210',
              'relationship': 'Mother',
              'created_at': '2026-09-26T16:21:00.000Z',
              'updated_at': '2026-09-26T16:21:00.000Z',
            },
            {
              'id': 'contact-uuid-2',
              'user_id': 'user-uuid-1',
              'name': 'Dr. Sharma',
              'phone_number': '+919876543299',
              'relationship': null,
              'created_at': '2026-09-26T16:22:00.000Z',
              'updated_at': '2026-09-26T16:22:00.000Z',
            },
          ]),
          200,
          headers: {'content-type': 'application/json'},
        );
      });

      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final contactService = ContactService(apiClient: apiClient);

      final contacts = await contactService.getContacts();

      expect(contacts.length, 2);
      expect(contacts[0].name, 'Mother');
      expect(contacts[0].relationship, 'Mother');
      expect(contacts[1].name, 'Dr. Sharma');
      expect(contacts[1].relationship, isNull);

      expect(capturedRequest, isNotNull);
      expect(capturedRequest!.method, 'GET');
      expect(capturedRequest!.url.path, contains('/contacts'));
      expect(capturedRequest!.headers['Authorization'], 'Bearer $testToken');
    });

    test('getContacts returns empty list when backend returns empty array', () async {
      final fakeStorage = FakeStorageService(testToken);
      final mockClient = MockClient((request) async {
        return http.Response('[]', 200, headers: {'content-type': 'application/json'});
      });

      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final contactService = ContactService(apiClient: apiClient);

      final contacts = await contactService.getContacts();
      expect(contacts, isEmpty);
    });

    test('createContact calls POST /contacts with valid payload and Bearer token', () async {
      final fakeStorage = FakeStorageService(testToken);
      http.Request? capturedRequest;

      final mockClient = MockClient((request) async {
        capturedRequest = request;
        final body = jsonDecode(request.body) as Map<String, dynamic>;

        return http.Response(
          jsonEncode({
            'id': 'new-contact-id-123',
            'user_id': 'user-uuid-1',
            'name': body['name'],
            'phone_number': body['phone_number'],
            'relationship': body['relationship'],
            'created_at': '2026-09-26T16:25:00.000Z',
            'updated_at': '2026-09-26T16:25:00.000Z',
          }),
          201,
          headers: {'content-type': 'application/json'},
        );
      });

      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final contactService = ContactService(apiClient: apiClient);

      final contact = await contactService.createContact(
        name: 'Father',
        phoneNumber: '+919876543212',
        relationship: 'Parent',
      );

      expect(contact.id, 'new-contact-id-123');
      expect(contact.name, 'Father');
      expect(contact.phoneNumber, '+919876543212');
      expect(contact.relationship, 'Parent');

      expect(capturedRequest, isNotNull);
      expect(capturedRequest!.method, 'POST');
      expect(capturedRequest!.url.path, contains('/contacts'));
      expect(capturedRequest!.headers['Authorization'], 'Bearer $testToken');
      expect(capturedRequest!.headers['Content-Type'], contains('application/json'));

      final sentBody = jsonDecode(capturedRequest!.body) as Map<String, dynamic>;
      expect(sentBody['name'], 'Father');
      expect(sentBody['phone_number'], '+919876543212');
      expect(sentBody['relationship'], 'Parent');
    });

    test('createContact excludes relationship when null or empty', () async {
      final fakeStorage = FakeStorageService(testToken);
      http.Request? capturedRequest;

      final mockClient = MockClient((request) async {
        capturedRequest = request;
        return http.Response(
          jsonEncode({
            'id': 'contact-uuid-3',
            'user_id': 'user-uuid-1',
            'name': 'Neighbor',
            'phone_number': '+919876543213',
            'relationship': null,
            'created_at': '2026-09-26T16:25:00.000Z',
            'updated_at': '2026-09-26T16:25:00.000Z',
          }),
          201,
          headers: {'content-type': 'application/json'},
        );
      });

      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final contactService = ContactService(apiClient: apiClient);

      await contactService.createContact(
        name: 'Neighbor',
        phoneNumber: '+919876543213',
        relationship: '',
      );

      expect(capturedRequest, isNotNull);
      final sentBody = jsonDecode(capturedRequest!.body) as Map<String, dynamic>;
      expect(sentBody['name'], 'Neighbor');
      expect(sentBody['phone_number'], '+919876543213');
      expect(sentBody.containsKey('relationship'), isFalse);
    });

    test('updateContact calls PUT /contacts/{id} with partial fields and Bearer token', () async {
      final fakeStorage = FakeStorageService(testToken);
      http.Request? capturedRequest;

      final mockClient = MockClient((request) async {
        capturedRequest = request;
        return http.Response(
          jsonEncode({
            'id': 'contact-uuid-1',
            'user_id': 'user-uuid-1',
            'name': 'Mother Updated',
            'phone_number': '+919876543210',
            'relationship': 'Mother',
            'created_at': '2026-09-26T16:21:00.000Z',
            'updated_at': '2026-09-26T16:30:00.000Z',
          }),
          200,
          headers: {'content-type': 'application/json'},
        );
      });

      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final contactService = ContactService(apiClient: apiClient);

      final updated = await contactService.updateContact(
        contactId: 'contact-uuid-1',
        name: 'Mother Updated',
      );

      expect(updated.id, 'contact-uuid-1');
      expect(updated.name, 'Mother Updated');

      expect(capturedRequest, isNotNull);
      expect(capturedRequest!.method, 'PUT');
      expect(capturedRequest!.url.path, contains('/contacts/contact-uuid-1'));
      expect(capturedRequest!.headers['Authorization'], 'Bearer $testToken');

      final sentBody = jsonDecode(capturedRequest!.body) as Map<String, dynamic>;
      expect(sentBody['name'], 'Mother Updated');
      expect(sentBody.containsKey('phone_number'), isFalse);
    });

    test('deleteContact calls DELETE /contacts/{id} and handles HTTP 204 successfully', () async {
      final fakeStorage = FakeStorageService(testToken);
      http.Request? capturedRequest;

      final mockClient = MockClient((request) async {
        capturedRequest = request;
        // HTTP 204 No Content has no body
        return http.Response('', 204);
      });

      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final contactService = ContactService(apiClient: apiClient);

      // Should complete normally without throwing
      await expectLater(
        contactService.deleteContact('contact-to-delete-123'),
        completes,
      );

      expect(capturedRequest, isNotNull);
      expect(capturedRequest!.method, 'DELETE');
      expect(capturedRequest!.url.path, contains('/contacts/contact-to-delete-123'));
      expect(capturedRequest!.headers['Authorization'], 'Bearer $testToken');
    });

    test('deleteContact throws ApiException on 404 Not Found', () async {
      final fakeStorage = FakeStorageService(testToken);
      final mockClient = MockClient((request) async {
        return http.Response(
          jsonEncode({'detail': 'Emergency contact not found'}),
          404,
          headers: {'content-type': 'application/json'},
        );
      });

      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final contactService = ContactService(apiClient: apiClient);

      expect(
        () => contactService.deleteContact('invalid-id'),
        throwsA(isA<ApiException>().having(
          (e) => e.statusCode,
          'statusCode',
          404,
        ).having(
          (e) => e.message,
          'message',
          'Emergency contact not found',
        )),
      );
    });

    test('operations fail with 401 when unauthenticated', () async {
      final fakeStorage = FakeStorageService(null); // No token stored
      final mockClient = MockClient((request) async {
        return http.Response(
          jsonEncode({'detail': 'Not authenticated'}),
          401,
          headers: {'content-type': 'application/json'},
        );
      });

      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final contactService = ContactService(apiClient: apiClient);

      expect(
        () => contactService.getContacts(),
        throwsA(isA<ApiException>().having(
          (e) => e.statusCode,
          'statusCode',
          401,
        )),
      );
    });
  });
}
