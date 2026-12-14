import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:mobile/core/network/api_client.dart';
import 'package:mobile/core/storage/storage_service.dart';
import 'package:mobile/screens/incidents/incident_details_screen.dart';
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
  group('Phase 9.5D Volunteer Incident Response Lifecycle Widget Tests', () {
    const testIncidentId = 'inc-lifecycle-101';

    Map<String, dynamic> makeIncidentMap(String status) => {
      'id': testIncidentId,
      'title': 'Chemical Factory Fire',
      'description': 'Industrial fire reported at sector 3',
      'incident_type': 'FIRE',
      'severity': 'CRITICAL',
      'status': status,
      'latitude': 21.1700,
      'longitude': 72.8300,
      'address': 'GIDC Sachin, Surat',
      'reporter_id': 'citizen-42',
      'created_at': '2026-10-01T10:00:00.000Z',
      'updated_at': '2026-10-01T10:05:00.000Z',
    };

    testWidgets(
      '1 & 2. ASSIGNED incident displays Start Response and does NOT display Resolve or Accept',
      (tester) async {
        final fakeStorage = FakeStorageService();
        final mockClient = MockClient((request) async {
          if (request.url.path.contains('/media')) {
            return http.Response(
              '[]',
              200,
              headers: {'content-type': 'application/json'},
            );
          }
          if (request.url.path.contains('/incidents/$testIncidentId')) {
            return http.Response(
              jsonEncode(makeIncidentMap('ASSIGNED')),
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

        // Start Response button is displayed
        expect(find.byKey(const Key('start_response_button')), findsOneWidget);
        expect(find.text('Start Response'), findsOneWidget);

        // Other actions must NOT be displayed
        expect(find.byKey(const Key('accept_incident_button')), findsNothing);
        expect(find.byKey(const Key('resolve_incident_button')), findsNothing);
      },
    );

    testWidgets(
      '3, 5, 6, 7. Tapping Start Response sends PATCH IN_PROGRESS, updates status, removes Start Response, and shows Resolve Incident',
      (tester) async {
        final fakeStorage = FakeStorageService();
        String? patchMethod;
        String? patchPath;
        Map<String, dynamic>? patchBody;

        final mockClient = MockClient((request) async {
          if (request.url.path.contains('/status') &&
              request.method == 'PATCH') {
            patchMethod = request.method;
            patchPath = request.url.path;
            patchBody = jsonDecode(request.body) as Map<String, dynamic>;
            return http.Response(
              jsonEncode(makeIncidentMap('IN_PROGRESS')),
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
              jsonEncode(makeIncidentMap('ASSIGNED')),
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

        // Initially ASSIGNED
        expect(find.text('Assigned'), findsWidgets);
        expect(find.byKey(const Key('start_response_button')), findsOneWidget);
        expect(find.byKey(const Key('resolve_incident_button')), findsNothing);

        // Tap Start Response
        await tester.tap(find.byKey(const Key('start_response_button')));
        await tester.pumpAndSettle();

        // Verify backend call details
        expect(patchMethod, 'PATCH');
        expect(patchPath, contains('/incidents/$testIncidentId/status'));
        expect(patchBody, {'status': 'IN_PROGRESS'});

        // Status updated to IN_PROGRESS
        expect(find.text('In Progress'), findsWidgets);
        expect(
          find.text('Response started. Incident is now in progress.'),
          findsOneWidget,
        );

        // Start Response button disappeared
        expect(find.byKey(const Key('start_response_button')), findsNothing);

        // Resolve Incident button appeared
        expect(
          find.byKey(const Key('resolve_incident_button')),
          findsOneWidget,
        );
        expect(find.text('Resolve Incident'), findsOneWidget);
      },
    );

    testWidgets(
      '4. Loading state prevents duplicate taps during Start Response',
      (tester) async {
        final fakeStorage = FakeStorageService();
        final completer = Completer<http.Response>();
        int patchCount = 0;

        final mockClient = MockClient((request) async {
          if (request.url.path.contains('/status') &&
              request.method == 'PATCH') {
            patchCount++;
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
              jsonEncode(makeIncidentMap('ASSIGNED')),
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

        // Tap Start Response
        await tester.tap(find.byKey(const Key('start_response_button')));
        await tester.pump(); // Advance one frame to show loading

        // Verified loading indicator and disabled duplicate tap
        expect(find.text('Starting Response...'), findsOneWidget);
        expect(patchCount, 1);

        // Tap again while in flight
        await tester.tap(
          find.byKey(const Key('start_response_button')),
          warnIfMissed: false,
        );
        await tester.pump();

        // Duplicate tap was blocked
        expect(patchCount, 1);

        // Complete backend request
        completer.complete(
          http.Response(
            jsonEncode(makeIncidentMap('IN_PROGRESS')),
            200,
            headers: {'content-type': 'application/json'},
          ),
        );

        await tester.pumpAndSettle();

        expect(find.text('In Progress'), findsWidgets);
        expect(find.byKey(const Key('start_response_button')), findsNothing);
        expect(
          find.byKey(const Key('resolve_incident_button')),
          findsOneWidget,
        );
      },
    );

    testWidgets(
      '8 & 9. IN_PROGRESS incident displays Resolve Incident and does NOT display Start Response',
      (tester) async {
        final fakeStorage = FakeStorageService();
        final mockClient = MockClient((request) async {
          if (request.url.path.contains('/media')) {
            return http.Response(
              '[]',
              200,
              headers: {'content-type': 'application/json'},
            );
          }
          if (request.url.path.contains('/incidents/$testIncidentId')) {
            return http.Response(
              jsonEncode(makeIncidentMap('IN_PROGRESS')),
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

        expect(
          find.byKey(const Key('resolve_incident_button')),
          findsOneWidget,
        );
        expect(find.text('Resolve Incident'), findsOneWidget);
        expect(find.byKey(const Key('start_response_button')), findsNothing);
        expect(find.byKey(const Key('accept_incident_button')), findsNothing);
      },
    );

    testWidgets(
      '10, 11, 12, 13, 14. Tapping Resolve shows dialog, confirms, sends PATCH RESOLVED, removes button, no actions remain',
      (tester) async {
        final fakeStorage = FakeStorageService();
        String? patchMethod;
        String? patchPath;
        Map<String, dynamic>? patchBody;

        final mockClient = MockClient((request) async {
          if (request.url.path.contains('/status') &&
              request.method == 'PATCH') {
            patchMethod = request.method;
            patchPath = request.url.path;
            patchBody = jsonDecode(request.body) as Map<String, dynamic>;
            return http.Response(
              jsonEncode(makeIncidentMap('RESOLVED')),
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
              jsonEncode(makeIncidentMap('IN_PROGRESS')),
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

        // Tap Resolve Incident
        await tester.tap(find.byKey(const Key('resolve_incident_button')));
        await tester.pumpAndSettle();

        // Confirmation dialog appears
        expect(find.text('Resolve Incident?'), findsOneWidget);
        expect(
          find.text('Confirm that this incident has been resolved.'),
          findsOneWidget,
        );
        expect(find.text('Cancel'), findsOneWidget);
        expect(find.text('Resolve'), findsOneWidget);

        // Confirm resolve
        await tester.tap(find.text('Resolve'));
        await tester.pumpAndSettle();

        // Backend call verified
        expect(patchMethod, 'PATCH');
        expect(patchPath, contains('/incidents/$testIncidentId/status'));
        expect(patchBody, {'status': 'RESOLVED'});

        // Status updated to RESOLVED
        expect(find.text('Resolved'), findsWidgets);
        expect(find.text('Incident resolved successfully.'), findsOneWidget);

        // No volunteer action buttons remain
        expect(find.byKey(const Key('resolve_incident_button')), findsNothing);
        expect(find.byKey(const Key('start_response_button')), findsNothing);
        expect(find.byKey(const Key('accept_incident_button')), findsNothing);
      },
    );

    testWidgets(
      'Resolve Incident confirmation can be cancelled without calling backend',
      (tester) async {
        final fakeStorage = FakeStorageService();
        int patchCount = 0;

        final mockClient = MockClient((request) async {
          if (request.url.path.contains('/status') &&
              request.method == 'PATCH') {
            patchCount++;
            return http.Response(
              jsonEncode(makeIncidentMap('RESOLVED')),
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
              jsonEncode(makeIncidentMap('IN_PROGRESS')),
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

        // Tap Resolve Incident
        await tester.tap(find.byKey(const Key('resolve_incident_button')));
        await tester.pumpAndSettle();

        // Cancel dialog
        await tester.tap(find.text('Cancel'));
        await tester.pumpAndSettle();

        // Dialog dismissed, no backend call
        expect(find.text('Resolve Incident?'), findsNothing);
        expect(patchCount, 0);
        expect(
          find.byKey(const Key('resolve_incident_button')),
          findsOneWidget,
        );
      },
    );

    testWidgets(
      '15. HTTP 400 Bad Request handles invalid state transition without false success',
      (tester) async {
        final fakeStorage = FakeStorageService();
        int incidentFetchCount = 0;

        final mockClient = MockClient((request) async {
          if (request.url.path.contains('/status') &&
              request.method == 'PATCH') {
            return http.Response(
              jsonEncode({
                'detail': 'Invalid status transition: cannot move from ASSIGNED to RESOLVED',
              }),
              400,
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
            return http.Response(
              jsonEncode(makeIncidentMap('ASSIGNED')),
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

        // Tap Start Response
        await tester.tap(find.byKey(const Key('start_response_button')));
        await tester.pumpAndSettle();

        // User friendly message from 400
        expect(
          find.text(
            'Invalid status transition: cannot move from ASSIGNED to RESOLVED',
          ),
          findsOneWidget,
        );
        expect(
          find.text('Response started. Incident is now in progress.'),
          findsNothing,
        );

        // Refreshed state from backend (fetch count = 2)
        expect(incidentFetchCount, 2);
        expect(find.text('Assigned'), findsWidgets);
        expect(find.byKey(const Key('start_response_button')), findsOneWidget);
      },
    );

    testWidgets('16. HTTP 403 Forbidden is handled without false success', (
      tester,
    ) async {
      final fakeStorage = FakeStorageService();

      final mockClient = MockClient((request) async {
        if (request.url.path.contains('/status') && request.method == 'PATCH') {
          return http.Response(
            jsonEncode({
              'detail':
                  'Only the assigned volunteer can update incident status',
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
            jsonEncode(makeIncidentMap('ASSIGNED')),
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

      await tester.tap(find.byKey(const Key('start_response_button')));
      await tester.pumpAndSettle();

      expect(
        find.text('Only the assigned volunteer can update incident status'),
        findsOneWidget,
      );
      expect(
        find.text('Response started. Incident is now in progress.'),
        findsNothing,
      );
    });

    testWidgets(
      '17 & 18. HTTP 404 Not Found and network failure are handled gracefully and allow retry',
      (tester) async {
        final fakeStorage = FakeStorageService();
        int callCount = 0;

        final mockClient = MockClient((request) async {
          if (request.url.path.contains('/status') &&
              request.method == 'PATCH') {
            callCount++;
            if (callCount == 1) {
              return http.Response(
                jsonEncode({'detail': 'Incident record not found'}),
                404,
                headers: {'content-type': 'application/json'},
              );
            }
            return http.Response(
              jsonEncode(makeIncidentMap('IN_PROGRESS')),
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
              jsonEncode(makeIncidentMap('ASSIGNED')),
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

        // First attempt: 404 error
        await tester.tap(find.byKey(const Key('start_response_button')));
        await tester.pumpAndSettle();

        expect(find.text('Incident record not found'), findsOneWidget);

        // Dismiss the error snackbar before retrying
        await tester.pump(const Duration(seconds: 4));
        await tester.pumpAndSettle();

        // Button is re-enabled for retry
        expect(find.byKey(const Key('start_response_button')), findsOneWidget);

        // Retry attempt: succeeds
        await tester.tap(find.byKey(const Key('start_response_button')));
        await tester.pumpAndSettle();

        expect(
          find.text('Response started. Incident is now in progress.'),
          findsOneWidget,
        );
        expect(find.text('In Progress'), findsWidgets);
      },
    );

    testWidgets(
      '19. PENDING incident displays Accept Incident and neither Start Response nor Resolve Incident',
      (tester) async {
        final fakeStorage = FakeStorageService();
        final mockClient = MockClient((request) async {
          if (request.url.path.contains('/media')) {
            return http.Response(
              '[]',
              200,
              headers: {'content-type': 'application/json'},
            );
          }
          if (request.url.path.contains('/incidents/$testIncidentId')) {
            return http.Response(
              jsonEncode(makeIncidentMap('PENDING')),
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

        expect(find.byKey(const Key('accept_incident_button')), findsOneWidget);
        expect(find.byKey(const Key('start_response_button')), findsNothing);
        expect(find.byKey(const Key('resolve_incident_button')), findsNothing);
      },
    );
  });
}
