import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:mobile/core/network/api_client.dart';
import 'package:mobile/core/storage/storage_service.dart';
import 'package:mobile/screens/home/home_screen.dart';
import 'package:mobile/screens/incidents/incident_history_screen.dart';
import 'package:mobile/services/auth_service.dart';
import 'package:mobile/services/incident_service.dart';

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
  group('IncidentHistoryScreen Widget Tests', () {
    const testToken = 'valid_bearer_token';

    testWidgets('shows loading indicator initially', (tester) async {
      final mockClient = MockClient((request) async {
        return http.Response('[]', 200, headers: {'content-type': 'application/json'});
      });
      final fakeStorage = FakeStorageService(testToken);
      final incidentService = IncidentService(
        apiClient: ApiClient(client: mockClient, storageService: fakeStorage),
      );

      await tester.pumpWidget(
        MaterialApp(
          home: IncidentHistoryScreen(incidentService: incidentService),
        ),
      );

      expect(find.byType(CircularProgressIndicator), findsOneWidget);
      await tester.pumpAndSettle();
    });

    testWidgets('renders empty history state when no incidents exist', (tester) async {
      final mockClient = MockClient((request) async {
        return http.Response('[]', 200, headers: {'content-type': 'application/json'});
      });
      final fakeStorage = FakeStorageService(testToken);
      final incidentService = IncidentService(
        apiClient: ApiClient(client: mockClient, storageService: fakeStorage),
      );

      await tester.pumpWidget(
        MaterialApp(
          home: IncidentHistoryScreen(incidentService: incidentService),
        ),
      );

      await tester.pumpAndSettle();

      expect(find.text('No Incident Reports Yet'), findsOneWidget);
      expect(
        find.text(
          'When you report an emergency incident or trigger an SOS alert, your incidents will appear here.',
        ),
        findsOneWidget,
      );
      expect(find.byIcon(Icons.history_outlined), findsOneWidget);
    });

    testWidgets('renders incident list with readable badges and details', (tester) async {
      final mockClient = MockClient((request) async {
        return http.Response(
          jsonEncode([
            {
              'id': 'inc-hist-1',
              'title': 'Car collision near bridge',
              'incident_type': 'ROAD_ACCIDENT',
              'severity': 'HIGH',
              'status': 'IN_PROGRESS',
              'latitude': 21.1702,
              'longitude': 72.8311,
              'address': 'Near Sardar Bridge, Surat',
              'created_at': '2026-09-27T10:00:00.000Z',
            },
            {
              'id': 'inc-hist-2',
              'title': 'Kitchen Fire Alert',
              'incident_type': 'FIRE',
              'severity': 'CRITICAL',
              'status': 'PENDING',
              'latitude': 21.1800,
              'longitude': 72.8400,
              'address': null,
              'created_at': '2026-09-27T09:30:00.000Z',
            }
          ]),
          200,
          headers: {'content-type': 'application/json'},
        );
      });
      final fakeStorage = FakeStorageService(testToken);
      final incidentService = IncidentService(
        apiClient: ApiClient(client: mockClient, storageService: fakeStorage),
      );

      await tester.pumpWidget(
        MaterialApp(
          home: IncidentHistoryScreen(incidentService: incidentService),
        ),
      );

      await tester.pumpAndSettle();

      expect(find.text('Car collision near bridge'), findsOneWidget);
      expect(find.text('Road Accident'), findsOneWidget);
      expect(find.text('High'), findsOneWidget);
      expect(find.text('In Progress'), findsOneWidget);
      expect(find.text('Near Sardar Bridge, Surat'), findsOneWidget);

      expect(find.text('Kitchen Fire Alert'), findsOneWidget);
      expect(find.text('Fire'), findsOneWidget);
      expect(find.text('Critical'), findsOneWidget);
      expect(find.text('Pending'), findsOneWidget);
    });

    testWidgets('displays error state with retry button on API failure and retries', (tester) async {
      int callCount = 0;
      final mockClient = MockClient((request) async {
        callCount++;
        if (callCount == 1) {
          return http.Response(
            jsonEncode({'detail': 'Network connection timeout'}),
            500,
            headers: {'content-type': 'application/json'},
          );
        }
        return http.Response(
          jsonEncode([
            {
              'id': 'inc-hist-retry',
              'title': 'Medical Emergency at Mall',
              'incident_type': 'MEDICAL_EMERGENCY',
              'severity': 'CRITICAL',
              'status': 'RESOLVED',
              'latitude': 21.1900,
              'longitude': 72.8200,
              'created_at': '2026-09-27T11:00:00.000Z',
            }
          ]),
          200,
          headers: {'content-type': 'application/json'},
        );
      });
      final fakeStorage = FakeStorageService(testToken);
      final incidentService = IncidentService(
        apiClient: ApiClient(client: mockClient, storageService: fakeStorage),
      );

      await tester.pumpWidget(
        MaterialApp(
          home: IncidentHistoryScreen(incidentService: incidentService),
        ),
      );

      await tester.pumpAndSettle();

      expect(find.text('Failed to Load History'), findsOneWidget);
      expect(find.byKey(const Key('retry_history_button')), findsOneWidget);

      await tester.tap(find.byKey(const Key('retry_history_button')));
      await tester.pumpAndSettle();

      expect(find.text('Medical Emergency at Mall'), findsOneWidget);
      expect(find.text('Medical Emergency'), findsOneWidget);
      expect(find.text('Resolved'), findsOneWidget);
    });

    testWidgets('tapping an incident navigates to details with incident ID', (tester) async {
      final mockClient = MockClient((request) async {
        return http.Response(
          jsonEncode([
            {
              'id': 'inc-target-99',
              'title': 'Flash Flood Warning',
              'incident_type': 'FLOOD',
              'severity': 'HIGH',
              'status': 'IN_PROGRESS',
              'latitude': 21.1500,
              'longitude': 72.8000,
              'created_at': '2026-09-27T10:00:00.000Z',
            }
          ]),
          200,
          headers: {'content-type': 'application/json'},
        );
      });
      final fakeStorage = FakeStorageService(testToken);
      final incidentService = IncidentService(
        apiClient: ApiClient(client: mockClient, storageService: fakeStorage),
      );

      String? passedIncidentId;

      await tester.pumpWidget(
        MaterialApp(
          home: IncidentHistoryScreen(incidentService: incidentService),
          onGenerateRoute: (settings) {
            if (settings.name == '/incident-details') {
              passedIncidentId = settings.arguments as String?;
              return MaterialPageRoute(
                builder: (_) => Scaffold(
                  body: Text('Details Screen: $passedIncidentId'),
                ),
              );
            }
            return null;
          },
        ),
      );

      await tester.pumpAndSettle();

      final cardFinder = find.byKey(const Key('incident_card_inc-target-99'));
      expect(cardFinder, findsOneWidget);

      await tester.tap(cardFinder);
      await tester.pumpAndSettle();

      expect(passedIncidentId, 'inc-target-99');
      expect(find.text('Details Screen: inc-target-99'), findsOneWidget);
    });

    testWidgets('HomeScreen Incident History action tile navigates to /incident-history', (tester) async {
      tester.view.physicalSize = const Size(800, 1200);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final mockClient = MockClient((request) async {
        return http.Response(
          jsonEncode({
            'id': 'user-1',
            'full_name': 'Aarav Patel',
            'phone_number': '+919876543210',
            'role': 'CITIZEN',
            'is_active': true,
            'created_at': '2026-09-26T16:20:00.000Z',
            'updated_at': '2026-09-26T16:20:00.000Z',
          }),
          200,
          headers: {'content-type': 'application/json'},
        );
      });
      final fakeStorage = FakeStorageService(testToken);
      final authService = AuthService(
        apiClient: ApiClient(client: mockClient, storageService: fakeStorage),
        storageService: fakeStorage,
      );

      bool navigatedToHistory = false;

      await tester.pumpWidget(
        MaterialApp(
          home: HomeScreen(authService: authService),
          routes: {
            '/incident-history': (context) {
              navigatedToHistory = true;
              return const Scaffold(body: Text('Incident History Screen'));
            },
          },
        ),
      );

      await tester.pumpAndSettle();

      final historyTile = find.text('Incident History');
      expect(historyTile, findsOneWidget);
      await tester.ensureVisible(historyTile);
      await tester.tap(historyTile);
      await tester.pumpAndSettle();

      expect(navigatedToHistory, isTrue);
      expect(find.text('Incident History Screen'), findsOneWidget);
    });

    testWidgets('renders fallback Untitled Incident and Type not specified for null fields', (tester) async {
      final mockClient = MockClient((request) async {
        return http.Response(
          jsonEncode([
            {
              'id': 'inc-hist-null',
              'title': null,
              'incident_type': null,
              'severity': 'MEDIUM',
              'status': 'PENDING',
              'latitude': 23.0225,
              'longitude': 72.5714,
              'address': null,
              'reporter_id': 'user-123',
              'created_at': '2026-09-28T10:00:00.000Z',
              'updated_at': null,
            }
          ]),
          200,
          headers: {'content-type': 'application/json'},
        );
      });
      final fakeStorage = FakeStorageService(testToken);
      final incidentService = IncidentService(
        apiClient: ApiClient(client: mockClient, storageService: fakeStorage),
      );

      await tester.pumpWidget(
        MaterialApp(
          home: IncidentHistoryScreen(incidentService: incidentService),
        ),
      );

      await tester.pumpAndSettle();

      expect(find.text('Untitled Incident'), findsOneWidget);
      expect(find.text('Type not specified'), findsOneWidget);
      expect(find.text('Medium'), findsOneWidget);
      expect(find.text('Pending'), findsOneWidget);
    });
  });
}
