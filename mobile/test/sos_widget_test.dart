import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:mobile/core/network/api_client.dart';
import 'package:mobile/core/storage/storage_service.dart';
import 'package:mobile/screens/home/home_screen.dart';
import 'package:mobile/services/auth_service.dart';
import 'package:mobile/services/incident_service.dart';
import 'package:mobile/services/location_service.dart';

class FakeStorageService implements StorageService {
  String? _token;

  FakeStorageService([this._token = 'test_token']);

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
  Future<bool> hasAccessToken() async => _token != null;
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
        longitude: 72.8311,
        latitude: 21.1702,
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
  group('Step 8.5 SOS Widget Tests', () {
    testWidgets('SOS button is present on HomeScreen', (tester) async {
      final fakeStorage = FakeStorageService();
      final mockClient = MockClient((request) async {
        return http.Response(
          jsonEncode({
            'id': 'u1',
            'full_name': 'Test Citizen',
            'phone_number': '+919876543210',
            'role': 'CITIZEN',
          }),
          200,
        );
      });

      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final authService = AuthService(apiClient: apiClient, storageService: fakeStorage);
      final incidentService = IncidentService(apiClient: apiClient);
      final locationService = LocationService(locationProvider: FakeLocationProvider());

      await tester.pumpWidget(
        MaterialApp(
          home: HomeScreen(
            authService: authService,
            incidentService: incidentService,
            locationService: locationService,
          ),
        ),
      );

      await tester.pumpAndSettle();

      expect(find.text('EMERGENCY SOS'), findsOneWidget);
      expect(find.text('TRIGGER SOS'), findsOneWidget);
      expect(find.byKey(const Key('sos_trigger_button')), findsOneWidget);
    });

    testWidgets('Confirmation dialog appears when SOS is tapped and can be cancelled', (tester) async {
      final fakeStorage = FakeStorageService();
      var sosCallCount = 0;

      final mockClient = MockClient((request) async {
        if (request.url.path.contains('/incidents/sos')) {
          sosCallCount++;
        }
        return http.Response(
          jsonEncode({'id': 'u1', 'full_name': 'Citizen'}),
          200,
        );
      });

      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final authService = AuthService(apiClient: apiClient, storageService: fakeStorage);
      final incidentService = IncidentService(apiClient: apiClient);
      final locationService = LocationService(locationProvider: FakeLocationProvider());

      await tester.pumpWidget(
        MaterialApp(
          home: HomeScreen(
            authService: authService,
            incidentService: incidentService,
            locationService: locationService,
          ),
        ),
      );
      await tester.pumpAndSettle();

      // Tap TRIGGER SOS
      await tester.tap(find.byKey(const Key('sos_trigger_button')));
      await tester.pumpAndSettle();

      // Dialog appears
      expect(find.text('Trigger Emergency SOS?'), findsOneWidget);
      expect(find.text('Confirm SOS'), findsOneWidget);
      expect(find.text('Cancel'), findsOneWidget);

      // Cancel
      await tester.tap(find.text('Cancel'));
      await tester.pumpAndSettle();

      // Dialog dismissed and no SOS called
      expect(find.text('Trigger Emergency SOS?'), findsNothing);
      expect(sosCallCount, 0);
    });

    testWidgets('Confirming SOS triggers service and shows success dialog', (tester) async {
      final fakeStorage = FakeStorageService();
      var sosCalled = false;

      final mockClient = MockClient((request) async {
        if (request.url.path.contains('/incidents/sos')) {
          sosCalled = true;
          return http.Response(
            jsonEncode({
              'id': 'sos-incident-abc',
              'title': 'SOS Alert',
              'description': 'Emergency SOS triggered',
              'incident_type': 'OTHER',
              'severity': 'CRITICAL',
              'status': 'PENDING',
              'latitude': 21.1702,
              'longitude': 72.8311,
              'address': null,
              'reporter_id': 'u1',
              'created_at': '2026-09-27T10:00:00.000Z',
              'updated_at': '2026-09-27T10:00:00.000Z',
            }),
            201,
            headers: {'content-type': 'application/json'},
          );
        }
        return http.Response(
          jsonEncode({'id': 'u1', 'full_name': 'Citizen'}),
          200,
        );
      });

      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final authService = AuthService(apiClient: apiClient, storageService: fakeStorage);
      final incidentService = IncidentService(apiClient: apiClient);
      final locationService = LocationService(locationProvider: FakeLocationProvider());

      await tester.pumpWidget(
        MaterialApp(
          home: HomeScreen(
            authService: authService,
            incidentService: incidentService,
            locationService: locationService,
          ),
        ),
      );
      await tester.pumpAndSettle();

      // Tap TRIGGER SOS
      await tester.tap(find.byKey(const Key('sos_trigger_button')));
      await tester.pumpAndSettle();

      // Confirm SOS
      await tester.tap(find.text('Confirm SOS'));
      await tester.pumpAndSettle();

      expect(sosCalled, isTrue);
      expect(find.text('SOS Alert Submitted'), findsOneWidget);
      expect(find.textContaining('Incident ID: sos-incident-abc'), findsOneWidget);

      // Dismiss success dialog
      await tester.tap(find.text('OK'));
      await tester.pumpAndSettle();

      expect(find.text('SOS Alert Submitted'), findsNothing);
      expect(find.text('TRIGGER SOS'), findsOneWidget);
    });

    testWidgets('Duplicate submission protection: button disabled while in progress', (tester) async {
      final fakeStorage = FakeStorageService();
      final completer = Completer<http.Response>();

      final mockClient = MockClient((request) async {
        if (request.url.path.contains('/incidents/sos')) {
          return completer.future;
        }
        return http.Response(
          jsonEncode({'id': 'u1', 'full_name': 'Citizen'}),
          200,
        );
      });

      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final authService = AuthService(apiClient: apiClient, storageService: fakeStorage);
      final incidentService = IncidentService(apiClient: apiClient);
      final locationService = LocationService(locationProvider: FakeLocationProvider());

      await tester.pumpWidget(
        MaterialApp(
          home: HomeScreen(
            authService: authService,
            incidentService: incidentService,
            locationService: locationService,
          ),
        ),
      );
      await tester.pumpAndSettle();

      // Tap TRIGGER SOS
      await tester.tap(find.byKey(const Key('sos_trigger_button')));
      await tester.pumpAndSettle();

      // Tap Confirm SOS
      await tester.tap(find.text('Confirm SOS'));
      await tester.pump(); // Advance one frame to show progress state

      // Trigger button should be gone / disabled, replaced by progress indicator
      expect(find.byKey(const Key('sos_trigger_button')), findsNothing);
      expect(find.text('Acquiring location & transmitting SOS alert...'), findsOneWidget);

      // Complete the backend response
      completer.complete(
        http.Response(
          jsonEncode({
            'id': 'sos-123',
            'title': 'SOS Alert',
            'severity': 'CRITICAL',
            'status': 'PENDING',
            'latitude': 21.17,
            'longitude': 72.83,
            'created_at': '2026-09-27T10:00:00.000Z',
            'updated_at': '2026-09-27T10:00:00.000Z',
          }),
          201,
          headers: {'content-type': 'application/json'},
        ),
      );

      await tester.pumpAndSettle();
      expect(find.text('SOS Alert Submitted'), findsOneWidget);
    });
  });
}
