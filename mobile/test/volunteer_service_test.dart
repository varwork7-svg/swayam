import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:mobile/core/network/api_client.dart';
import 'package:mobile/core/storage/storage_service.dart';
import 'package:mobile/models/volunteer_profile.dart';
import 'package:mobile/services/volunteer_service.dart';

class FakeStorageService implements StorageService {
  String? _token;

  FakeStorageService([this._token = 'test_volunteer_token']);

  @override
  Future<void> saveAccessToken(String token) async {
    _token = token;
  }

  @override
  Future<String?> getAccessToken() async => _token;

  @override
  Future<void> deleteAccessToken() async {
    _token = null;
  }

  @override
  Future<bool> hasAccessToken() async => _token != null && _token!.isNotEmpty;
}

void main() {
  group('VolunteerProfile Model Tests', () {
    test('VolunteerProfile parses JSON correctly', () {
      final json = {
        'id': 'vol-123',
        'user_id': 'user-456',
        'full_name': 'Ravi Kumar',
        'phone_number': '+919876543210',
        'email': 'ravi@example.com',
        'is_available': true,
        'current_latitude': 28.6139,
        'current_longitude': 77.2090,
        'last_location_updated_at': '2026-10-21T10:00:00.000Z',
        'created_at': '2026-10-21T09:00:00.000Z',
      };

      final profile = VolunteerProfile.fromJson(json);

      expect(profile.id, 'vol-123');
      expect(profile.userId, 'user-456');
      expect(profile.fullName, 'Ravi Kumar');
      expect(profile.phoneNumber, '+919876543210');
      expect(profile.email, 'ravi@example.com');
      expect(profile.isAvailable, isTrue);
      expect(profile.currentLatitude, 28.6139);
      expect(profile.currentLongitude, 77.2090);
      expect(profile.lastLocationUpdatedAt, isNotNull);
    });

    test('VolunteerProfile parses string-encoded coordinates correctly without typecast error', () {
      final json = {
        'id': 'vol-123',
        'user_id': 'user-456',
        'full_name': 'Ravi Kumar',
        'phone_number': '+919876543210',
        'email': 'ravi@example.com',
        'is_available': true,
        'current_latitude': '21.1753827',
        'current_longitude': '72.8657192',
        'last_location_updated_at': '2026-10-21T10:00:00.000Z',
        'created_at': '2026-10-21T09:00:00.000Z',
      };

      final profile = VolunteerProfile.fromJson(json);

      expect(profile.currentLatitude, closeTo(21.1753827, 0.000001));
      expect(profile.currentLongitude, closeTo(72.8657192, 0.000001));
    });

    test('VolunteerProfile serializes to JSON correctly', () {
      final profile = VolunteerProfile(
        id: 'vol-1',
        userId: 'u-1',
        fullName: 'Anita Roy',
        phoneNumber: '+919811122233',
        isAvailable: false,
        currentLatitude: 12.9716,
        currentLongitude: 77.5946,
        lastLocationUpdatedAt: DateTime.parse('2026-10-21T12:00:00.000Z'),
        createdAt: DateTime.parse('2026-10-21T08:00:00.000Z'),
      );

      final map = profile.toJson();
      expect(map['id'], 'vol-1');
      expect(map['full_name'], 'Anita Roy');
      expect(map['is_available'], isFalse);
      expect(map['current_latitude'], 12.9716);
      expect(map['current_longitude'], 77.5946);
    });
  });

  group('VolunteerService Unit Tests', () {
    test('getProfile calls GET /api/v1/volunteers/me', () async {
      final fakeStorage = FakeStorageService();
      final mockClient = MockClient((request) async {
        expect(request.url.path, '/api/v1/volunteers/me');
        expect(request.method, 'GET');
        return http.Response(
          jsonEncode({
            'id': 'vol-001',
            'user_id': 'u-001',
            'full_name': 'Meera Patel',
            'phone_number': '+919876500000',
            'email': null,
            'is_available': true,
            'current_latitude': 19.0760,
            'current_longitude': 72.8777,
            'last_location_updated_at': '2026-10-21T14:00:00.000Z',
            'created_at': '2026-10-21T10:00:00.000Z',
          }),
          200,
          headers: {'content-type': 'application/json'},
        );
      });

      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final volunteerService = VolunteerService(client: apiClient);

      final profile = await volunteerService.getProfile();
      expect(profile.id, 'vol-001');
      expect(profile.fullName, 'Meera Patel');
      expect(profile.isAvailable, isTrue);
    });

    test('updateLocation calls PATCH /api/v1/volunteers/me/location', () async {
      final fakeStorage = FakeStorageService();
      final mockClient = MockClient((request) async {
        expect(request.url.path, '/api/v1/volunteers/me/location');
        expect(request.method, 'PATCH');
        final body = jsonDecode(request.body) as Map<String, dynamic>;
        expect(body['latitude'], 13.0827);
        expect(body['longitude'], 80.2707);

        return http.Response(
          jsonEncode({
            'id': 'vol-002',
            'user_id': 'u-002',
            'full_name': 'Karan Singh',
            'phone_number': '+919876511111',
            'is_available': true,
            'current_latitude': 13.0827,
            'current_longitude': 80.2707,
            'last_location_updated_at': '2026-10-21T15:00:00.000Z',
            'created_at': '2026-10-21T10:00:00.000Z',
          }),
          200,
          headers: {'content-type': 'application/json'},
        );
      });

      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final volunteerService = VolunteerService(client: apiClient);

      final updated = await volunteerService.updateLocation(
        latitude: 13.0827,
        longitude: 80.2707,
      );
      expect(updated.currentLatitude, 13.0827);
      expect(updated.currentLongitude, 80.2707);
    });

    test('updateAvailability calls PATCH /api/v1/volunteers/me/availability', () async {
      final fakeStorage = FakeStorageService();
      final mockClient = MockClient((request) async {
        expect(request.url.path, '/api/v1/volunteers/me/availability');
        expect(request.method, 'PATCH');
        final body = jsonDecode(request.body) as Map<String, dynamic>;
        expect(body['is_available'], isFalse);

        return http.Response(
          jsonEncode({
            'id': 'vol-003',
            'user_id': 'u-003',
            'full_name': 'Kavita Sen',
            'phone_number': '+919876522222',
            'is_available': false,
            'current_latitude': null,
            'current_longitude': null,
            'last_location_updated_at': null,
            'created_at': '2026-10-21T10:00:00.000Z',
          }),
          200,
          headers: {'content-type': 'application/json'},
        );
      });

      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final volunteerService = VolunteerService(client: apiClient);

      final updated = await volunteerService.updateAvailability(isAvailable: false);
      expect(updated.isAvailable, isFalse);
    });
  });
}
