import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:mobile/core/network/api_client.dart';
import 'package:mobile/core/storage/storage_service.dart';
import 'package:mobile/screens/incidents/incident_details_screen.dart';
import 'package:mobile/services/incident_service.dart';
import 'package:mobile/services/map_navigation_service.dart';

class FakeTileProvider extends TileProvider {
  @override
  ImageProvider getImage(TileCoordinates coordinates, TileLayer options) {
    return MemoryImage(TileProvider.transparentImage);
  }
}

class FakeMapNavigationService extends MapNavigationService {
  double? lastNavigatedLat;
  double? lastNavigatedLon;
  int navigateCallCount = 0;
  bool navigateResult;

  FakeMapNavigationService({this.navigateResult = true});

  @override
  Future<bool> navigateToCoordinates(double latitude, double longitude) async {
    navigateCallCount++;
    lastNavigatedLat = latitude;
    lastNavigatedLon = longitude;
    return navigateResult;
  }
}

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
  group('IncidentDetailsScreen Widget Tests', () {
    const testToken = 'valid_bearer_token';

    testWidgets('shows loading state initially', (tester) async {
      final mockClient = MockClient((request) async {
        return http.Response(
          jsonEncode({
            'id': 'inc-load-1',
            'title': 'Test Loading',
            'incident_type': 'OTHER',
            'severity': 'MEDIUM',
            'status': 'PENDING',
            'latitude': 21.0,
            'longitude': 72.0,
            'created_at': '2026-09-27T10:00:00.000Z',
            'updated_at': '2026-09-27T10:00:00.000Z',
          }),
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
          home: IncidentDetailsScreen(
            incidentId: 'inc-load-1',
            incidentService: incidentService,
          ),
        ),
      );

      expect(find.byType(CircularProgressIndicator), findsOneWidget);
      await tester.pumpAndSettle();
    });

    testWidgets('renders complete incident details and text coordinates', (
      tester,
    ) async {
      final mockClient = MockClient((request) async {
        if (request.url.path.endsWith('/media')) {
          return http.Response(
            '[]',
            200,
            headers: {'content-type': 'application/json'},
          );
        }
        return http.Response(
          jsonEncode({
            'id': 'inc-full-100',
            'title': 'Major Fire at Textile Market',
            'description':
                'Dense smoke originating from basement floor warehouse',
            'incident_type': 'FIRE',
            'severity': 'CRITICAL',
            'status': 'IN_PROGRESS',
            'latitude': 21.1950,
            'longitude': 72.8250,
            'address': 'Ring Road, Surat, Gujarat',
            'reporter_id': 'user-101',
            'created_at': '2026-09-27T10:00:00.000Z',
            'updated_at': '2026-09-27T10:30:00.000Z',
          }),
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
          home: IncidentDetailsScreen(
            incidentId: 'inc-full-100',
            incidentService: incidentService,
          ),
        ),
      );

      await tester.pumpAndSettle();

      expect(find.text('Major Fire at Textile Market'), findsOneWidget);
      expect(find.text('Incident ID: inc-full-100'), findsOneWidget);
      expect(find.text('Fire'), findsWidgets);
      expect(find.text('Critical'), findsWidgets);
      expect(find.text('In Progress'), findsWidgets);
      expect(find.text('21.1950, 72.8250'), findsOneWidget);
      expect(find.text('Ring Road, Surat, Gujarat'), findsOneWidget);
      expect(
        find.text('Dense smoke originating from basement floor warehouse'),
        findsOneWidget,
      );
      expect(
        find.text('No media attachments uploaded for this incident.'),
        findsOneWidget,
      );
    });

    testWidgets('renders media with AI success classification', (tester) async {
      final mockClient = MockClient((request) async {
        if (request.url.path.endsWith('/media')) {
          return http.Response(
            jsonEncode([
              {
                'id': 'm-ai-success',
                'incident_id': 'inc-media-1',
                'uploader_id': 'user-101',
                'media_type': 'IMAGE',
                'file_url': '/uploads/incidents/accident.jpg',
                'file_name': 'accident.jpg',
                'file_size': 204800,
                'content_type': 'image/jpeg',
                'ai_predicted_category': 'ROAD_ACCIDENT',
                'ai_confidence': 0.89,
                'ai_status': 'SUCCESS',
                'ai_processed_at': '2026-09-27T10:05:00.000Z',
                'ai_error': null,
                'created_at': '2026-09-27T10:05:00.000Z',
              },
            ]),
            200,
            headers: {'content-type': 'application/json'},
          );
        }
        return http.Response(
          jsonEncode({
            'id': 'inc-media-1',
            'title': 'Traffic Incident',
            'incident_type': 'ROAD_ACCIDENT',
            'severity': 'MEDIUM',
            'status': 'PENDING',
            'latitude': 21.1700,
            'longitude': 72.8300,
            'created_at': '2026-09-27T10:00:00.000Z',
          }),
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
          home: IncidentDetailsScreen(
            incidentId: 'inc-media-1',
            incidentService: incidentService,
          ),
        ),
      );

      await tester.pumpAndSettle();

      expect(find.text('accident.jpg'), findsOneWidget);
      expect(find.text('AI Classification Result'), findsOneWidget);
      expect(find.text('SUCCESS'), findsOneWidget);
      expect(find.text('ROAD_ACCIDENT'), findsOneWidget);
      expect(find.text('89%'), findsOneWidget);
    });

    testWidgets('renders media with AI failure diagnostics without crashing', (
      tester,
    ) async {
      final mockClient = MockClient((request) async {
        if (request.url.path.endsWith('/media')) {
          return http.Response(
            jsonEncode([
              {
                'id': 'm-ai-fail',
                'incident_id': 'inc-media-2',
                'uploader_id': 'user-101',
                'media_type': 'IMAGE',
                'file_url': '/uploads/incidents/blurry.jpg',
                'file_name': 'blurry.jpg',
                'file_size': 102400,
                'content_type': 'image/jpeg',
                'ai_predicted_category': null,
                'ai_confidence': null,
                'ai_status': 'FAILED',
                'ai_processed_at': '2026-09-27T10:10:00.000Z',
                'ai_error': 'Low lighting image resolution too low',
                'created_at': '2026-09-27T10:10:00.000Z',
              },
            ]),
            200,
            headers: {'content-type': 'application/json'},
          );
        }
        return http.Response(
          jsonEncode({
            'id': 'inc-media-2',
            'title': 'Night Hazard',
            'incident_type': 'OTHER',
            'severity': 'LOW',
            'status': 'PENDING',
            'latitude': 21.1700,
            'longitude': 72.8300,
            'created_at': '2026-09-27T10:00:00.000Z',
          }),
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
          home: IncidentDetailsScreen(
            incidentId: 'inc-media-2',
            incidentService: incidentService,
          ),
        ),
      );

      await tester.pumpAndSettle();

      expect(find.text('blurry.jpg'), findsOneWidget);
      expect(find.text('FAILED'), findsOneWidget);
      expect(
        find.text(
          'Image uploaded successfully, but AI classification encountered an error: Low lighting image resolution too low.',
        ),
        findsOneWidget,
      );
    });

    testWidgets('media loading failure does not hide incident details', (
      tester,
    ) async {
      final mockClient = MockClient((request) async {
        if (request.url.path.endsWith('/media')) {
          return http.Response(
            jsonEncode({'detail': 'Failed to retrieve media files'}),
            500,
            headers: {'content-type': 'application/json'},
          );
        }
        return http.Response(
          jsonEncode({
            'id': 'inc-media-fail-test',
            'title': 'Building Collapse Alert',
            'incident_type': 'BUILDING_COLLAPSE',
            'severity': 'CRITICAL',
            'status': 'PENDING',
            'latitude': 21.1600,
            'longitude': 72.8100,
            'created_at': '2026-09-27T10:00:00.000Z',
          }),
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
          home: IncidentDetailsScreen(
            incidentId: 'inc-media-fail-test',
            incidentService: incidentService,
          ),
        ),
      );

      await tester.pumpAndSettle();

      // Incident details still display cleanly
      expect(find.text('Building Collapse Alert'), findsOneWidget);
      expect(find.text('Building Collapse'), findsWidgets);

      // Non-blocking media error banner is displayed
      expect(find.text('Unable to Load Media'), findsOneWidget);
      expect(find.text('Failed to retrieve media files'), findsOneWidget);
      expect(find.byKey(const Key('retry_media_button')), findsOneWidget);
    });

    testWidgets('incident load failure shows error state with retry', (
      tester,
    ) async {
      int callCount = 0;
      final mockClient = MockClient((request) async {
        callCount++;
        if (callCount == 1) {
          return http.Response(
            jsonEncode({'detail': 'Incident not found'}),
            404,
            headers: {'content-type': 'application/json'},
          );
        }
        return http.Response(
          jsonEncode({
            'id': 'inc-retry-success',
            'title': 'Recovered Incident',
            'incident_type': 'OTHER',
            'severity': 'LOW',
            'status': 'RESOLVED',
            'latitude': 21.0,
            'longitude': 72.0,
            'created_at': '2026-09-27T10:00:00.000Z',
          }),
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
          home: IncidentDetailsScreen(
            incidentId: 'inc-retry-id',
            incidentService: incidentService,
          ),
        ),
      );

      await tester.pumpAndSettle();

      expect(find.text('Unable to Load Incident'), findsOneWidget);
      expect(find.text('Incident not found'), findsOneWidget);
      expect(find.byKey(const Key('retry_details_button')), findsOneWidget);

      await tester.tap(find.byKey(const Key('retry_details_button')));
      await tester.pumpAndSettle();

      expect(find.text('Recovered Incident'), findsOneWidget);
    });

    testWidgets(
      'renders fallback Untitled Incident and Type not specified for null fields',
      (tester) async {
        final mockClient = MockClient((request) async {
          if (request.url.path.endsWith('/media')) {
            return http.Response(
              '[]',
              200,
              headers: {'content-type': 'application/json'},
            );
          }
          return http.Response(
            jsonEncode({
              'id': 'inc-details-null',
              'title': null,
              'description': null,
              'incident_type': null,
              'severity': 'MEDIUM',
              'status': 'PENDING',
              'latitude': 23.0225,
              'longitude': 72.5714,
              'address': null,
              'reporter_id': 'user-123',
              'created_at': '2026-09-28T10:00:00.000Z',
              'updated_at': null,
            }),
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
            home: IncidentDetailsScreen(
              incidentId: 'inc-details-null',
              incidentService: incidentService,
            ),
          ),
        );

        await tester.pumpAndSettle();

        expect(find.text('Untitled Incident'), findsOneWidget);
        expect(find.text('Type not specified'), findsNWidgets(2));
        expect(find.text('Medium'), findsNWidgets(2));
        expect(find.text('Pending'), findsNWidgets(2));
      },
    );

    group('IncidentDetailsScreen Navigation Action Tests', () {
      Map<String, dynamic> makeIncidentMap({
        required String status,
        double latitude = 21.1950,
        double longitude = 72.8250,
      }) {
        return {
          'id': 'inc-nav-101',
          'title': 'Chemical Leak in Industrial Zone',
          'description': 'Toxic fumes spreading near gate 3',
          'incident_type': 'OTHER',
          'severity': 'HIGH',
          'status': status,
          'latitude': latitude,
          'longitude': longitude,
          'address': 'Pandesara GIDC, Surat',
          'reporter_id': 'user-202',
          'created_at': '2026-09-27T10:00:00.000Z',
          'updated_at': '2026-09-27T10:15:00.000Z',
        };
      }

      testWidgets(
        'Navigate action is visible for ASSIGNED and IN_PROGRESS incidents with valid coordinates',
        (tester) async {
          final mockClient = MockClient((request) async {
            if (request.url.path.endsWith('/media')) {
              return http.Response(
                '[]',
                200,
                headers: {'content-type': 'application/json'},
              );
            }
            return http.Response(
              jsonEncode(makeIncidentMap(status: 'ASSIGNED')),
              200,
              headers: {'content-type': 'application/json'},
            );
          });
          final fakeStorage = FakeStorageService(testToken);
          final incidentService = IncidentService(
            apiClient: ApiClient(
              client: mockClient,
              storageService: fakeStorage,
            ),
          );
          final fakeNavService = FakeMapNavigationService();

          await tester.pumpWidget(
            MaterialApp(
              home: IncidentDetailsScreen(
                incidentId: 'inc-nav-101',
                incidentService: incidentService,
                mapNavigationService: fakeNavService,
              ),
            ),
          );

          await tester.pumpAndSettle();

          expect(
            find.byKey(const Key('navigate_incident_button')),
            findsOneWidget,
          );
          expect(find.text('Navigate'), findsOneWidget);
          expect(
            find.byKey(const Key('start_response_button')),
            findsOneWidget,
          );
        },
      );

      testWidgets('Navigate action is NOT visible for PENDING incidents', (
        tester,
      ) async {
        final mockClient = MockClient((request) async {
          if (request.url.path.endsWith('/media')) {
            return http.Response(
              '[]',
              200,
              headers: {'content-type': 'application/json'},
            );
          }
          return http.Response(
            jsonEncode(makeIncidentMap(status: 'PENDING')),
            200,
            headers: {'content-type': 'application/json'},
          );
        });
        final fakeStorage = FakeStorageService(testToken);
        final incidentService = IncidentService(
          apiClient: ApiClient(client: mockClient, storageService: fakeStorage),
        );
        final fakeNavService = FakeMapNavigationService();

        await tester.pumpWidget(
          MaterialApp(
            home: IncidentDetailsScreen(
              incidentId: 'inc-nav-101',
              incidentService: incidentService,
              mapNavigationService: fakeNavService,
            ),
          ),
        );

        await tester.pumpAndSettle();

        expect(find.byKey(const Key('navigate_incident_button')), findsNothing);
        expect(find.byKey(const Key('accept_incident_button')), findsOneWidget);
      });

      testWidgets(
        'Tapping Navigate calls MapNavigationService with incident coordinates and shows no error on success',
        (tester) async {
          final mockClient = MockClient((request) async {
            if (request.url.path.endsWith('/media')) {
              return http.Response(
                '[]',
                200,
                headers: {'content-type': 'application/json'},
              );
            }
            return http.Response(
              jsonEncode(
                makeIncidentMap(
                  status: 'IN_PROGRESS',
                  latitude: 21.1950,
                  longitude: 72.8250,
                ),
              ),
              200,
              headers: {'content-type': 'application/json'},
            );
          });
          final fakeStorage = FakeStorageService(testToken);
          final incidentService = IncidentService(
            apiClient: ApiClient(
              client: mockClient,
              storageService: fakeStorage,
            ),
          );
          final fakeNavService = FakeMapNavigationService(navigateResult: true);

          await tester.pumpWidget(
            MaterialApp(
              home: IncidentDetailsScreen(
                incidentId: 'inc-nav-101',
                incidentService: incidentService,
                mapNavigationService: fakeNavService,
              ),
            ),
          );

          await tester.pumpAndSettle();

          expect(
            find.byKey(const Key('navigate_incident_button')),
            findsOneWidget,
          );

          await tester.tap(find.byKey(const Key('navigate_incident_button')));
          await tester.pumpAndSettle();

          expect(fakeNavService.navigateCallCount, 1);
          expect(fakeNavService.lastNavigatedLat, 21.1950);
          expect(fakeNavService.lastNavigatedLon, 72.8250);
          expect(find.byType(SnackBar), findsNothing);
        },
      );

      testWidgets(
        'Tapping Navigate displays failure message when navigation launch fails',
        (tester) async {
          final mockClient = MockClient((request) async {
            if (request.url.path.endsWith('/media')) {
              return http.Response(
                '[]',
                200,
                headers: {'content-type': 'application/json'},
              );
            }
            return http.Response(
              jsonEncode(
                makeIncidentMap(
                  status: 'ASSIGNED',
                  latitude: 21.1950,
                  longitude: 72.8250,
                ),
              ),
              200,
              headers: {'content-type': 'application/json'},
            );
          });
          final fakeStorage = FakeStorageService(testToken);
          final incidentService = IncidentService(
            apiClient: ApiClient(
              client: mockClient,
              storageService: fakeStorage,
            ),
          );
          final fakeNavService = FakeMapNavigationService(
            navigateResult: false,
          );

          await tester.pumpWidget(
            MaterialApp(
              home: IncidentDetailsScreen(
                incidentId: 'inc-nav-101',
                incidentService: incidentService,
                mapNavigationService: fakeNavService,
              ),
            ),
          );

          await tester.pumpAndSettle();

          await tester.tap(find.byKey(const Key('navigate_incident_button')));
          await tester.pumpAndSettle();

          expect(fakeNavService.navigateCallCount, 1);
          expect(
            find.text('Unable to open map or navigation application.'),
            findsOneWidget,
          );
        },
      );

      testWidgets(
        'Missing or invalid coordinates do not call MapNavigationService and display unavailable message',
        (tester) async {
          final mockClient = MockClient((request) async {
            if (request.url.path.endsWith('/media')) {
              return http.Response(
                '[]',
                200,
                headers: {'content-type': 'application/json'},
              );
            }
            return http.Response(
              jsonEncode(
                makeIncidentMap(
                  status: 'ASSIGNED',
                  latitude: 95.0,
                  longitude: 72.8250,
                ),
              ),
              200,
              headers: {'content-type': 'application/json'},
            );
          });
          final fakeStorage = FakeStorageService(testToken);
          final incidentService = IncidentService(
            apiClient: ApiClient(
              client: mockClient,
              storageService: fakeStorage,
            ),
          );
          final fakeNavService = FakeMapNavigationService();

          await tester.pumpWidget(
            MaterialApp(
              home: IncidentDetailsScreen(
                incidentId: 'inc-nav-101',
                incidentService: incidentService,
                mapNavigationService: fakeNavService,
              ),
            ),
          );

          await tester.pumpAndSettle();

          await tester.tap(find.byKey(const Key('navigate_incident_button')));
          await tester.pumpAndSettle();

          expect(fakeNavService.navigateCallCount, 0);
          expect(
            find.text(
              'Navigation unavailable: Incident location coordinates are missing or invalid.',
            ),
            findsOneWidget,
          );
        },
      );

      testWidgets(
        'Accepting a PENDING incident transitions to ASSIGNED and immediately displays Navigate action',
        (tester) async {
          final mockClient = MockClient((request) async {
            if (request.url.path.endsWith('/media')) {
              return http.Response(
                '[]',
                200,
                headers: {'content-type': 'application/json'},
              );
            }
            if (request.url.path.endsWith('/accept')) {
              return http.Response(
                jsonEncode(makeIncidentMap(status: 'ASSIGNED')),
                200,
                headers: {'content-type': 'application/json'},
              );
            }
            return http.Response(
              jsonEncode(makeIncidentMap(status: 'PENDING')),
              200,
              headers: {'content-type': 'application/json'},
            );
          });
          final fakeStorage = FakeStorageService(testToken);
          final incidentService = IncidentService(
            apiClient: ApiClient(
              client: mockClient,
              storageService: fakeStorage,
            ),
          );
          final fakeNavService = FakeMapNavigationService();

          await tester.pumpWidget(
            MaterialApp(
              home: IncidentDetailsScreen(
                incidentId: 'inc-nav-101',
                incidentService: incidentService,
                mapNavigationService: fakeNavService,
              ),
            ),
          );

          await tester.pumpAndSettle();

          expect(
            find.byKey(const Key('accept_incident_button')),
            findsOneWidget,
          );
          expect(
            find.byKey(const Key('navigate_incident_button')),
            findsNothing,
          );

          await tester.tap(find.byKey(const Key('accept_incident_button')));
          await tester.pumpAndSettle();

          expect(
            find.byKey(const Key('navigate_incident_button')),
            findsOneWidget,
          );
          expect(
            find.byKey(const Key('start_response_button')),
            findsOneWidget,
          );
          expect(find.byKey(const Key('accept_incident_button')), findsNothing);
        },
      );
    });

    group('IncidentDetailsScreen Map Preview Tests', () {
      Map<String, dynamic> makeMapIncidentJson({
        required String id,
        double latitude = 21.1950,
        double longitude = 72.8250,
        String status = 'ASSIGNED',
      }) {
        return {
          'id': id,
          'title': 'Warehouse Explosion',
          'description': 'Structural damage and small fires',
          'incident_type': 'FIRE',
          'severity': 'HIGH',
          'status': status,
          'latitude': latitude,
          'longitude': longitude,
          'address': 'GIDC Sachin, Surat',
          'reporter_id': 'user-303',
          'created_at': '2026-09-28T10:00:00.000Z',
          'updated_at': '2026-09-28T10:15:00.000Z',
        };
      }

      testWidgets(
        'renders incident location card and FlutterMap preview centered on incident coordinates',
        (tester) async {
          const testLat = 21.1950;
          const testLon = 72.8250;

          final mockClient = MockClient((request) async {
            if (request.url.path.endsWith('/media')) {
              return http.Response(
                '[]',
                200,
                headers: {'content-type': 'application/json'},
              );
            }
            return http.Response(
              jsonEncode(
                makeMapIncidentJson(
                  id: 'inc-map-1',
                  latitude: testLat,
                  longitude: testLon,
                ),
              ),
              200,
              headers: {'content-type': 'application/json'},
            );
          });
          final fakeStorage = FakeStorageService(testToken);
          final incidentService = IncidentService(
            apiClient: ApiClient(
              client: mockClient,
              storageService: fakeStorage,
            ),
          );

          await tester.pumpWidget(
            MaterialApp(
              home: IncidentDetailsScreen(
                incidentId: 'inc-map-1',
                incidentService: incidentService,
                tileProvider: FakeTileProvider(),
              ),
            ),
          );

          await tester.pumpAndSettle();

          // Heading and container are present
          expect(find.text('Incident Location'), findsOneWidget);
          expect(
            find.byKey(const Key('incident_location_card')),
            findsOneWidget,
          );
          expect(
            find.byKey(const Key('incident_map_container')),
            findsOneWidget,
          );

          // FlutterMap is rendered
          expect(find.byType(FlutterMap), findsOneWidget);

          final flutterMap = tester.widget<FlutterMap>(find.byType(FlutterMap));
          expect(flutterMap.options.initialCenter.latitude, testLat);
          expect(flutterMap.options.initialCenter.longitude, testLon);
          expect(flutterMap.options.initialZoom, 15.0);

          // Attribution widget is present
          expect(find.text('OpenStreetMap contributors'), findsOneWidget);
        },
      );

      testWidgets(
        'renders single incident marker at exact incident latitude/longitude',
        (tester) async {
          const testLat = 21.1950;
          const testLon = 72.8250;

          final mockClient = MockClient((request) async {
            if (request.url.path.endsWith('/media')) {
              return http.Response(
                '[]',
                200,
                headers: {'content-type': 'application/json'},
              );
            }
            return http.Response(
              jsonEncode(
                makeMapIncidentJson(
                  id: 'inc-map-2',
                  latitude: testLat,
                  longitude: testLon,
                ),
              ),
              200,
              headers: {'content-type': 'application/json'},
            );
          });
          final fakeStorage = FakeStorageService(testToken);
          final incidentService = IncidentService(
            apiClient: ApiClient(
              client: mockClient,
              storageService: fakeStorage,
            ),
          );

          await tester.pumpWidget(
            MaterialApp(
              home: IncidentDetailsScreen(
                incidentId: 'inc-map-2',
                incidentService: incidentService,
                tileProvider: FakeTileProvider(),
              ),
            ),
          );

          await tester.pumpAndSettle();

          // Exactly one marker layer with one marker
          expect(find.byType(MarkerLayer), findsOneWidget);
          final markerLayer = tester.widget<MarkerLayer>(
            find.byType(MarkerLayer),
          );
          expect(markerLayer.markers.length, 1);

          final marker = markerLayer.markers.first;
          expect(marker.point.latitude, testLat);
          expect(marker.point.longitude, testLon);
          expect(marker.alignment, Alignment.center);

          // Visual marker icon is rendered
          expect(find.byKey(const Key('incident_map_marker')), findsOneWidget);
          expect(find.byIcon(Icons.location_on), findsOneWidget);
        },
      );

      testWidgets(
        'does not render FlutterMap when coordinates are invalid and displays fallback message',
        (tester) async {
          final mockClient = MockClient((request) async {
            if (request.url.path.endsWith('/media')) {
              return http.Response(
                '[]',
                200,
                headers: {'content-type': 'application/json'},
              );
            }
            return http.Response(
              jsonEncode(
                makeMapIncidentJson(
                  id: 'inc-map-invalid',
                  latitude: 95.0, // Invalid latitude (> 90)
                  longitude: 72.8250,
                ),
              ),
              200,
              headers: {'content-type': 'application/json'},
            );
          });
          final fakeStorage = FakeStorageService(testToken);
          final incidentService = IncidentService(
            apiClient: ApiClient(
              client: mockClient,
              storageService: fakeStorage,
            ),
          );

          await tester.pumpWidget(
            MaterialApp(
              home: IncidentDetailsScreen(
                incidentId: 'inc-map-invalid',
                incidentService: incidentService,
                tileProvider: FakeTileProvider(),
              ),
            ),
          );

          await tester.pumpAndSettle();

          // Header is still visible
          expect(find.text('Incident Location'), findsOneWidget);

          // Map is NOT rendered
          expect(find.byType(FlutterMap), findsNothing);
          expect(find.byKey(const Key('incident_map_container')), findsNothing);
          expect(find.byKey(const Key('incident_map_marker')), findsNothing);

          // Fallback UI is shown
          expect(
            find.byKey(const Key('incident_map_unavailable')),
            findsOneWidget,
          );
          expect(find.text('Incident location unavailable.'), findsOneWidget);
          expect(find.byIcon(Icons.location_off_outlined), findsOneWidget);
        },
      );

      testWidgets(
        'does not render FlutterMap when longitude is out of bounds (> 180.0) and displays fallback',
        (tester) async {
          final mockClient = MockClient((request) async {
            if (request.url.path.endsWith('/media')) {
              return http.Response(
                '[]',
                200,
                headers: {'content-type': 'application/json'},
              );
            }
            return http.Response(
              jsonEncode(
                makeMapIncidentJson(
                  id: 'inc-map-invalid-lon',
                  latitude: 21.1950,
                  longitude: 195.0, // Invalid longitude (> 180)
                ),
              ),
              200,
              headers: {'content-type': 'application/json'},
            );
          });
          final fakeStorage = FakeStorageService(testToken);
          final incidentService = IncidentService(
            apiClient: ApiClient(
              client: mockClient,
              storageService: fakeStorage,
            ),
          );

          await tester.pumpWidget(
            MaterialApp(
              home: IncidentDetailsScreen(
                incidentId: 'inc-map-invalid-lon',
                incidentService: incidentService,
                tileProvider: FakeTileProvider(),
              ),
            ),
          );

          await tester.pumpAndSettle();

          expect(find.byType(FlutterMap), findsNothing);
          expect(
            find.byKey(const Key('incident_map_unavailable')),
            findsOneWidget,
          );
          expect(find.text('Incident location unavailable.'), findsOneWidget);
        },
      );

      testWidgets('supports custom mapWidgetBuilder test seam', (tester) async {
        double? builderLat;
        double? builderLon;

        final mockClient = MockClient((request) async {
          if (request.url.path.endsWith('/media')) {
            return http.Response(
              '[]',
              200,
              headers: {'content-type': 'application/json'},
            );
          }
          return http.Response(
            jsonEncode(
              makeMapIncidentJson(
                id: 'inc-map-custom-builder',
                latitude: 18.5204,
                longitude: 73.8567,
              ),
            ),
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
            home: IncidentDetailsScreen(
              incidentId: 'inc-map-custom-builder',
              incidentService: incidentService,
              mapWidgetBuilder: (context, lat, lon) {
                builderLat = lat;
                builderLon = lon;
                return Container(
                  key: const Key('custom_test_map_widget'),
                  child: Text('Custom Map Preview: $lat, $lon'),
                );
              },
            ),
          ),
        );

        await tester.pumpAndSettle();

        expect(find.byKey(const Key('custom_test_map_widget')), findsOneWidget);
        expect(
          find.text('Custom Map Preview: 18.5204, 73.8567'),
          findsOneWidget,
        );
        expect(builderLat, 18.5204);
        expect(builderLon, 73.8567);
        expect(find.byType(FlutterMap), findsNothing);
      });

      testWidgets(
        'in-app map preview and Step 10.3 Navigate button coexist and both function',
        (tester) async {
          const testLat = 21.1950;
          const testLon = 72.8250;

          final mockClient = MockClient((request) async {
            if (request.url.path.endsWith('/media')) {
              return http.Response(
                '[]',
                200,
                headers: {'content-type': 'application/json'},
              );
            }
            return http.Response(
              jsonEncode(
                makeMapIncidentJson(
                  id: 'inc-map-coexist',
                  status: 'ASSIGNED',
                  latitude: testLat,
                  longitude: testLon,
                ),
              ),
              200,
              headers: {'content-type': 'application/json'},
            );
          });
          final fakeStorage = FakeStorageService(testToken);
          final incidentService = IncidentService(
            apiClient: ApiClient(
              client: mockClient,
              storageService: fakeStorage,
            ),
          );
          final fakeNavService = FakeMapNavigationService(navigateResult: true);

          await tester.pumpWidget(
            MaterialApp(
              home: IncidentDetailsScreen(
                incidentId: 'inc-map-coexist',
                incidentService: incidentService,
                mapNavigationService: fakeNavService,
                tileProvider: FakeTileProvider(),
              ),
            ),
          );

          await tester.pumpAndSettle();

          // In-app map is present
          expect(find.byType(FlutterMap), findsOneWidget);
          expect(find.byKey(const Key('incident_map_marker')), findsOneWidget);

          // External navigate button is present
          expect(
            find.byKey(const Key('navigate_incident_button')),
            findsOneWidget,
          );

          // Tap Navigate
          await tester.tap(find.byKey(const Key('navigate_incident_button')));
          await tester.pumpAndSettle();

          // External navigation was triggered with the coordinates
          expect(fakeNavService.navigateCallCount, 1);
          expect(fakeNavService.lastNavigatedLat, testLat);
          expect(fakeNavService.lastNavigatedLon, testLon);
        },
      );
    });
  });
}
