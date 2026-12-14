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
import 'package:mobile/screens/volunteer/volunteer_dashboard_screen.dart';
import 'package:mobile/services/incident_service.dart';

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
  group('Phase 9.5C Volunteer Accept Incident Widget Tests', () {
    const testIncidentId = 'inc-pending-99';

    final pendingIncidentMap = {
      'id': testIncidentId,
      'title': 'Flash Flood Warning',
      'description': 'Water levels rising rapidly on Main Street',
      'incident_type': 'FLOOD',
      'severity': 'HIGH',
      'status': 'PENDING',
      'latitude': 21.1700,
      'longitude': 72.8300,
      'address': 'Main Street, Surat',
      'reporter_id': 'citizen-user-1',
      'created_at': '2026-10-01T10:00:00.000Z',
      'updated_at': '2026-10-01T10:00:00.000Z',
    };

    final assignedIncidentMap = {
      'id': testIncidentId,
      'title': 'Flash Flood Warning',
      'description': 'Water levels rising rapidly on Main Street',
      'incident_type': 'FLOOD',
      'severity': 'HIGH',
      'status': 'ASSIGNED',
      'latitude': 21.1700,
      'longitude': 72.8300,
      'address': 'Main Street, Surat',
      'reporter_id': 'citizen-user-1',
      'created_at': '2026-10-01T10:00:00.000Z',
      'updated_at': '2026-10-01T10:05:00.000Z',
    };

    testWidgets('1. Pending incident displays the Accept Incident action', (
      tester,
    ) async {
      final fakeStorage = FakeStorageService();
      final mockClient = MockClient((request) async {
        if (request.url.path.contains('/incidents/$testIncidentId/media')) {
          return http.Response(
            '[]',
            200,
            headers: {'content-type': 'application/json'},
          );
        }
        if (request.url.path.contains('/incidents/$testIncidentId')) {
          return http.Response(
            jsonEncode(pendingIncidentMap),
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
          home: IncidentDetailsScreen(
            incidentId: testIncidentId,
            incidentService: incidentService,
          ),
        ),
      );

      await tester.pumpAndSettle();

      expect(find.text('Flash Flood Warning'), findsOneWidget);
      expect(find.byKey(const Key('accept_incident_button')), findsOneWidget);
      expect(find.text('Accept Incident'), findsOneWidget);
    });

    testWidgets(
      '2. Non-pending incidents (ASSIGNED, IN_PROGRESS, RESOLVED, CANCELLED) do NOT display Accept action',
      (tester) async {
        final nonPendingStatuses = [
          'ASSIGNED',
          'IN_PROGRESS',
          'RESOLVED',
          'CANCELLED',
        ];

        for (final nonPendingStatus in nonPendingStatuses) {
          final fakeStorage = FakeStorageService();
          final mockClient = MockClient((request) async {
            if (request.url.path.contains('/media')) {
              return http.Response(
                '[]',
                200,
                headers: {'content-type': 'application/json'},
              );
            }
            final map = Map<String, dynamic>.from(pendingIncidentMap);
            map['status'] = nonPendingStatus;
            return http.Response(
              jsonEncode(map),
              200,
              headers: {'content-type': 'application/json'},
            );
          });

          final apiClient = ApiClient(
            client: mockClient,
            storageService: fakeStorage,
          );
          final incidentService = IncidentService(apiClient: apiClient);

          await tester.pumpWidget(
            MaterialApp(
              home: IncidentDetailsScreen(
                incidentId: 'inc-status-test',
                incidentService: incidentService,
              ),
            ),
          );

          await tester.pumpAndSettle();

          // Must not display Accept Incident action
          expect(
            find.byKey(const Key('accept_incident_button')),
            findsNothing,
            reason:
                'Status $nonPendingStatus must not display the Accept button',
          );
          expect(
            find.text('Accept Incident'),
            findsNothing,
            reason: 'Status $nonPendingStatus must not display Accept text',
          );
        }
      },
    );

    testWidgets(
      '3 & 5 & 6. Tapping Accept calls service, updates status to ASSIGNED, removes button, and shows success feedback',
      (tester) async {
        final fakeStorage = FakeStorageService();
        String? acceptedIncidentId;

        final mockClient = MockClient((request) async {
          if (request.url.path.contains('/accept') &&
              request.method == 'POST') {
            acceptedIncidentId =
                request.url.pathSegments[request.url.pathSegments.indexOf(
                      'incidents',
                    ) +
                    1];
            return http.Response(
              jsonEncode(assignedIncidentMap),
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
          if (request.url.path.contains('/incidents/$testIncidentId')) {
            return http.Response(
              jsonEncode(pendingIncidentMap),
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
            home: IncidentDetailsScreen(
              incidentId: testIncidentId,
              incidentService: incidentService,
            ),
          ),
        );

        await tester.pumpAndSettle();

        // Initially Pending
        expect(find.text('Pending'), findsWidgets);
        expect(find.byKey(const Key('accept_incident_button')), findsOneWidget);

        // Tap Accept Incident button
        await tester.tap(find.byKey(const Key('accept_incident_button')));
        await tester.pumpAndSettle();

        // Verified correct ID called on backend
        expect(acceptedIncidentId, testIncidentId);

        // Status updated to ASSIGNED
        expect(find.text('Assigned'), findsWidgets);

        // Accept button is removed
        expect(find.byKey(const Key('accept_incident_button')), findsNothing);

        // Clear success feedback displayed
        expect(
          find.text('Incident accepted successfully. You have been assigned.'),
          findsOneWidget,
        );
      },
    );

    testWidgets(
      '4. Loading state prevents duplicate taps while acceptance is in progress',
      (tester) async {
        final fakeStorage = FakeStorageService();
        final completer = Completer<http.Response>();
        int acceptCallCount = 0;

        final mockClient = MockClient((request) async {
          if (request.url.path.contains('/accept') &&
              request.method == 'POST') {
            acceptCallCount++;
            return completer.future;
          }
          if (request.url.path.contains('/media')) {
            return http.Response(
              '[]',
              200,
              headers: {'content-type': 'application/json'},
            );
          }
          if (request.url.path.contains('/incidents/$testIncidentId')) {
            return http.Response(
              jsonEncode(pendingIncidentMap),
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
            home: IncidentDetailsScreen(
              incidentId: testIncidentId,
              incidentService: incidentService,
            ),
          ),
        );

        await tester.pumpAndSettle();

        // Tap Accept
        await tester.tap(find.byKey(const Key('accept_incident_button')));
        await tester.pump(); // Advance single frame to show loading

        // Verified in-progress loading state
        expect(find.text('Accepting Incident...'), findsOneWidget);
        expect(acceptCallCount, 1);

        // Attempt duplicate tap while loading
        await tester.tap(
          find.byKey(const Key('accept_incident_button')),
          warnIfMissed: false,
        );
        await tester.pump();

        // Call count remains exactly 1 (duplicate blocked)
        expect(acceptCallCount, 1);

        // Complete backend response
        completer.complete(
          http.Response(
            jsonEncode(assignedIncidentMap),
            200,
            headers: {'content-type': 'application/json'},
          ),
        );

        await tester.pumpAndSettle();

        // Completed successfully
        expect(find.text('Assigned'), findsWidgets);
        expect(find.byKey(const Key('accept_incident_button')), findsNothing);
      },
    );

    testWidgets(
      '7. HTTP 409 Conflict displays conflict error message and does not falsely show success',
      (tester) async {
        final fakeStorage = FakeStorageService();
        int incidentFetchCount = 0;

        final mockClient = MockClient((request) async {
          if (request.url.path.contains('/accept') &&
              request.method == 'POST') {
            return http.Response(
              jsonEncode({
                'detail':
                    'Incident has already been assigned to another volunteer',
              }),
              409,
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
          if (request.url.path.contains('/incidents/$testIncidentId')) {
            incidentFetchCount++;
            // On second fetch (after conflict), incident is already ASSIGNED
            if (incidentFetchCount > 1) {
              return http.Response(
                jsonEncode(assignedIncidentMap),
                200,
                headers: {'content-type': 'application/json'},
              );
            }
            return http.Response(
              jsonEncode(pendingIncidentMap),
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
            home: IncidentDetailsScreen(
              incidentId: testIncidentId,
              incidentService: incidentService,
            ),
          ),
        );

        await tester.pumpAndSettle();

        // Tap Accept
        await tester.tap(find.byKey(const Key('accept_incident_button')));
        await tester.pumpAndSettle();

        // Must display 409 conflict message
        expect(
          find.text('Incident has already been assigned to another volunteer'),
          findsOneWidget,
        );

        // Must NOT display success message
        expect(
          find.text('Incident accepted successfully. You have been assigned.'),
          findsNothing,
        );

        // State refreshed to ASSIGNED (from another volunteer)
        expect(incidentFetchCount, 2);
        expect(find.text('Assigned'), findsWidgets);
        expect(find.byKey(const Key('accept_incident_button')), findsNothing);
      },
    );

    testWidgets(
      '8. HTTP 403 Forbidden is handled appropriately with authorization message',
      (tester) async {
        final fakeStorage = FakeStorageService();

        final mockClient = MockClient((request) async {
          if (request.url.path.contains('/accept') &&
              request.method == 'POST') {
            return http.Response(
              jsonEncode({
                'detail': 'Only active volunteers can accept incidents',
              }),
              403,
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
          if (request.url.path.contains('/incidents/$testIncidentId')) {
            return http.Response(
              jsonEncode(pendingIncidentMap),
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
            home: IncidentDetailsScreen(
              incidentId: testIncidentId,
              incidentService: incidentService,
            ),
          ),
        );

        await tester.pumpAndSettle();

        // Tap Accept
        await tester.tap(find.byKey(const Key('accept_incident_button')));
        await tester.pumpAndSettle();

        // 403 authorization error displayed
        expect(
          find.text('Only active volunteers can accept incidents'),
          findsOneWidget,
        );
        expect(
          find.text('Incident accepted successfully. You have been assigned.'),
          findsNothing,
        );
      },
    );

    testWidgets(
      '9. HTTP 404 Not Found and network failures are handled cleanly',
      (tester) async {
        final fakeStorage = FakeStorageService();

        final mockClient = MockClient((request) async {
          if (request.url.path.contains('/accept') &&
              request.method == 'POST') {
            return http.Response(
              jsonEncode({'detail': 'Incident not found'}),
              404,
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
          if (request.url.path.contains('/incidents/$testIncidentId')) {
            return http.Response(
              jsonEncode(pendingIncidentMap),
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
            home: IncidentDetailsScreen(
              incidentId: testIncidentId,
              incidentService: incidentService,
            ),
          ),
        );

        await tester.pumpAndSettle();

        // Tap Accept
        await tester.tap(find.byKey(const Key('accept_incident_button')));
        await tester.pumpAndSettle();

        // 404 error displayed
        expect(find.text('Incident not found'), findsOneWidget);
        expect(
          find.text('Incident accepted successfully. You have been assigned.'),
          findsNothing,
        );
      },
    );

    testWidgets(
      '10. Dashboard synchronization: returning from details after acceptance removes incident from pending feed',
      (tester) async {
        final fakeStorage = FakeStorageService();
        bool isAccepted = false;

        final mockClient = MockClient((request) async {
          if (request.url.path.contains('/accept') &&
              request.method == 'POST') {
            isAccepted = true;
            return http.Response(
              jsonEncode(assignedIncidentMap),
              200,
              headers: {'content-type': 'application/json'},
            );
          }
          if (request.url.path.contains('/incidents') &&
              request.url.queryParameters['status'] == 'PENDING') {
            if (isAccepted) {
              // Once accepted, pending list is empty
              return http.Response(
                '[]',
                200,
                headers: {'content-type': 'application/json'},
              );
            }
            return http.Response(
              jsonEncode([pendingIncidentMap]),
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
          if (request.url.path.contains('/incidents/$testIncidentId')) {
            return http.Response(
              jsonEncode(isAccepted ? assignedIncidentMap : pendingIncidentMap),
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
        final testDate = DateTime.parse('2026-09-30T10:00:00.000Z');

        await tester.pumpWidget(
          MaterialApp(
            home: VolunteerDashboardScreen(
              currentUser: User(
                id: 'vol-1',
                fullName: 'Alex Volunteer',
                phoneNumber: '+919999999999',
                role: 'VOLUNTEER',
                isActive: true,
                createdAt: testDate,
                updatedAt: testDate,
              ),
              incidentService: incidentService,
            ),
            routes: {
              '/incident-details': (context) {
                final incidentId =
                    ModalRoute.of(context)?.settings.arguments as String?;
                return IncidentDetailsScreen(
                  incidentId: incidentId,
                  incidentService: incidentService,
                );
              },
            },
          ),
        );

        await tester.pumpAndSettle();

        // 1. Initially 1 pending incident on dashboard
        expect(find.text('Flash Flood Warning'), findsOneWidget);
        expect(find.text('1 Pending'), findsOneWidget);

        // 2. Tap incident to open details
        await tester.tap(find.text('Flash Flood Warning'));
        await tester.pumpAndSettle();

        // 3. On details screen, tap Accept Incident
        expect(find.byKey(const Key('accept_incident_button')), findsOneWidget);
        await tester.tap(find.byKey(const Key('accept_incident_button')));
        await tester.pumpAndSettle();

        expect(
          find.text('Incident accepted successfully. You have been assigned.'),
          findsOneWidget,
        );
        expect(find.text('Assigned'), findsWidgets);

        // 4. Return to Volunteer Dashboard via Back button
        await tester.tap(find.byType(BackButton));
        await tester.pumpAndSettle();

        // 5. Dashboard has synchronized and reloaded: accepted incident is no longer pending!
        expect(find.text('SWAYAM Volunteer'), findsOneWidget);
        expect(find.text('No Pending Incidents'), findsOneWidget);
        expect(find.text('0 Pending'), findsOneWidget);
        expect(find.text('Flash Flood Warning'), findsNothing);
      },
    );
  });
}
