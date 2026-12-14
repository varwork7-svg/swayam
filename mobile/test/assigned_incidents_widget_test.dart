import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:mobile/core/network/api_client.dart';
import 'package:mobile/core/storage/storage_service.dart';
import 'package:mobile/models/user.dart';
import 'package:mobile/screens/incidents/incident_details_screen.dart';
import 'package:mobile/screens/volunteer/assigned_incidents_screen.dart';
import 'package:mobile/screens/volunteer/volunteer_dashboard_screen.dart';
import 'package:mobile/services/auth_service.dart';
import 'package:mobile/services/incident_service.dart';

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

void main() {
  group('Phase 9.5E My Assigned Incidents Widget Tests', () {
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

    Map<String, dynamic> makeIncidentMap({
      required String id,
      required String title,
      required String status,
      String severity = 'HIGH',
      String incidentType = 'ROAD_ACCIDENT',
      String? address = 'Main Street, Block A',
      String? description = 'Vehicle collision needing assistance',
    }) {
      return {
        'id': id,
        'title': title,
        'description': description,
        'incident_type': incidentType,
        'severity': severity,
        'status': status,
        'latitude': 12.9716,
        'longitude': 77.5946,
        'address': address,
        'reporter_id': 'user-cit-10',
        'created_at': '2026-09-30T10:00:00.000Z',
        'updated_at': '2026-09-30T10:00:00.000Z',
      };
    }

    testWidgets(
      '1, 2 & 3. Assigned-incidents screen calls getMyAssignedIncidents and renders title, type, severity, status, and location',
      (tester) async {
        final fakeStorage = FakeStorageService();
        bool calledAssignedMe = false;

        final assignedIncidentsJson = [
          makeIncidentMap(
            id: 'inc-assign-1',
            title: 'Bridge Structural Alert',
            status: 'ASSIGNED',
            severity: 'CRITICAL',
            incidentType: 'BUILDING_COLLAPSE',
            address: 'North River Bridge, Sector 4',
            description: 'Large cracks noticed on pier support',
          ),
          makeIncidentMap(
            id: 'inc-assign-2',
            title: 'Medical Evacuation',
            status: 'IN_PROGRESS',
            severity: 'HIGH',
            incidentType: 'MEDICAL_EMERGENCY',
            address: 'Community Center, Ward 2',
            description: 'Elderly citizen needing immediate evacuation',
          ),
          makeIncidentMap(
            id: 'inc-assign-3',
            title: 'Submerged Underpass',
            status: 'RESOLVED',
            severity: 'MEDIUM',
            incidentType: 'FLOOD',
            address: 'Metro Station Underpass',
            description: 'Water drained and road cleared',
          ),
        ];

        final mockClient = MockClient((request) async {
          if (request.url.path.contains('/incidents/assigned/me') &&
              request.method == 'GET') {
            calledAssignedMe = true;
            return http.Response(
              jsonEncode(assignedIncidentsJson),
              200,
              headers: {'content-type': 'application/json'},
            );
          }
          return http.Response('{}', 200);
        });

        final apiClient = ApiClient(
          client: mockClient,
          storageService: fakeStorage,
        );
        final incidentService = IncidentService(apiClient: apiClient);

        await tester.pumpWidget(
          MaterialApp(
            home: AssignedIncidentsScreen(incidentService: incidentService),
          ),
        );

        await tester.pumpAndSettle();

        // 1. Backend endpoint was called
        expect(calledAssignedMe, isTrue);

        // 2. Incident titles are displayed
        expect(find.text('Bridge Structural Alert'), findsOneWidget);
        expect(find.text('Medical Evacuation'), findsOneWidget);
        expect(find.text('Submerged Underpass'), findsOneWidget);

        // 3. Types, Severities, Statuses, and Locations are rendered
        expect(find.text('Building Collapse'), findsOneWidget);
        expect(find.text('Medical Emergency'), findsOneWidget);
        expect(find.text('Flood'), findsOneWidget);

        expect(find.text('Critical'), findsOneWidget);
        expect(find.text('High'), findsOneWidget);
        expect(find.text('Medium'), findsOneWidget);

        expect(find.text('Assigned'), findsOneWidget);
        expect(find.text('In Progress'), findsOneWidget);
        expect(find.text('Resolved'), findsOneWidget);

        expect(find.text('North River Bridge, Sector 4'), findsOneWidget);
        expect(find.text('Community Center, Ward 2'), findsOneWidget);
        expect(find.text('Metro Station Underpass'), findsOneWidget);

        // Descriptions snippets are displayed
        expect(
          find.text('Large cracks noticed on pier support'),
          findsOneWidget,
        );
      },
    );

    testWidgets(
      '4 & 5. Empty response displays assigned-incidents empty state and is not treated as an error',
      (tester) async {
        final fakeStorage = FakeStorageService();

        final mockClient = MockClient((request) async {
          if (request.url.path.contains('/incidents/assigned/me')) {
            return http.Response(
              '[]',
              200,
              headers: {'content-type': 'application/json'},
            );
          }
          return http.Response('{}', 200);
        });

        final apiClient = ApiClient(
          client: mockClient,
          storageService: fakeStorage,
        );
        final incidentService = IncidentService(apiClient: apiClient);

        await tester.pumpWidget(
          MaterialApp(
            home: AssignedIncidentsScreen(incidentService: incidentService),
          ),
        );

        await tester.pumpAndSettle();

        // Empty state is rendered
        expect(find.text('No Assigned Incidents'), findsOneWidget);
        expect(
          find.text(
            'You currently have no incidents assigned to you.\nAccept a pending incident from the dashboard to begin response.',
          ),
          findsOneWidget,
        );
        expect(
          find.byKey(const Key('refresh_empty_assigned_button')),
          findsOneWidget,
        );

        // Not treated as an error
        expect(find.text('Unable to Load Assigned Incidents'), findsNothing);
        expect(
          find.byKey(const Key('retry_assigned_incidents_button')),
          findsNothing,
        );
      },
    );

    testWidgets(
      '6, 7 & 8. Loading state, API failure error state, and Retry trigger',
      (tester) async {
        final fakeStorage = FakeStorageService();
        int requestCount = 0;
        final completer = Completer<http.Response>();

        final mockClient = MockClient((request) async {
          if (request.url.path.contains('/incidents/assigned/me')) {
            requestCount++;
            if (requestCount == 1) {
              // Delay first request to inspect loading state
              return completer.future;
            } else if (requestCount == 2) {
              // Second request returns error
              return http.Response(
                jsonEncode({'detail': 'Service unavailable'}),
                503,
                headers: {'content-type': 'application/json'},
              );
            } else {
              // Third request (after retry) succeeds
              return http.Response(
                jsonEncode([
                  makeIncidentMap(
                    id: 'inc-assign-retry',
                    title: 'Recovered Incident',
                    status: 'ASSIGNED',
                  ),
                ]),
                200,
                headers: {'content-type': 'application/json'},
              );
            }
          }
          return http.Response('{}', 200);
        });

        final apiClient = ApiClient(
          client: mockClient,
          storageService: fakeStorage,
        );
        final incidentService = IncidentService(apiClient: apiClient);

        await tester.pumpWidget(
          MaterialApp(
            home: AssignedIncidentsScreen(incidentService: incidentService),
          ),
        );

        // 6. Loading state is displayed initially
        expect(
          find.byKey(const Key('assigned_loading_indicator')),
          findsOneWidget,
        );
        expect(find.text('Fetching assigned incidents...'), findsOneWidget);

        // Complete request 1 with error
        completer.complete(
          http.Response(
            jsonEncode({'detail': 'Network connection dropped'}),
            500,
            headers: {'content-type': 'application/json'},
          ),
        );
        await tester.pumpAndSettle();

        // 7. Error state displayed
        expect(find.text('Unable to Load Assigned Incidents'), findsOneWidget);
        expect(find.text('Network connection dropped'), findsOneWidget);
        expect(
          find.byKey(const Key('retry_assigned_incidents_button')),
          findsOneWidget,
        );

        // 8. Tapping Retry triggers request 2 (which gives 503)
        await tester.tap(
          find.byKey(const Key('retry_assigned_incidents_button')),
        );
        await tester.pumpAndSettle();

        expect(find.text('Service unavailable'), findsOneWidget);

        // Tapping Retry again triggers request 3 (which succeeds)
        await tester.tap(
          find.byKey(const Key('retry_assigned_incidents_button')),
        );
        await tester.pumpAndSettle();

        expect(find.text('Recovered Incident'), findsOneWidget);
        expect(find.text('Assigned'), findsOneWidget);
        expect(
          find.byKey(const Key('retry_assigned_incidents_button')),
          findsNothing,
        );
      },
    );

    testWidgets(
      '9 & 10. Tapping an assigned incident opens existing IncidentDetailsScreen with correct argument',
      (tester) async {
        final fakeStorage = FakeStorageService();
        String? passedIncidentId;

        final mockClient = MockClient((request) async {
          if (request.url.path.contains('/incidents/assigned/me')) {
            return http.Response(
              jsonEncode([
                makeIncidentMap(
                  id: 'inc-nav-1',
                  title: 'Warehouse Fire Alert',
                  status: 'ASSIGNED',
                ),
              ]),
              200,
              headers: {'content-type': 'application/json'},
            );
          }
          if (request.url.path.contains('/media')) {
            return http.Response(
              '[]',
              200,
              headers: {'content-type': 'application/json'},
            );
          }
          if (request.url.path.contains('/incidents/inc-nav-1')) {
            return http.Response(
              jsonEncode(
                makeIncidentMap(
                  id: 'inc-nav-1',
                  title: 'Warehouse Fire Alert',
                  status: 'ASSIGNED',
                ),
              ),
              200,
              headers: {'content-type': 'application/json'},
            );
          }
          return http.Response('{}', 200);
        });

        final apiClient = ApiClient(
          client: mockClient,
          storageService: fakeStorage,
        );
        final incidentService = IncidentService(apiClient: apiClient);

        await tester.pumpWidget(
          MaterialApp(
            home: AssignedIncidentsScreen(incidentService: incidentService),
            routes: {
              '/incident-details': (context) {
                passedIncidentId =
                    ModalRoute.of(context)?.settings.arguments as String?;
                return IncidentDetailsScreen(
                  incidentId: passedIncidentId,
                  incidentService: incidentService,
                );
              },
            },
          ),
        );

        await tester.pumpAndSettle();

        expect(find.text('Warehouse Fire Alert'), findsOneWidget);

        // Tap on the incident card
        await tester.tap(
          find.byKey(const Key('assigned_incident_card_inc-nav-1')),
        );
        await tester.pumpAndSettle();

        // Navigated to existing IncidentDetailsScreen with correct ID
        expect(passedIncidentId, 'inc-nav-1');
        expect(find.text('Incident Details'), findsOneWidget);
        expect(
          find.byKey(const Key('start_response_button')),
          findsOneWidget,
        ); // ASSIGNED lifecycle button
      },
    );

    testWidgets(
      '11, 12, 13 & 14. Returning from details refreshes assigned list, ASSIGNED transitions to IN_PROGRESS, then RESOLVED',
      (tester) async {
        final fakeStorage = FakeStorageService();
        String currentStatus = 'ASSIGNED';

        final mockClient = MockClient((request) async {
          if (request.url.path.contains('/incidents/assigned/me') &&
              request.method == 'GET') {
            return http.Response(
              jsonEncode([
                makeIncidentMap(
                  id: 'inc-cycle-1',
                  title: 'Gas Leak in Residential Area',
                  status: currentStatus,
                ),
              ]),
              200,
              headers: {'content-type': 'application/json'},
            );
          }
          if (request.url.path.contains('/status') &&
              request.method == 'PATCH') {
            final body = jsonDecode(request.body) as Map<String, dynamic>;
            currentStatus = body['status'] as String;
            return http.Response(
              jsonEncode(
                makeIncidentMap(
                  id: 'inc-cycle-1',
                  title: 'Gas Leak in Residential Area',
                  status: currentStatus,
                ),
              ),
              200,
              headers: {'content-type': 'application/json'},
            );
          }
          if (request.url.path.contains('/media')) {
            return http.Response(
              '[]',
              200,
              headers: {'content-type': 'application/json'},
            );
          }
          if (request.url.path.contains('/incidents/inc-cycle-1')) {
            return http.Response(
              jsonEncode(
                makeIncidentMap(
                  id: 'inc-cycle-1',
                  title: 'Gas Leak in Residential Area',
                  status: currentStatus,
                ),
              ),
              200,
              headers: {'content-type': 'application/json'},
            );
          }
          return http.Response('{}', 200);
        });

        final apiClient = ApiClient(
          client: mockClient,
          storageService: fakeStorage,
        );
        final incidentService = IncidentService(apiClient: apiClient);

        await tester.pumpWidget(
          MaterialApp(
            home: AssignedIncidentsScreen(incidentService: incidentService),
            routes: {
              '/incident-details': (context) {
                final id =
                    ModalRoute.of(context)?.settings.arguments as String?;
                return IncidentDetailsScreen(
                  incidentId: id,
                  incidentService: incidentService,
                );
              },
            },
          ),
        );

        await tester.pumpAndSettle();

        // 1. Initially ASSIGNED
        expect(find.text('Gas Leak in Residential Area'), findsOneWidget);
        expect(find.text('Assigned'), findsOneWidget);

        // 2. Open details screen
        await tester.tap(
          find.byKey(const Key('assigned_incident_card_inc-cycle-1')),
        );
        await tester.pumpAndSettle();

        // 3. Tap Start Response
        expect(find.byKey(const Key('start_response_button')), findsOneWidget);
        await tester.tap(find.byKey(const Key('start_response_button')));
        await tester.pumpAndSettle();

        expect(
          find.text('Response started. Incident is now in progress.'),
          findsOneWidget,
        );

        // 4. Return to Assigned Incidents via Back button
        await tester.tap(find.byType(BackButton));
        await tester.pumpAndSettle();

        // 11 & 12. List auto-refreshed: status is now IN_PROGRESS
        expect(find.text('My Assigned Incidents'), findsOneWidget);
        expect(find.text('Gas Leak in Residential Area'), findsOneWidget);
        expect(find.text('In Progress'), findsOneWidget);
        expect(find.text('Assigned'), findsNothing);

        // Dismiss previous response snackbar before reopening details
        await tester.pump(const Duration(seconds: 4));
        await tester.pumpAndSettle();

        // 5. Open details screen again
        await tester.tap(
          find.byKey(const Key('assigned_incident_card_inc-cycle-1')),
        );
        await tester.pumpAndSettle();

        // 6. Tap Resolve Incident and confirm dialog
        expect(
          find.byKey(const Key('resolve_incident_button')),
          findsOneWidget,
        );
        await tester.tap(find.byKey(const Key('resolve_incident_button')));
        await tester.pumpAndSettle();

        // Confirm dialog
        expect(find.text('Resolve Incident?'), findsOneWidget);
        await tester.tap(find.text('Resolve'));
        await tester.pumpAndSettle();

        expect(find.text('Incident resolved successfully.'), findsOneWidget);

        // 7. Return to Assigned Incidents via Back button
        await tester.tap(find.byType(BackButton));
        await tester.pumpAndSettle();

        // 13 & 14. List auto-refreshed: status is now RESOLVED and displayed accurately
        expect(find.text('My Assigned Incidents'), findsOneWidget);
        expect(find.text('Gas Leak in Residential Area'), findsOneWidget);
        expect(find.text('Resolved'), findsOneWidget);
        expect(find.text('In Progress'), findsNothing);
      },
    );

    testWidgets(
      '15. Volunteer dashboard includes My Assigned Incidents card and button, and navigates correctly',
      (tester) async {
        final fakeStorage = FakeStorageService();

        final mockClient = MockClient((request) async {
          if (request.url.path.contains('/incidents') &&
              request.url.queryParameters['status'] == 'PENDING') {
            return http.Response(
              jsonEncode([
                makeIncidentMap(
                  id: 'inc-pend-1',
                  title: 'Pending Flash Flood',
                  status: 'PENDING',
                ),
              ]),
              200,
              headers: {'content-type': 'application/json'},
            );
          }
          if (request.url.path.contains('/incidents/assigned/me')) {
            return http.Response(
              jsonEncode([
                makeIncidentMap(
                  id: 'inc-ass-10',
                  title: 'Active Rescue Operation',
                  status: 'ASSIGNED',
                ),
              ]),
              200,
              headers: {'content-type': 'application/json'},
            );
          }
          return http.Response('{}', 200);
        });

        final apiClient = ApiClient(
          client: mockClient,
          storageService: fakeStorage,
        );
        final incidentService = IncidentService(apiClient: apiClient);
        final authService = AuthService(
          apiClient: apiClient,
          storageService: fakeStorage,
        );

        await tester.pumpWidget(
          MaterialApp(
            home: VolunteerDashboardScreen(
              currentUser: testVolunteerUser,
              authService: authService,
              incidentService: incidentService,
            ),
            routes: {
              '/assigned-incidents': (context) =>
                  AssignedIncidentsScreen(incidentService: incidentService),
            },
          ),
        );

        await tester.pumpAndSettle();

        // Pending incidents section intact
        expect(find.text('Pending Emergency Incidents'), findsOneWidget);
        expect(find.text('Pending Flash Flood'), findsOneWidget);

        // My Assigned Incidents navigation card and button exist
        expect(find.text('My Assigned Incidents'), findsWidgets);
        expect(
          find.byKey(const Key('my_assigned_incidents_card')),
          findsOneWidget,
        );
        expect(
          find.byKey(const Key('my_assigned_incidents_button')),
          findsOneWidget,
        );
        expect(
          find.byKey(const Key('assigned_incidents_nav_button')),
          findsOneWidget,
        );

        // Tap the My Assigned Incidents button
        await tester.tap(find.byKey(const Key('my_assigned_incidents_button')));
        await tester.pumpAndSettle();

        // Assigned incidents screen opened
        expect(find.text('Active Rescue Operation'), findsOneWidget);
        expect(find.text('Assigned'), findsOneWidget);

        // Return to dashboard
        await tester.tap(find.byType(BackButton));
        await tester.pumpAndSettle();

        expect(find.text('SWAYAM Volunteer'), findsOneWidget);
        expect(find.text('Pending Flash Flood'), findsOneWidget);
      },
    );
  });
}
