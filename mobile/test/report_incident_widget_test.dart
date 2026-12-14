import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:image_picker/image_picker.dart';
import 'package:mobile/core/network/api_client.dart';
import 'package:mobile/core/storage/storage_service.dart';
import 'package:mobile/models/incident.dart';
import 'package:mobile/models/incident_media.dart';
import 'package:mobile/screens/incidents/incident_result_screen.dart';
import 'package:mobile/screens/incidents/report_incident_screen.dart';
import 'package:mobile/services/incident_service.dart';
import 'package:mobile/services/location_service.dart';

class FakeStorageService implements StorageService {
  String? _token;

  FakeStorageService([this._token = 'test_token']);

  @override
  Future<void> saveAccessToken(String token) async => _token = token;

  @override
  Future<String?> getAccessToken() async => _token;

  @override
  Future<void> deleteAccessToken() async => _token = null;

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

class ThrowingLocationProvider implements LocationProvider {
  @override
  Future<bool> isLocationServiceEnabled() async => false;

  @override
  Future<LocationPermission> checkPermission() async => LocationPermission.denied;

  @override
  Future<LocationPermission> requestPermission() async => LocationPermission.denied;

  @override
  Future<Position> getCurrentPosition() async =>
      throw const LocationServiceDisabledException('Location services are disabled on device.');

  @override
  Future<bool> openAppSettings() async => true;

