import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:mobile/core/network/api_client.dart';
import 'package:mobile/core/storage/storage_service.dart';
import 'package:mobile/models/user.dart';
import 'package:mobile/models/volunteer_profile.dart';
import 'package:mobile/screens/volunteer/volunteer_dashboard_screen.dart';
import 'package:mobile/services/auth_service.dart';
import 'package:mobile/services/incident_service.dart';
import 'package:mobile/services/location_service.dart';
import 'package:mobile/services/volunteer_service.dart';

class FakeStorageService implements StorageService {
  String? _token;

  FakeStorageService([this._token = 'mock_volunteer_token']);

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

class FakeLocationProvider implements LocationProvider {
  final Position? position;

  FakeLocationProvider({this.position});

  @override
  Future<bool> isLocationServiceEnabled() async => true;

  @override
  Future<LocationPermission> checkPermission() async =>
      LocationPermission.whileInUse;

  @override
  Future<LocationPermission> requestPermission() async =>
      LocationPermission.whileInUse;

  @override
  Future<Position> getCurrentPosition() async =>
      position ??
      Position(
        longitude: 77.2090,
        latitude: 28.6139,
        timestamp: DateTime.now(),
        accuracy: 10.0,
        altitude: 0.0,
        altitudeAccuracy: 0.0,
        heading: 0.0,
        headingAccuracy: 0.0,
        speed: 0.0,
        speedAccuracy: 0.0,
      );

  @override
  Future<bool> openAppSettings() async => true;

  @override
  Future<bool> openLocationSettings() async => true;
}

void main() {
  group('Phase 14 Volunteer Duty & Location Telemetry Tests', () {
    final testDate = DateTime.parse('2026-10-21T10:00:00.000Z');
    final testVolunteerUser = User(
      id: 'vol-user-1',
      fullName: 'Vikram Malhotra',
      phoneNumber: '+919876543210',
      role: 'VOLUNTEER',
      isActive: true,
      createdAt: testDate,
      updatedAt: testDate,
    );

    testWidgets('Toggling availability switch calls updateAvailability and updates UI state', (tester) async {
      final fakeStorage = FakeStorageService();
      bool isAvailableInBackend = false;

      final mockClient = MockClient((request) async {
        if (request.url.path.contains('/incidents')) {
          return http.Response('[]', 200, headers: {'content-type': 'application/json'});
        }
        if (request.url.path.contains('/volunteers/me/availability') && request.method == 'PATCH') {
          final body = jsonDecode(request.body) as Map<String, dynamic>;
          isAvailableInBackend = body['is_available'] as bool;
          return http.Response(
            jsonEncode({
              'id': 'vol-profile-1',
              'user_id': 'vol-user-1',
              'full_name': 'Vikram Malhotra',
              'phone_number': '+919876543210',
              'is_available': isAvailableInBackend,
              'current_latitude': 28.6139,
              'current_longitude': 77.2090,
              'created_at': '2026-10-21T10:00:00.000Z',
            }),
            200,
            headers: {'content-type': 'application/json'},
          );
        }
        if (request.url.path.contains('/volunteers/me')) {
          return http.Response(
            jsonEncode({
              'id': 'vol-profile-1',
              'user_id': 'vol-user-1',
              'full_name': 'Vikram Malhotra',
              'phone_number': '+919876543210',
              'is_available': isAvailableInBackend,
              'current_latitude': 28.6139,
              'current_longitude': 77.2090,
              'created_at': '2026-10-21T10:00:00.000Z',
            }),
            200,
            headers: {'content-type': 'application/json'},
          );
        }
        return http.Response('{}', 200);
      });

      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final volunteerService = VolunteerService(client: apiClient);
      final incidentService = IncidentService(apiClient: apiClient);
      final authService = AuthService(apiClient: apiClient, storageService: fakeStorage);

      await tester.pumpWidget(
        MaterialApp(
          home: VolunteerDashboardScreen(
            currentUser: testVolunteerUser,
            authService: authService,
            incidentService: incidentService,
            volunteerService: volunteerService,
          ),
        ),
      );

      await tester.pumpAndSettle();

      // Find switch
      final switchFinder = find.byKey(const Key('volunteer_availability_switch'));
      expect(switchFinder, findsOneWidget);

      final initialSwitch = tester.widget<Switch>(switchFinder);
      expect(initialSwitch.value, isFalse);

      // Toggle switch to ON
      await tester.tap(switchFinder);
      await tester.pumpAndSettle();

      expect(isAvailableInBackend, isTrue);
      final updatedSwitch = tester.widget<Switch>(switchFinder);
      expect(updatedSwitch.value, isTrue);
      expect(find.textContaining('You are now ON DUTY'), findsOneWidget);
    });

    testWidgets('Tapping Sync GPS calls updateLocation with coordinates', (tester) async {
      final fakeStorage = FakeStorageService();
      double? syncedLat;
      double? syncedLon;

      final mockClient = MockClient((request) async {
        if (request.url.path.contains('/incidents')) {
          return http.Response('[]', 200, headers: {'content-type': 'application/json'});
        }
        if (request.url.path.contains('/volunteers/me/location') && request.method == 'PATCH') {
          final body = jsonDecode(request.body) as Map<String, dynamic>;
          syncedLat = (body['latitude'] as num).toDouble();
          syncedLon = (body['longitude'] as num).toDouble();
          return http.Response(
            jsonEncode({
              'id': 'vol-profile-1',
              'user_id': 'vol-user-1',
              'full_name': 'Vikram Malhotra',
              'phone_number': '+919876543210',
              'is_available': true,
              'current_latitude': syncedLat,
              'current_longitude': syncedLon,
              'created_at': '2026-10-21T10:00:00.000Z',
            }),
            200,
            headers: {'content-type': 'application/json'},
          );
        }
        if (request.url.path.contains('/volunteers/me')) {
          return http.Response(
            jsonEncode({
              'id': 'vol-profile-1',
              'user_id': 'vol-user-1',
              'full_name': 'Vikram Malhotra',
              'phone_number': '+919876543210',
              'is_available': true,
              'current_latitude': null,
              'current_longitude': null,
              'created_at': '2026-10-21T10:00:00.000Z',
            }),
            200,
            headers: {'content-type': 'application/json'},
          );
        }
        return http.Response('{}', 200);
      });

      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final volunteerService = VolunteerService(client: apiClient);
      final incidentService = IncidentService(apiClient: apiClient);
      final authService = AuthService(apiClient: apiClient, storageService: fakeStorage);
      final locationService = LocationService(
        locationProvider: FakeLocationProvider(
          position: Position(
            latitude: 28.6139,
            longitude: 77.2090,
            timestamp: DateTime.now(),
            accuracy: 5.0,
            altitude: 0.0,
            altitudeAccuracy: 0.0,
            heading: 0.0,
            headingAccuracy: 0.0,
            speed: 0.0,
            speedAccuracy: 0.0,
          ),
        ),
      );

      await tester.pumpWidget(
        MaterialApp(
          home: VolunteerDashboardScreen(
            currentUser: testVolunteerUser,
            authService: authService,
            incidentService: incidentService,
            volunteerService: volunteerService,
            locationService: locationService,
          ),
        ),
      );

      await tester.pumpAndSettle();

      final syncButtonFinder = find.byKey(const Key('sync_gps_button'));
      expect(syncButtonFinder, findsOneWidget);

      await tester.tap(syncButtonFinder);
      await tester.pumpAndSettle();

      expect(syncedLat, 28.6139);
      expect(syncedLon, 77.2090);
      expect(find.textContaining('Live GPS location synchronized'), findsOneWidget);
    });
  });
}
