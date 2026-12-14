import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:mobile/core/network/api_client.dart';
import 'package:mobile/core/storage/storage_service.dart';
import 'package:mobile/models/user.dart';
import 'package:mobile/screens/home/home_screen.dart';
import 'package:mobile/screens/home/sos_screen.dart';
import 'package:mobile/screens/volunteer/volunteer_dashboard_screen.dart';
import 'package:mobile/services/auth_service.dart';
import 'package:mobile/services/incident_service.dart';
import 'package:mobile/services/location_service.dart';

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
  group('Phase 9.5B Volunteer Dashboard Widget Tests', () {
    final testDate = DateTime.parse('2026-09-30T10:00:00.000Z');
    final testVolunteerUser = User(
      id: 'vol-user-1',
      fullName: 'Sarah Volunteer',
      phoneNumber: '+919876543210',
      role: 'VOLUNTEER',
      isActive: true,
      createdAt: testDate,
      updatedAt: testDate,
    );

    final pendingIncidentsJson = [
      {
        'id': 'inc-pending-1',
        'title': 'Chemical Leak in Warehouse',
        'description': 'Pungent smell and yellow smoke detected near dock 4',
        'incident_type': 'OTHER',
        'severity': 'HIGH',
        'status': 'PENDING',
        'latitude': 21.1702,
        'longitude': 72.8311,
        'address': 'Industrial Estate, Pandesara, Surat',
        'reporter_id': 'user-cit-10',
        'created_at': '2026-09-30T10:00:00.000Z',
        'updated_at': '2026-09-30T10:00:00.000Z',
      },
      {
        'id': 'inc-pending-2',
        'title': 'Two Wheeler Accident',
        'description': 'Collision near junction, rider injured',
        'incident_type': 'ROAD_ACCIDENT',
        'severity': 'CRITICAL',
        'status': 'PENDING',
        'latitude': 21.1950,
        'longitude': 72.8250,
        'address': null,
        'reporter_id': 'user-cit-11',
        'created_at': '2026-09-30T10:15:00.000Z',
        'updated_at': null,
      },
    ];

    testWidgets('1. Volunteer dashboard loads and displays pending emergency incidents', (tester) async {
      final fakeStorage = FakeStorageService();
      final mockClient = MockClient((request) async {
        if (request.url.path.contains('/incidents') &&
            request.url.queryParameters['status'] == 'PENDING') {
          return http.Response(
            jsonEncode(pendingIncidentsJson),
            200,
            headers: {'content-type': 'application/json'},
          );
        }
        if (request.url.path.contains('/auth/me')) {
          return http.Response(
            jsonEncode({
              'id': 'vol-user-1',
              'full_name': 'Sarah Volunteer',
              'phone_number': '+919876543210',
              'role': 'VOLUNTEER',
              'is_active': true,
              'created_at': '2026-09-30T10:00:00.000Z',
              'updated_at': '2026-09-30T10:00:00.000Z',
            }),
            200,
            headers: {'content-type': 'application/json'},
          );
        }
        return http.Response('{}', 200);
      });

      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final incidentService = IncidentService(apiClient: apiClient);
      final authService = AuthService(apiClient: apiClient, storageService: fakeStorage);

      await tester.pumpWidget(
        MaterialApp(
          home: VolunteerDashboardScreen(
            currentUser: testVolunteerUser,
            authService: authService,
            incidentService: incidentService,
          ),
        ),
      );

      // Verify loading state before settle
      expect(find.byKey(const Key('volunteer_loading_indicator')), findsOneWidget);

      await tester.pumpAndSettle();

      // Volunteer identity indication
      expect(find.text('SWAYAM Volunteer'), findsOneWidget);
      expect(find.text('Hello, Sarah'), findsOneWidget);
      expect(find.text('VOLUNTEER'), findsOneWidget);
      expect(find.text('Emergency Responder Active • Live Incident Feed'), findsOneWidget);

      // Section and count
      expect(find.text('Pending Emergency Incidents'), findsOneWidget);
      expect(find.text('2 Pending'), findsOneWidget);

      // Incident 1 verification
      expect(find.text('Chemical Leak in Warehouse'), findsOneWidget);
      expect(find.text('Other'), findsOneWidget);
      expect(find.text('High'), findsOneWidget);
      expect(find.text('Industrial Estate, Pandesara, Surat'), findsOneWidget);
      expect(find.text('Pungent smell and yellow smoke detected near dock 4'), findsOneWidget);

      // Incident 2 verification (null address fallback to coordinates)
      expect(find.text('Two Wheeler Accident'), findsOneWidget);
      expect(find.text('Road Accident'), findsOneWidget);
      expect(find.text('Critical'), findsOneWidget);
      expect(find.text('21.1950, 72.8250'), findsOneWidget);

      // Verification that read-only Phase 9.5B does NOT show an Accept button
      expect(find.text('Accept'), findsNothing);
      expect(find.text('ACCEPT'), findsNothing);
      expect(find.text('Accept Incident'), findsNothing);
    });

    testWidgets('2. Empty pending-incident state is displayed when no incidents await response', (tester) async {
      final fakeStorage = FakeStorageService();
      final mockClient = MockClient((request) async {
        if (request.url.path.contains('/incidents') &&
            request.url.queryParameters['status'] == 'PENDING') {
          return http.Response(
            '[]',
            200,
            headers: {'content-type': 'application/json'},
          );
        }
        return http.Response('{}', 200);
      });

      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final incidentService = IncidentService(apiClient: apiClient);
      final authService = AuthService(apiClient: apiClient, storageService: fakeStorage);

      await tester.pumpWidget(
        MaterialApp(
          home: VolunteerDashboardScreen(
            currentUser: testVolunteerUser,
            authService: authService,
            incidentService: incidentService,
          ),
        ),
      );

      await tester.pumpAndSettle();

      expect(find.text('No Pending Incidents'), findsOneWidget);
      expect(
        find.textContaining('There are currently no emergency incidents awaiting volunteer response.'),
        findsOneWidget,
      );
      expect(find.text('0 Pending'), findsOneWidget);
    });

    testWidgets('3. Error state is displayed with retry button on request failure', (tester) async {
      final fakeStorage = FakeStorageService();
      int callCount = 0;

      final mockClient = MockClient((request) async {
        if (request.url.path.contains('/incidents') &&
            request.url.queryParameters['status'] == 'PENDING') {
          callCount++;
          if (callCount == 1) {
            return http.Response(
              jsonEncode({'detail': 'Volunteer network communication timeout'}),
              500,
              headers: {'content-type': 'application/json'},
            );
          }
          return http.Response(
            jsonEncode(pendingIncidentsJson),
            200,
            headers: {'content-type': 'application/json'},
          );
        }
        return http.Response('{}', 200);
      });

      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final incidentService = IncidentService(apiClient: apiClient);
      final authService = AuthService(apiClient: apiClient, storageService: fakeStorage);

      await tester.pumpWidget(
        MaterialApp(
          home: VolunteerDashboardScreen(
            currentUser: testVolunteerUser,
            authService: authService,
            incidentService: incidentService,
          ),
        ),
      );

      await tester.pumpAndSettle();

      // Error state displayed
      expect(find.text('Unable to Load Incidents'), findsOneWidget);
      expect(find.text('Volunteer network communication timeout'), findsOneWidget);
      expect(find.byKey(const Key('retry_pending_incidents_button')), findsOneWidget);

      // Tap Retry button
      await tester.tap(find.byKey(const Key('retry_pending_incidents_button')));
      await tester.pumpAndSettle();

      // Successfully recovered
      expect(find.text('Unable to Load Incidents'), findsNothing);
      expect(find.text('Chemical Leak in Warehouse'), findsOneWidget);
      expect(find.text('2 Pending'), findsOneWidget);
    });

    testWidgets('4. Refresh button triggers reload of pending incidents', (tester) async {
      final fakeStorage = FakeStorageService();
      int fetchCount = 0;

      final mockClient = MockClient((request) async {
        if (request.url.path.contains('/incidents') &&
            request.url.queryParameters['status'] == 'PENDING') {
          fetchCount++;
          return http.Response(
            jsonEncode(pendingIncidentsJson),
            200,
            headers: {'content-type': 'application/json'},
          );
        }
        return http.Response('{}', 200);
      });

      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final incidentService = IncidentService(apiClient: apiClient);
      final authService = AuthService(apiClient: apiClient, storageService: fakeStorage);

      await tester.pumpWidget(
        MaterialApp(
          home: VolunteerDashboardScreen(
            currentUser: testVolunteerUser,
            authService: authService,
            incidentService: incidentService,
          ),
        ),
      );

      await tester.pumpAndSettle();
      expect(fetchCount, 1);

      // Tap AppBar refresh icon button
      await tester.tap(find.byTooltip('Refresh Incidents'));
      await tester.pumpAndSettle();

      expect(fetchCount, 2);
    });

    testWidgets('5. Tapping an incident opens details screen with incident ID and can return', (tester) async {
      final fakeStorage = FakeStorageService();
      String? passedIncidentId;

      final mockClient = MockClient((request) async {
        if (request.url.path.contains('/incidents') &&
            request.url.queryParameters['status'] == 'PENDING') {
          return http.Response(
            jsonEncode(pendingIncidentsJson),
            200,
            headers: {'content-type': 'application/json'},
          );
        }
        return http.Response('{}', 200);
      });

      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final incidentService = IncidentService(apiClient: apiClient);
      final authService = AuthService(apiClient: apiClient, storageService: fakeStorage);

      await tester.pumpWidget(
        MaterialApp(
          home: VolunteerDashboardScreen(
            currentUser: testVolunteerUser,
            authService: authService,
            incidentService: incidentService,
          ),
          routes: {
            '/incident-details': (context) {
              passedIncidentId =
                  ModalRoute.of(context)?.settings.arguments as String?;
              return Scaffold(
                appBar: AppBar(
                  title: const Text('Incident Details Mock'),
                  leading: BackButton(
                    onPressed: () => Navigator.pop(context),
                  ),
                ),
                body: Text('Details for $passedIncidentId'),
              );
            },
          },
        ),
      );

      await tester.pumpAndSettle();

      // Tap on the first incident card
      final incidentTile = find.text('Chemical Leak in Warehouse');
      expect(incidentTile, findsOneWidget);
      await tester.tap(incidentTile);
      await tester.pumpAndSettle();

      // Details screen opened with expected ID
      expect(passedIncidentId, 'inc-pending-1');
      expect(find.text('Details for inc-pending-1'), findsOneWidget);
      expect(find.text('Incident Details Mock'), findsOneWidget);

      // Tap back button
      await tester.tap(find.byType(BackButton));
      await tester.pumpAndSettle();

      // Returned to volunteer dashboard
      expect(find.text('SWAYAM Volunteer'), findsOneWidget);
      expect(find.text('Chemical Leak in Warehouse'), findsOneWidget);
    });

    testWidgets('6. Role-based navigation: VOLUNTEER gets volunteer dashboard, CITIZEN gets citizen home', (tester) async {
      final fakeStorage = FakeStorageService();

      final mockVolunteerClient = MockClient((request) async {
        if (request.url.path.contains('/auth/me')) {
          return http.Response(
            jsonEncode({
              'id': 'vol-1',
              'full_name': 'Volunteer Alex',
              'phone_number': '+919111111111',
              'role': 'VOLUNTEER',
              'is_active': true,
              'created_at': '2026-09-30T10:00:00.000Z',
              'updated_at': '2026-09-30T10:00:00.000Z',
            }),
            200,
            headers: {'content-type': 'application/json'},
          );
        }
        if (request.url.path.contains('/incidents') &&
            request.url.queryParameters['status'] == 'PENDING') {
          return http.Response('[]', 200, headers: {'content-type': 'application/json'});
        }
        return http.Response('{}', 200);
      });

      final volunteerApiClient =
          ApiClient(client: mockVolunteerClient, storageService: fakeStorage);
      final volunteerAuth = AuthService(
        apiClient: volunteerApiClient,
        storageService: fakeStorage,
      );
      final volunteerIncidentService =
          IncidentService(apiClient: volunteerApiClient);

      // Mount HomeScreen for VOLUNTEER
      await tester.pumpWidget(
        MaterialApp(
          home: HomeScreen(
            authService: volunteerAuth,
            incidentService: volunteerIncidentService,
          ),
        ),
      );
      await tester.pumpAndSettle();

      // Must show Volunteer Dashboard, NOT Citizen SOS
      expect(find.text('SWAYAM Volunteer'), findsOneWidget);
      expect(find.text('VOLUNTEER'), findsOneWidget);
      expect(find.text('Pending Emergency Incidents'), findsOneWidget);
      expect(find.text('EMERGENCY SOS'), findsNothing);
      expect(find.text('TRIGGER SOS'), findsNothing);
    });

    testWidgets('7. Role-based navigation: CITIZEN role displays citizen dashboard', (tester) async {
      final fakeStorage = FakeStorageService();

      final mockCitizenClient = MockClient((request) async {
        if (request.url.path.contains('/auth/me')) {
          return http.Response(
            jsonEncode({
              'id': 'cit-1',
              'full_name': 'Citizen Chris',
              'phone_number': '+919222222222',
              'role': 'CITIZEN',
              'is_active': true,
              'created_at': '2026-09-30T10:00:00.000Z',
              'updated_at': '2026-09-30T10:00:00.000Z',
            }),
            200,
            headers: {'content-type': 'application/json'},
          );
        }
        return http.Response('{}', 200);
      });

      final citizenApiClient =
          ApiClient(client: mockCitizenClient, storageService: fakeStorage);
      final citizenAuth = AuthService(
        apiClient: citizenApiClient,
        storageService: fakeStorage,
      );
      final citizenIncidentService =
          IncidentService(apiClient: citizenApiClient);

      await tester.pumpWidget(
        MaterialApp(
          home: HomeScreen(
            authService: citizenAuth,
            incidentService: citizenIncidentService,
          ),
        ),
      );
      await tester.pumpAndSettle();

      // Must show Citizen Dashboard
      expect(find.text('SWAYAM'), findsOneWidget);
      expect(find.text('EMERGENCY SOS'), findsOneWidget);
      expect(find.text('TRIGGER SOS'), findsOneWidget);
      expect(find.text('Emergency Services & Tools'), findsOneWidget);
      expect(find.text('SWAYAM Volunteer'), findsNothing);
    });

    testWidgets('8. Role-based navigation: ADMIN preserves existing citizen home behavior', (tester) async {
      final fakeStorage = FakeStorageService();

      final mockAdminClient = MockClient((request) async {
        if (request.url.path.contains('/auth/me')) {
          return http.Response(
            jsonEncode({
              'id': 'adm-1',
              'full_name': 'Admin Priya',
              'phone_number': '+919333333333',
              'role': 'ADMIN',
              'is_active': true,
              'created_at': '2026-09-30T10:00:00.000Z',
              'updated_at': '2026-09-30T10:00:00.000Z',
            }),
            200,
            headers: {'content-type': 'application/json'},
          );
        }
        return http.Response('{}', 200);
      });

      final adminApiClient =
          ApiClient(client: mockAdminClient, storageService: fakeStorage);
      final adminAuth = AuthService(
        apiClient: adminApiClient,
        storageService: fakeStorage,
      );
      final adminIncidentService =
          IncidentService(apiClient: adminApiClient);

      await tester.pumpWidget(
        MaterialApp(
          home: HomeScreen(
            authService: adminAuth,
            incidentService: adminIncidentService,
          ),
        ),
      );
      await tester.pumpAndSettle();

      // ADMIN preserves existing citizen behavior
      expect(find.text('SWAYAM'), findsOneWidget);
      expect(find.text('EMERGENCY SOS'), findsOneWidget);
      expect(find.text('TRIGGER SOS'), findsOneWidget);
      expect(find.text('SWAYAM Volunteer'), findsNothing);
    });

    testWidgets('9. Volunteer can navigate to Emergency SOS via Drawer', (tester) async {
      final fakeStorage = FakeStorageService();
      final mockClient = MockClient((request) async {
        if (request.url.path.contains('/incidents')) {
          return http.Response('[]', 200, headers: {'content-type': 'application/json'});
        }
        return http.Response('{}', 200);
      });
      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final incidentService = IncidentService(apiClient: apiClient);
      final authService = AuthService(apiClient: apiClient, storageService: fakeStorage);

      bool sosScreenOpened = false;

      await tester.pumpWidget(
        MaterialApp(
          home: VolunteerDashboardScreen(
            currentUser: testVolunteerUser,
            authService: authService,
            incidentService: incidentService,
          ),
          routes: {
            '/sos': (context) {
              sosScreenOpened = true;
              return const Scaffold(
                body: Center(child: Text('Emergency SOS Screen Mock')),
              );
            },
          },
        ),
      );
      await tester.pumpAndSettle();

      // Open drawer
      await tester.tap(find.byTooltip('Open navigation menu'));
      await tester.pumpAndSettle();

      // Verify drawer header and emergency tools are visible
      expect(find.text('Emergency Tools & Citizen Services'), findsOneWidget);
      expect(find.byKey(const Key('volunteer_sos_nav_button')), findsOneWidget);

      // Tap SOS in drawer
      await tester.tap(find.byKey(const Key('volunteer_sos_nav_button')));
      await tester.pumpAndSettle();

      expect(sosScreenOpened, isTrue);
      expect(find.text('Emergency SOS Screen Mock'), findsOneWidget);
    });

    testWidgets('10. Volunteer can navigate to Emergency SOS via AppBar action button', (tester) async {
      final fakeStorage = FakeStorageService();
      final mockClient = MockClient((request) async {
        if (request.url.path.contains('/incidents')) {
          return http.Response('[]', 200, headers: {'content-type': 'application/json'});
        }
        return http.Response('{}', 200);
      });
      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final incidentService = IncidentService(apiClient: apiClient);
      final authService = AuthService(apiClient: apiClient, storageService: fakeStorage);

      bool sosScreenOpened = false;

      await tester.pumpWidget(
        MaterialApp(
          home: VolunteerDashboardScreen(
            currentUser: testVolunteerUser,
            authService: authService,
            incidentService: incidentService,
          ),
          routes: {
            '/sos': (context) {
              sosScreenOpened = true;
              return const Scaffold(
                body: Center(child: Text('Emergency SOS Screen Mock')),
              );
            },
          },
        ),
      );
      await tester.pumpAndSettle();

      // Tap AppBar SOS button
      expect(find.byKey(const Key('volunteer_sos_appbar_button')), findsOneWidget);
      await tester.tap(find.byKey(const Key('volunteer_sos_appbar_button')));
      await tester.pumpAndSettle();

      expect(sosScreenOpened, isTrue);
      expect(find.text('Emergency SOS Screen Mock'), findsOneWidget);
    });

    testWidgets('11. Volunteer can navigate to Report Incident via Drawer', (tester) async {
      final fakeStorage = FakeStorageService();
      final mockClient = MockClient((request) async {
        if (request.url.path.contains('/incidents')) {
          return http.Response('[]', 200, headers: {'content-type': 'application/json'});
        }
        return http.Response('{}', 200);
      });
      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final incidentService = IncidentService(apiClient: apiClient);
      final authService = AuthService(apiClient: apiClient, storageService: fakeStorage);

      bool reportScreenOpened = false;

      await tester.pumpWidget(
        MaterialApp(
          home: VolunteerDashboardScreen(
            currentUser: testVolunteerUser,
            authService: authService,
            incidentService: incidentService,
          ),
          routes: {
            '/report-incident': (context) {
              reportScreenOpened = true;
              return const Scaffold(
                body: Center(child: Text('Report Incident Screen Mock')),
              );
            },
          },
        ),
      );
      await tester.pumpAndSettle();

      // Open drawer
      await tester.tap(find.byTooltip('Open navigation menu'));
      await tester.pumpAndSettle();

      // Tap Report Incident in drawer
      expect(find.byKey(const Key('volunteer_report_incident_nav_button')), findsOneWidget);
      await tester.tap(find.byKey(const Key('volunteer_report_incident_nav_button')));
      await tester.pumpAndSettle();

      expect(reportScreenOpened, isTrue);
      expect(find.text('Report Incident Screen Mock'), findsOneWidget);
    });

    testWidgets('12. Volunteer can navigate to Incident History via Drawer', (tester) async {
      final fakeStorage = FakeStorageService();
      final mockClient = MockClient((request) async {
        if (request.url.path.contains('/incidents')) {
          return http.Response('[]', 200, headers: {'content-type': 'application/json'});
        }
        return http.Response('{}', 200);
      });
      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final incidentService = IncidentService(apiClient: apiClient);
      final authService = AuthService(apiClient: apiClient, storageService: fakeStorage);

      bool historyScreenOpened = false;

      await tester.pumpWidget(
        MaterialApp(
          home: VolunteerDashboardScreen(
            currentUser: testVolunteerUser,
            authService: authService,
            incidentService: incidentService,
          ),
          routes: {
            '/incident-history': (context) {
              historyScreenOpened = true;
              return const Scaffold(
                body: Center(child: Text('Incident History Screen Mock')),
              );
            },
          },
        ),
      );
      await tester.pumpAndSettle();

      // Open drawer
      await tester.tap(find.byTooltip('Open navigation menu'));
      await tester.pumpAndSettle();

      // Tap Incident History in drawer
      expect(find.byKey(const Key('volunteer_incident_history_nav_button')), findsOneWidget);
      await tester.tap(find.byKey(const Key('volunteer_incident_history_nav_button')));
      await tester.pumpAndSettle();

      expect(historyScreenOpened, isTrue);
      expect(find.text('Incident History Screen Mock'), findsOneWidget);
    });

    testWidgets('13. Volunteer can navigate to Emergency Contacts via Drawer', (tester) async {
      final fakeStorage = FakeStorageService();
      final mockClient = MockClient((request) async {
        if (request.url.path.contains('/incidents')) {
          return http.Response('[]', 200, headers: {'content-type': 'application/json'});
        }
        return http.Response('{}', 200);
      });
      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final incidentService = IncidentService(apiClient: apiClient);
      final authService = AuthService(apiClient: apiClient, storageService: fakeStorage);

      bool contactsScreenOpened = false;

      await tester.pumpWidget(
        MaterialApp(
          home: VolunteerDashboardScreen(
            currentUser: testVolunteerUser,
            authService: authService,
            incidentService: incidentService,
          ),
          routes: {
            '/contacts': (context) {
              contactsScreenOpened = true;
              return const Scaffold(
                body: Center(child: Text('Emergency Contacts Screen Mock')),
              );
            },
          },
        ),
      );
      await tester.pumpAndSettle();

      // Open drawer
      await tester.tap(find.byTooltip('Open navigation menu'));
      await tester.pumpAndSettle();

      // Tap Contacts in drawer
      expect(find.byKey(const Key('volunteer_contacts_nav_button')), findsOneWidget);
      await tester.tap(find.byKey(const Key('volunteer_contacts_nav_button')));
      await tester.pumpAndSettle();

      expect(contactsScreenOpened, isTrue);
      expect(find.text('Emergency Contacts Screen Mock'), findsOneWidget);
    });

    testWidgets('14. Volunteer can navigate to Profile via Drawer and AppBar', (tester) async {
      final fakeStorage = FakeStorageService();
      final mockClient = MockClient((request) async {
        if (request.url.path.contains('/incidents')) {
          return http.Response('[]', 200, headers: {'content-type': 'application/json'});
        }
        return http.Response('{}', 200);
      });
      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final incidentService = IncidentService(apiClient: apiClient);
      final authService = AuthService(apiClient: apiClient, storageService: fakeStorage);

      int profileOpenCount = 0;

      await tester.pumpWidget(
        MaterialApp(
          home: VolunteerDashboardScreen(
            currentUser: testVolunteerUser,
            authService: authService,
            incidentService: incidentService,
          ),
          routes: {
            '/profile': (context) {
              profileOpenCount++;
              return Scaffold(
                appBar: AppBar(
                  leading: BackButton(onPressed: () => Navigator.pop(context)),
                  title: const Text('Profile Mock'),
                ),
                body: Text('Profile opened $profileOpenCount times'),
              );
            },
          },
        ),
      );
      await tester.pumpAndSettle();

      // 1. Navigate via AppBar profile button
      expect(find.byKey(const Key('volunteer_appbar_profile_button')), findsOneWidget);
      await tester.tap(find.byKey(const Key('volunteer_appbar_profile_button')));
      await tester.pumpAndSettle();

      expect(profileOpenCount, 1);
      expect(find.text('Profile Mock'), findsOneWidget);

      // Return to dashboard
      await tester.tap(find.byType(BackButton));
      await tester.pumpAndSettle();

      // 2. Navigate via Drawer profile tile
      await tester.tap(find.byTooltip('Open navigation menu'));
      await tester.pumpAndSettle();

      expect(find.byKey(const Key('volunteer_profile_nav_button')), findsOneWidget);
      await tester.tap(find.byKey(const Key('volunteer_profile_nav_button')));
      await tester.pumpAndSettle();

      expect(profileOpenCount, 2);
    });

    testWidgets('15. Volunteer navigating to /sos reaches actual SosScreen with full trigger flow', (tester) async {
      final fakeStorage = FakeStorageService();
      final mockClient = MockClient((request) async {
        if (request.url.path.contains('/incidents') && request.method == 'POST') {
          return http.Response(
            jsonEncode({
              'id': 'sos-vol-1',
              'title': 'Emergency SOS Broadcast',
              'description': 'SOS triggered by Sarah Volunteer with GPS coordinates',
              'incident_type': 'OTHER',
              'severity': 'CRITICAL',
              'status': 'PENDING',
              'latitude': 21.1702,
              'longitude': 72.8311,
              'address': 'Current Location Coordinates (21.1702, 72.8311)',
              'reporter_id': 'vol-user-1',
              'created_at': '2026-09-30T10:00:00.000Z',
              'updated_at': null,
            }),
            201,
            headers: {'content-type': 'application/json'},
          );
        }
        if (request.url.path.contains('/incidents')) {
          return http.Response('[]', 200, headers: {'content-type': 'application/json'});
        }
        return http.Response('{}', 200);
      });

      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final incidentService = IncidentService(apiClient: apiClient);
      final authService = AuthService(apiClient: apiClient, storageService: fakeStorage);
      final locationService = LocationService(locationProvider: FakeLocationProvider());

      await tester.pumpWidget(
        MaterialApp(
          home: VolunteerDashboardScreen(
            currentUser: testVolunteerUser,
            authService: authService,
            incidentService: incidentService,
          ),
          routes: {
            '/sos': (context) => SosScreen(
              incidentService: incidentService,
              locationService: locationService,
            ),
          },
        ),
      );
      await tester.pumpAndSettle();

      // On volunteer dashboard: Emergency SOS is NOT directly on screen
      expect(find.text('EMERGENCY SOS'), findsNothing);
      expect(find.text('TRIGGER SOS'), findsNothing);

      // Tap AppBar SOS button to navigate to /sos
      await tester.tap(find.byKey(const Key('volunteer_sos_appbar_button')));
      await tester.pumpAndSettle();

      // On SosScreen: EMERGENCY SOS and TRIGGER SOS are rendered
      expect(find.text('Emergency SOS'), findsOneWidget);
      expect(find.text('EMERGENCY SOS'), findsOneWidget);
      expect(find.text('TRIGGER SOS'), findsOneWidget);

      // Tap TRIGGER SOS button -> shows confirmation dialog
      await tester.tap(find.byKey(const Key('sos_trigger_button')));
      await tester.pumpAndSettle();

      expect(find.text('Trigger Emergency SOS?'), findsOneWidget);

      // Confirm SOS
      await tester.tap(find.text('Confirm SOS'));
      await tester.pumpAndSettle();

      // Verify success dialog
      expect(find.text('SOS Alert Submitted'), findsOneWidget);
      expect(find.text('Incident ID: sos-vol-1'), findsOneWidget);

      // Dismiss dialog
      await tester.tap(find.text('OK'));
      await tester.pumpAndSettle();
    });
  });
}