  @override
  Future<bool> openLocationSettings() async => true;
}

void main() {
  group('Step 8.6 Incident Reporting Widget Tests', () {
    testWidgets('Report incident form renders all required controls', (tester) async {
      tester.view.physicalSize = const Size(800, 1600);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final fakeStorage = FakeStorageService();
      final mockClient = MockClient((request) async => http.Response('{}', 200));
      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final incidentService = IncidentService(apiClient: apiClient);
      final locationService = LocationService(locationProvider: FakeLocationProvider());

      await tester.pumpWidget(
        MaterialApp(
          home: ReportIncidentScreen(
            incidentService: incidentService,
            locationService: locationService,
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('Report Emergency Incident'), findsOneWidget);
      expect(find.byKey(const Key('incident_title_field')), findsOneWidget);
      expect(find.byKey(const Key('incident_type_dropdown')), findsOneWidget);
      expect(find.byKey(const Key('incident_severity_dropdown')), findsOneWidget);
      expect(find.byKey(const Key('incident_address_field')), findsOneWidget);
      expect(find.byKey(const Key('incident_description_field')), findsOneWidget);
      expect(find.byKey(const Key('pick_image_button')), findsOneWidget);
      expect(find.byKey(const Key('submit_incident_button')), findsOneWidget);
      expect(find.textContaining('21.1702'), findsOneWidget);
    });

    testWidgets('Empty title and unselected category can be submitted successfully', (tester) async {
      tester.view.physicalSize = const Size(800, 1600);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final fakeStorage = FakeStorageService();
      http.Request? capturedRequest;
      final mockClient = MockClient((request) async {
        capturedRequest = request;
        return http.Response(
          jsonEncode({
            'id': 'inc-omitted-101',
            'title': null,
            'description': null,
            'incident_type': null,
            'severity': 'MEDIUM',
            'status': 'PENDING',
            'latitude': 21.1702,
            'longitude': 72.8311,
            'created_at': '2026-09-28T10:00:00.000Z',
          }),
          201,
          headers: {'content-type': 'application/json'},
        );
      });
      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final incidentService = IncidentService(apiClient: apiClient);
      final locationService = LocationService(locationProvider: FakeLocationProvider());

      await tester.pumpWidget(
        MaterialApp(
          home: ReportIncidentScreen(
            incidentService: incidentService,
            locationService: locationService,
          ),
        ),
      );
      await tester.pumpAndSettle();

      // Submit without filling title or category
      final submitFinder = find.byKey(const Key('submit_incident_button'));
      await tester.ensureVisible(submitFinder);
      await tester.tap(submitFinder);
      await tester.pumpAndSettle();

      expect(capturedRequest, isNotNull);
      final body = jsonDecode(capturedRequest!.body) as Map<String, dynamic>;
      expect(body.containsKey('title'), isFalse);
      expect(body.containsKey('incident_type'), isFalse);
      expect(body['severity'], 'MEDIUM');

      // Verifies navigation to IncidentResultScreen with fallbacks
      expect(find.byType(IncidentResultScreen), findsOneWidget);
      expect(find.text('Untitled Incident'), findsOneWidget);
      expect(find.text('Type not specified'), findsOneWidget);
    });

    testWidgets('Title only can be submitted successfully without incident type', (tester) async {
      tester.view.physicalSize = const Size(800, 1600);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final fakeStorage = FakeStorageService();
      http.Request? capturedRequest;
      final mockClient = MockClient((request) async {
        capturedRequest = request;
        return http.Response(
          jsonEncode({
            'id': 'inc-title-only-102',
            'title': 'Suspicious Activity',
            'incident_type': null,
            'severity': 'MEDIUM',
            'status': 'PENDING',
            'latitude': 21.1702,
            'longitude': 72.8311,
            'created_at': '2026-09-28T10:00:00.000Z',
          }),
          201,
          headers: {'content-type': 'application/json'},
        );
      });
      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final incidentService = IncidentService(apiClient: apiClient);
      final locationService = LocationService(locationProvider: FakeLocationProvider());

      await tester.pumpWidget(
        MaterialApp(
          home: ReportIncidentScreen(
            incidentService: incidentService,
            locationService: locationService,
          ),
        ),
      );
      await tester.pumpAndSettle();

      // Enter title only
      await tester.enterText(find.byKey(const Key('incident_title_field')), 'Suspicious Activity');

      final submitFinder = find.byKey(const Key('submit_incident_button'));
      await tester.ensureVisible(submitFinder);
      await tester.tap(submitFinder);
      await tester.pumpAndSettle();

      expect(capturedRequest, isNotNull);
      final body = jsonDecode(capturedRequest!.body) as Map<String, dynamic>;
      expect(body['title'], 'Suspicious Activity');
      expect(body.containsKey('incident_type'), isFalse);

      expect(find.byType(IncidentResultScreen), findsOneWidget);
      expect(find.text('Suspicious Activity'), findsOneWidget);
      expect(find.text('Type not specified'), findsOneWidget);
    });

    testWidgets('Incident type only can be submitted successfully without title', (tester) async {
      tester.view.physicalSize = const Size(800, 1600);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final fakeStorage = FakeStorageService();
      http.Request? capturedRequest;
      final mockClient = MockClient((request) async {
        capturedRequest = request;
        return http.Response(
          jsonEncode({
            'id': 'inc-type-only-103',
            'title': null,
            'incident_type': 'FIRE',
            'severity': 'MEDIUM',
            'status': 'PENDING',
            'latitude': 21.1702,
            'longitude': 72.8311,
            'created_at': '2026-09-28T10:00:00.000Z',
          }),
          201,
          headers: {'content-type': 'application/json'},
        );
      });
      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final incidentService = IncidentService(apiClient: apiClient);
      final locationService = LocationService(locationProvider: FakeLocationProvider());

      await tester.pumpWidget(
        MaterialApp(
          home: ReportIncidentScreen(
            incidentService: incidentService,
            locationService: locationService,
          ),
        ),
      );
      await tester.pumpAndSettle();

      // Select category 'Fire' without entering title
      await tester.tap(find.byKey(const Key('incident_type_dropdown')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Fire').last);
      await tester.pumpAndSettle();

      final submitFinder = find.byKey(const Key('submit_incident_button'));
      await tester.ensureVisible(submitFinder);
      await tester.tap(submitFinder);
      await tester.pumpAndSettle();

      expect(capturedRequest, isNotNull);
      final body = jsonDecode(capturedRequest!.body) as Map<String, dynamic>;
      expect(body.containsKey('title'), isFalse);
      expect(body['incident_type'], 'FIRE');

      expect(find.byType(IncidentResultScreen), findsOneWidget);
      expect(find.text('Untitled Incident'), findsOneWidget);
      expect(find.text('FIRE'), findsOneWidget);
    });

    testWidgets('Disabled location service shows error dialog and prevents submission', (tester) async {
      tester.view.physicalSize = const Size(800, 1600);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final fakeStorage = FakeStorageService();
      bool requestMade = false;
      final mockClient = MockClient((request) async {
        requestMade = true;
        return http.Response('{}', 200);
      });
      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final incidentService = IncidentService(apiClient: apiClient);
      final locationService = LocationService(
        locationProvider: ThrowingLocationProvider(),
      );

      await tester.pumpWidget(
        MaterialApp(
          home: ReportIncidentScreen(
            incidentService: incidentService,
            locationService: locationService,
          ),
        ),
      );
      await tester.pumpAndSettle();

      final submitFinder = find.byKey(const Key('submit_incident_button'));
      await tester.ensureVisible(submitFinder);
      await tester.tap(submitFinder);
      await tester.pumpAndSettle();

      expect(find.text('Location Services Disabled'), findsOneWidget);
      expect(requestMade, isFalse);
    });

    testWidgets('Selected image displays preview and can be removed', (tester) async {
      tester.view.physicalSize = const Size(800, 1600);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final fakeStorage = FakeStorageService();
      final mockClient = MockClient((request) async => http.Response('{}', 200));
      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final incidentService = IncidentService(apiClient: apiClient);
      final locationService = LocationService(locationProvider: FakeLocationProvider());

      await tester.pumpWidget(
        MaterialApp(
          home: ReportIncidentScreen(
            incidentService: incidentService,
            locationService: locationService,
            initialImage: XFile('test_path/photo.jpg', name: 'photo.jpg'),
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.byKey(const Key('selected_image_preview')), findsOneWidget);
      expect(find.byTooltip('Remove photo'), findsOneWidget);

      // Remove photo
      await tester.tap(find.byTooltip('Remove photo'));
      await tester.pumpAndSettle();

      expect(find.byKey(const Key('selected_image_preview')), findsNothing);
      expect(find.byKey(const Key('pick_image_button')), findsOneWidget);
    });

    testWidgets('Tapping pick image button displays source picker with camera and gallery options', (tester) async {
      tester.view.physicalSize = const Size(800, 1600);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final fakeStorage = FakeStorageService();
      final mockClient = MockClient((request) async => http.Response('{}', 200));
      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final incidentService = IncidentService(apiClient: apiClient);
      final locationService = LocationService(locationProvider: FakeLocationProvider());

      await tester.pumpWidget(
        MaterialApp(
          home: ReportIncidentScreen(
            incidentService: incidentService,
            locationService: locationService,
          ),
        ),
      );
      await tester.pumpAndSettle();

      final pickBtn = find.byKey(const Key('pick_image_button'));
      expect(pickBtn, findsOneWidget);
      await tester.ensureVisible(pickBtn);
      await tester.tap(pickBtn);
      await tester.pumpAndSettle();

      expect(find.text('Select Photo Source'), findsOneWidget);
      expect(find.text('Take Photo'), findsOneWidget);
      expect(find.text('Choose from Gallery'), findsOneWidget);
      expect(find.byKey(const Key('source_camera_tile')), findsOneWidget);
      expect(find.byKey(const Key('source_gallery_tile')), findsOneWidget);
    });

    testWidgets('Submission without image creates incident and navigates to result screen', (tester) async {
      tester.view.physicalSize = const Size(800, 1600);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final fakeStorage = FakeStorageService();
      http.Request? capturedRequest;

      final mockClient = MockClient((request) async {
        capturedRequest = request;
        return http.Response(
          jsonEncode({
            'id': 'incident-res-123',
            'title': 'Warehouse Smoke',
            'description': 'Heavy smoke reported',
            'incident_type': 'FIRE',
            'severity': 'HIGH',
            'status': 'PENDING',
            'latitude': 21.1702,
            'longitude': 72.8311,
            'address': 'GIDC Sector 3',
            'reporter_id': 'user-1',
            'created_at': '2026-09-27T10:00:00.000Z',
            'updated_at': '2026-09-27T10:00:00.000Z',
          }),
          201,
          headers: {'content-type': 'application/json'},
        );
      });

      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final incidentService = IncidentService(apiClient: apiClient);
      final locationService = LocationService(locationProvider: FakeLocationProvider());

      await tester.pumpWidget(
        MaterialApp(
          home: ReportIncidentScreen(
            incidentService: incidentService,
            locationService: locationService,
          ),
        ),
      );
      await tester.pumpAndSettle();

      // Fill title
      await tester.enterText(find.byKey(const Key('incident_title_field')), 'Warehouse Smoke');

      // Select category
      await tester.tap(find.byKey(const Key('incident_type_dropdown')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Fire').last);
      await tester.pumpAndSettle();

      // Submit
      final submitFinder = find.byKey(const Key('submit_incident_button'));
      await tester.ensureVisible(submitFinder);
      await tester.tap(submitFinder);
      await tester.pumpAndSettle();

      expect(capturedRequest, isNotNull);
      expect(capturedRequest!.url.path, contains('/incidents'));

      // Result screen rendered
      expect(find.byType(IncidentResultScreen), findsOneWidget);
      expect(find.text('Incident Logged Successfully'), findsOneWidget);
      expect(find.text('Warehouse Smoke'), findsOneWidget);
      expect(find.text('incident-res-123'), findsOneWidget);
      expect(find.text('PENDING'), findsOneWidget);
    });

    testWidgets('IncidentResultScreen correctly displays AI classification result', (tester) async {
      final incident = Incident(
        id: 'inc-ai-001',
        title: 'Collision on Highway',
        incidentType: 'ROAD_ACCIDENT',
        severity: 'HIGH',
        status: 'PENDING',
        latitude: 21.1702,
        longitude: 72.8311,
        createdAt: DateTime.parse('2026-09-27T10:00:00.000Z'),
        updatedAt: DateTime.parse('2026-09-27T10:00:00.000Z'),
      );

      final media = IncidentMedia(
        id: 'm-001',
        incidentId: 'inc-ai-001',
        mediaType: 'IMAGE',
        fileUrl: '/uploads/incidents/crash.jpg',
        aiPredictedCategory: 'ROAD_ACCIDENT',
        aiConfidence: 0.94,
        aiStatus: 'SUCCESS',
        createdAt: DateTime.parse('2026-09-27T10:00:00.000Z'),
      );

      await tester.pumpWidget(
        MaterialApp(
          home: IncidentResultScreen(
            incident: incident,
            media: media,
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('Incident Report Result'), findsOneWidget);
      expect(find.text('Incident Logged Successfully'), findsOneWidget);
      expect(find.text('AI Image Classification Result'), findsOneWidget);
      expect(find.text('SUCCESS'), findsOneWidget);
      expect(find.text('ROAD_ACCIDENT'), findsNWidgets(2)); // Type in details + Predicted Category
      expect(find.text('94%'), findsOneWidget);
      expect(find.byKey(const Key('return_home_button')), findsOneWidget);
    });

    testWidgets('IncidentResultScreen displays upload failure while preserving incident success', (tester) async {
      final incident = Incident(
        id: 'inc-err-002',
        title: 'Flood Alert',
        incidentType: 'FLOOD',
        severity: 'MEDIUM',
        status: 'PENDING',
        latitude: 21.1702,
        longitude: 72.8311,
        createdAt: DateTime.parse('2026-09-27T10:00:00.000Z'),
        updatedAt: DateTime.parse('2026-09-27T10:00:00.000Z'),
      );

      await tester.pumpWidget(
        MaterialApp(
          home: IncidentResultScreen(
            incident: incident,
            mediaUploadError: 'Image file exceeds maximum upload size (5 MB).',
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('Incident Logged Successfully'), findsOneWidget);
      expect(find.text('Photo Upload Incomplete'), findsOneWidget);
      expect(find.textContaining('Image file exceeds maximum upload size (5 MB).'), findsOneWidget);
    });

    testWidgets('Citizen can request AI Severity preview and apply recommended severity', (tester) async {
      tester.view.physicalSize = const Size(800, 1600);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final fakeStorage = FakeStorageService();
      http.Request? capturedAnalyzeRequest;
      http.Request? capturedCreateRequest;

      final mockClient = MockClient((request) async {
        if (request.url.path.contains('/incidents/analyze-severity')) {
          capturedAnalyzeRequest = request;
          return http.Response(
            jsonEncode({
              'suggested_severity': 'CRITICAL',
              'confidence': 0.92,
              'reasoning': 'Triggered critical safeguards: entrapment, casualties',
              'factors': ['entrapment', 'casualties'],
              'source': 'RULE_BASED',
            }),
            200,
            headers: {'content-type': 'application/json'},
          );
        }

        capturedCreateRequest = request;
        final body = jsonDecode(request.body) as Map<String, dynamic>;
        return http.Response(
          jsonEncode({
            'id': 'inc-ai-applied-999',
            'title': body['title'],
            'description': body['description'],
            'severity': body['severity'],
            'operational_priority': body['severity'],
            'status': 'PENDING',
            'latitude': body['latitude'],
            'longitude': body['longitude'],
            'created_at': '2026-09-28T10:00:00.000Z',
          }),
          201,
          headers: {'content-type': 'application/json'},
        );
      });

      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final incidentService = IncidentService(apiClient: apiClient);
      final locationService = LocationService(locationProvider: FakeLocationProvider());

      await tester.pumpWidget(
        MaterialApp(
          home: ReportIncidentScreen(
            incidentService: incidentService,
            locationService: locationService,
          ),
        ),
      );
      await tester.pumpAndSettle();

      // Enter title and description
      await tester.enterText(
        find.byKey(const Key('incident_title_field')),
        'Trapped victims inside collapsed structure',
      );
      await tester.enterText(
        find.byKey(const Key('incident_description_field')),
        'Multiple people trapped under debris screaming for help',
      );
      await tester.pumpAndSettle();

      // Tap "Get AI Severity Suggestion"
      final getAiButton = find.byKey(const Key('get_ai_severity_button'));
      await tester.ensureVisible(getAiButton);
      await tester.tap(getAiButton);
      await tester.pumpAndSettle();

      expect(capturedAnalyzeRequest, isNotNull);
      expect(find.textContaining('AI Advisory: CRITICAL'), findsOneWidget);
      expect(find.textContaining('92% confidence'), findsOneWidget);

      // Tap "Apply CRITICAL"
      final applyButton = find.byKey(const Key('apply_ai_severity_button'));
      expect(applyButton, findsOneWidget);
      await tester.tap(applyButton);
      await tester.pumpAndSettle();

      expect(find.text('✓ Applied to report'), findsOneWidget);

      // Submit report
      final submitButton = find.byKey(const Key('submit_incident_button'));
      await tester.ensureVisible(submitButton);
      await tester.tap(submitButton);
      await tester.pumpAndSettle();

      expect(capturedCreateRequest, isNotNull);
      final sentBody = jsonDecode(capturedCreateRequest!.body) as Map<String, dynamic>;
      expect(sentBody['severity'], 'CRITICAL');
    });

    testWidgets('IncidentResultScreen renders advisory AI severity triage and discrepancy alert', (tester) async {
      final incident = Incident(
        id: 'inc-disc-888',
        title: 'Severe blaze',
        incidentType: 'FIRE',
        severity: 'LOW', // Citizen reported LOW
        operationalPriority: 'CRITICAL',
        aiSuggestedSeverity: 'CRITICAL',
        aiSeverityConfidence: 0.94,
        aiSeverityReasoning: 'Critical entrapment hazards present',
        isSeverityDiscrepancy: true,
        status: 'PENDING',
        latitude: 21.1702,
        longitude: 72.8311,
        createdAt: DateTime.parse('2026-09-27T10:00:00.000Z'),
      );

      await tester.pumpWidget(
        MaterialApp(
          home: IncidentResultScreen(
            incident: incident,
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('Incident Report Result'), findsOneWidget);
      expect(find.text('Reported Severity'), findsOneWidget);
      expect(find.text('LOW'), findsOneWidget);
      expect(find.text('AI Advisory Severity'), findsOneWidget);
      expect(find.text('CRITICAL (94%)'), findsOneWidget);
      expect(find.text('AI Triage: Elevated Priority Discrepancy'), findsOneWidget);
      expect(find.textContaining('Emergency dispatchers have been alerted to the operational discrepancy'), findsOneWidget);
    });
  });
}
