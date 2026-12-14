import 'dart:convert';
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:mobile/core/network/api_client.dart';
import 'package:mobile/core/storage/storage_service.dart';
import 'package:mobile/models/incident.dart';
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
  group('IncidentService Tests', () {
    const testToken = 'active_bearer_jwt_token';

    test('triggerSos sends POST /incidents/sos with coordinates and Bearer auth', () async {
      final fakeStorage = FakeStorageService(testToken);
      http.Request? capturedRequest;

      final mockClient = MockClient((request) async {
        capturedRequest = request;
        final body = jsonDecode(request.body) as Map<String, dynamic>;

        return http.Response(
          jsonEncode({
            'id': 'incident-sos-101',
            'title': 'SOS Alert',
            'description': 'Emergency SOS triggered',
            'incident_type': 'OTHER',
            'severity': 'CRITICAL',
            'status': 'PENDING',
            'latitude': body['latitude'],
            'longitude': body['longitude'],
            'address': null,
            'reporter_id': 'user-100',
            'created_at': '2026-09-27T10:10:00.000Z',
            'updated_at': '2026-09-27T10:10:00.000Z',
          }),
          201,
          headers: {'content-type': 'application/json'},
        );
      });

      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final incidentService = IncidentService(apiClient: apiClient);

      final incident = await incidentService.triggerSos(
        latitude: 21.1702,
        longitude: 72.8311,
      );

      expect(incident.id, 'incident-sos-101');
      expect(incident.title, 'SOS Alert');
      expect(incident.severity, 'CRITICAL');
      expect(incident.status, 'PENDING');
      expect(incident.latitude, 21.1702);
      expect(incident.longitude, 72.8311);

      expect(capturedRequest, isNotNull);
      expect(capturedRequest!.method, 'POST');
      expect(capturedRequest!.url.path, contains('/incidents/sos'));
      expect(capturedRequest!.headers['Authorization'], 'Bearer $testToken');
      expect(capturedRequest!.headers['Content-Type'], contains('application/json'));

      final sentBody = jsonDecode(capturedRequest!.body) as Map<String, dynamic>;
      expect(sentBody['latitude'], 21.1702);
      expect(sentBody['longitude'], 72.8311);
      expect(sentBody.containsKey('title'), isFalse);
      expect(sentBody.containsKey('severity'), isFalse);
      expect(sentBody.containsKey('status'), isFalse);
    });

    test('createIncident sends POST /incidents with complete payload and Bearer auth', () async {
      final fakeStorage = FakeStorageService(testToken);
      http.Request? capturedRequest;

      final mockClient = MockClient((request) async {
        capturedRequest = request;
        final body = jsonDecode(request.body) as Map<String, dynamic>;

        return http.Response(
          jsonEncode({
            'id': 'incident-created-202',
            'title': body['title'],
            'description': body['description'],
            'incident_type': body['incident_type'],
            'severity': body['severity'],
            'status': 'PENDING',
            'latitude': body['latitude'],
            'longitude': body['longitude'],
            'address': body['address'],
            'reporter_id': 'user-100',
            'created_at': '2026-09-27T10:15:00.000Z',
            'updated_at': '2026-09-27T10:15:00.000Z',
          }),
          201,
          headers: {'content-type': 'application/json'},
        );
      });

      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final incidentService = IncidentService(apiClient: apiClient);

      final incident = await incidentService.createIncident(
        title: 'Road accident near junction',
        description: 'Two vehicles collided',
        incidentType: 'ROAD_ACCIDENT',
        severity: 'HIGH',
        latitude: 21.1702,
        longitude: 72.8311,
        address: 'Ring Road, Surat',
      );

      expect(incident.id, 'incident-created-202');
      expect(incident.title, 'Road accident near junction');
      expect(incident.description, 'Two vehicles collided');
      expect(incident.incidentType, 'ROAD_ACCIDENT');
      expect(incident.severity, 'HIGH');
      expect(incident.status, 'PENDING');
      expect(incident.latitude, 21.1702);
      expect(incident.longitude, 72.8311);
      expect(incident.address, 'Ring Road, Surat');

      expect(capturedRequest, isNotNull);
      expect(capturedRequest!.method, 'POST');
      expect(capturedRequest!.url.path, contains('/incidents'));
      expect(capturedRequest!.headers['Authorization'], 'Bearer $testToken');

      final sentBody = jsonDecode(capturedRequest!.body) as Map<String, dynamic>;
      expect(sentBody['title'], 'Road accident near junction');
      expect(sentBody['description'], 'Two vehicles collided');
      expect(sentBody['incident_type'], 'ROAD_ACCIDENT');
      expect(sentBody['severity'], 'HIGH');
      expect(sentBody['latitude'], 21.1702);
      expect(sentBody['longitude'], 72.8311);
      expect(sentBody['address'], 'Ring Road, Surat');
    });

    test('createIncident with both title and incidentType omitted omits them from payload', () async {
      final fakeStorage = FakeStorageService(testToken);
      http.Request? capturedRequest;

      final mockClient = MockClient((request) async {
        capturedRequest = request;
        return http.Response(
          jsonEncode({
            'id': 'inc-omitted-1',
            'title': null,
            'description': null,
            'incident_type': null,
            'severity': 'MEDIUM',
            'status': 'PENDING',
            'latitude': 23.0225,
            'longitude': 72.5714,
            'address': null,
            'reporter_id': 'user-100',
            'created_at': '2026-09-28T10:00:00.000Z',
            'updated_at': null,
          }),
          201,
          headers: {'content-type': 'application/json'},
        );
      });

      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final incidentService = IncidentService(apiClient: apiClient);

      final incident = await incidentService.createIncident(
        title: null,
        incidentType: null,
        latitude: 23.0225,
        longitude: 72.5714,
      );

      expect(incident.id, 'inc-omitted-1');
      expect(incident.title, isNull);
      expect(incident.incidentType, isNull);
      expect(incident.severity, 'MEDIUM');
      expect(incident.status, 'PENDING');

      expect(capturedRequest, isNotNull);
      final sentBody = jsonDecode(capturedRequest!.body) as Map<String, dynamic>;
      expect(sentBody.containsKey('title'), isFalse);
      expect(sentBody.containsKey('incident_type'), isFalse);
      expect(sentBody['severity'], 'MEDIUM');
      expect(sentBody['latitude'], 23.0225);
      expect(sentBody['longitude'], 72.5714);
    });

    test('createIncident omits whitespace title and empty incidentType from payload', () async {
      final fakeStorage = FakeStorageService(testToken);
      http.Request? capturedRequest;

      final mockClient = MockClient((request) async {
        capturedRequest = request;
        return http.Response(
          jsonEncode({
            'id': 'inc-ws-1',
            'title': null,
            'incident_type': null,
            'severity': 'MEDIUM',
            'status': 'PENDING',
            'latitude': 23.0225,
            'longitude': 72.5714,
            'created_at': '2026-09-28T10:00:00.000Z',
          }),
          201,
          headers: {'content-type': 'application/json'},
        );
      });

      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final incidentService = IncidentService(apiClient: apiClient);

      await incidentService.createIncident(
        title: '   ',
        incidentType: '',
        latitude: 23.0225,
        longitude: 72.5714,
      );

      expect(capturedRequest, isNotNull);
      final sentBody = jsonDecode(capturedRequest!.body) as Map<String, dynamic>;
      expect(sentBody.containsKey('title'), isFalse);
      expect(sentBody.containsKey('incident_type'), isFalse);
      expect(sentBody['incident_type'], isNot(''));
      expect(sentBody['incident_type'], isNot('Not specified'));
    });

    test('createIncident with title only sends title and omits incident_type', () async {
      final fakeStorage = FakeStorageService(testToken);
      http.Request? capturedRequest;

      final mockClient = MockClient((request) async {
        capturedRequest = request;
        return http.Response(
          jsonEncode({
            'id': 'inc-title-only',
            'title': 'Emergency Alert Title',
            'incident_type': null,
            'severity': 'HIGH',
            'status': 'PENDING',
            'latitude': 23.0225,
            'longitude': 72.5714,
            'created_at': '2026-09-28T10:00:00.000Z',
          }),
          201,
          headers: {'content-type': 'application/json'},
        );
      });

      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final incidentService = IncidentService(apiClient: apiClient);

      final incident = await incidentService.createIncident(
        title: 'Emergency Alert Title',
        severity: 'HIGH',
        latitude: 23.0225,
        longitude: 72.5714,
      );

      expect(incident.title, 'Emergency Alert Title');
      expect(incident.incidentType, isNull);

      final sentBody = jsonDecode(capturedRequest!.body) as Map<String, dynamic>;
      expect(sentBody['title'], 'Emergency Alert Title');
      expect(sentBody.containsKey('incident_type'), isFalse);
    });

    test('createIncident with incidentType only sends exact enum and omits title', () async {
      final fakeStorage = FakeStorageService(testToken);
      http.Request? capturedRequest;

      final mockClient = MockClient((request) async {
        capturedRequest = request;
        return http.Response(
          jsonEncode({
            'id': 'inc-type-only',
            'title': null,
            'incident_type': 'FIRE',
            'severity': 'MEDIUM',
            'status': 'PENDING',
            'latitude': 23.0225,
            'longitude': 72.5714,
            'created_at': '2026-09-28T10:00:00.000Z',
          }),
          201,
          headers: {'content-type': 'application/json'},
        );
      });

      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final incidentService = IncidentService(apiClient: apiClient);

      final incident = await incidentService.createIncident(
        incidentType: 'FIRE',
        latitude: 23.0225,
        longitude: 72.5714,
      );

      expect(incident.title, isNull);
      expect(incident.incidentType, 'FIRE');

      final sentBody = jsonDecode(capturedRequest!.body) as Map<String, dynamic>;
      expect(sentBody.containsKey('title'), isFalse);
      expect(sentBody['incident_type'], 'FIRE');
      expect(sentBody['incident_type'], isNot('Not specified'));
      expect(sentBody['incident_type'], isNot(''));
    });

    test('uploadIncidentMedia sends multipart request and parses AI success result', () async {
      final fakeStorage = FakeStorageService(testToken);
      final tempFile = File('${Directory.systemTemp.path}/test_upload.jpg');
      await tempFile.writeAsBytes([1, 2, 3, 4]);

      try {
        final mockClient = MockClient((request) async {
          expect(request.url.path, contains('/incidents/inc-999/media'));
          expect(request.headers['Authorization'], 'Bearer $testToken');

          return http.Response(
            jsonEncode({
              'id': 'media-success-1',
              'incident_id': 'inc-999',
              'uploader_id': 'user-100',
              'media_type': 'IMAGE',
              'file_url': '/uploads/incidents/test_upload.jpg',
              'file_name': 'test_upload.jpg',
              'file_size': 4,
              'content_type': 'image/jpeg',
              'ai_predicted_category': 'ROAD_ACCIDENT',
              'ai_confidence': 0.91,
              'ai_status': 'SUCCESS',
              'ai_processed_at': '2026-09-27T10:20:00.000Z',
              'ai_error': null,
              'created_at': '2026-09-27T10:20:00.000Z',
            }),
            201,
            headers: {'content-type': 'application/json'},
          );
        });

        final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
        final incidentService = IncidentService(apiClient: apiClient);

        final media = await incidentService.uploadIncidentMedia(
          incidentId: 'inc-999',
          filePath: tempFile.path,
        );

        expect(media.id, 'media-success-1');
        expect(media.incidentId, 'inc-999');
        expect(media.mediaType, 'IMAGE');
        expect(media.aiPredictedCategory, 'ROAD_ACCIDENT');
        expect(media.aiConfidence, 0.91);
        expect(media.formattedConfidence, '91%');
        expect(media.aiStatus, 'SUCCESS');
        expect(media.isAiSuccess, isTrue);
      } finally {
        if (await tempFile.exists()) {
          await tempFile.delete();
        }
      }
    });

    test('uploadIncidentMedia parses AI failure response without rejecting media upload', () async {
      final fakeStorage = FakeStorageService(testToken);
      final tempFile = File('${Directory.systemTemp.path}/test_failed_ai.jpg');
      await tempFile.writeAsBytes([1, 2, 3, 4]);

      try {
        final mockClient = MockClient((request) async {
          return http.Response(
            jsonEncode({
              'id': 'media-failed-ai',
              'incident_id': 'inc-999',
              'uploader_id': 'user-100',
              'media_type': 'IMAGE',
              'file_url': '/uploads/incidents/test_failed_ai.jpg',
              'file_name': 'test_failed_ai.jpg',
              'file_size': 4,
              'content_type': 'image/jpeg',
              'ai_predicted_category': null,
              'ai_confidence': null,
              'ai_status': 'FAILED',
              'ai_processed_at': '2026-09-27T10:25:00.000Z',
              'ai_error': 'Inference classifier error',
              'created_at': '2026-09-27T10:25:00.000Z',
            }),
            201,
            headers: {'content-type': 'application/json'},
          );
        });

        final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
        final incidentService = IncidentService(apiClient: apiClient);

        final media = await incidentService.uploadIncidentMedia(
          incidentId: 'inc-999',
          filePath: tempFile.path,
        );

        expect(media.id, 'media-failed-ai');
        expect(media.isAiSuccess, isFalse);
        expect(media.isAiFailed, isTrue);
        expect(media.aiStatus, 'FAILED');
        expect(media.aiError, 'Inference classifier error');
      } finally {
        if (await tempFile.exists()) {
          await tempFile.delete();
        }
      }
    });

    test('uploadIncidentMedia throws ApiException on 413 Payload Too Large', () async {
      final fakeStorage = FakeStorageService(testToken);
      final tempFile = File('${Directory.systemTemp.path}/test_large.jpg');
      await tempFile.writeAsBytes([1, 2, 3]);

      try {
        final mockClient = MockClient((request) async {
          return http.Response(
            jsonEncode({'detail': 'Image exceeds maximum 5MB size limit'}),
            413,
            headers: {'content-type': 'application/json'},
          );
        });

        final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
        final incidentService = IncidentService(apiClient: apiClient);

        await expectLater(
          () => incidentService.uploadIncidentMedia(
            incidentId: 'inc-999',
            filePath: tempFile.path,
          ),
          throwsA(
            isA<ApiException>()
                .having((e) => e.statusCode, 'statusCode', 413)
                .having(
                  (e) => e.message,
                  'message',
                  'Image exceeds maximum 5MB size limit',
                ),
          ),
        );
      } finally {
        if (await tempFile.exists()) {
          await tempFile.delete();
        }
      }
    });

    test('getIncidentMedia calls GET and returns media list', () async {
      final fakeStorage = FakeStorageService(testToken);
      final mockClient = MockClient((request) async {
        expect(request.method, 'GET');
        expect(request.url.path, contains('/incidents/inc-123/media'));
        expect(request.headers['Authorization'], 'Bearer $testToken');

        return http.Response(
          jsonEncode([
            {
              'id': 'm-1',
              'incident_id': 'inc-123',
              'media_type': 'IMAGE',
              'file_url': '/uploads/incidents/photo1.jpg',
              'ai_status': 'SUCCESS',
              'ai_predicted_category': 'FIRE',
              'ai_confidence': 0.96,
              'created_at': '2026-09-27T10:00:00.000Z',
            }
          ]),
          200,
          headers: {'content-type': 'application/json'},
        );
      });

      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final incidentService = IncidentService(apiClient: apiClient);

      final mediaList = await incidentService.getIncidentMedia('inc-123');

      expect(mediaList.length, 1);
      expect(mediaList[0].id, 'm-1');
      expect(mediaList[0].aiPredictedCategory, 'FIRE');
    });

    test('triggerSos propagates ApiException on 401 unauthenticated response', () async {
      final fakeStorage = FakeStorageService(null);
      final mockClient = MockClient((request) async {
        return http.Response(
          jsonEncode({'detail': 'Not authenticated'}),
          401,
          headers: {'content-type': 'application/json'},
        );
      });

      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final incidentService = IncidentService(apiClient: apiClient);

      await expectLater(
        () => incidentService.triggerSos(latitude: 21.1702, longitude: 72.8311),
        throwsA(isA<ApiException>().having((e) => e.statusCode, 'statusCode', 401)),
      );
    });

    test('triggerSos handles server 500 error gracefully', () async {
      final fakeStorage = FakeStorageService(testToken);
      final mockClient = MockClient((request) async {
        return http.Response('Internal Server Error', 500);
      });

      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final incidentService = IncidentService(apiClient: apiClient);

      await expectLater(
        () => incidentService.triggerSos(latitude: 21.1702, longitude: 72.8311),
        throwsA(isA<ApiException>().having((e) => e.statusCode, 'statusCode', 500)),
      );
    });

    test('getMyIncidents sends GET /incidents/my with Bearer auth and parses incident list', () async {
      final fakeStorage = FakeStorageService(testToken);
      final mockClient = MockClient((request) async {
        expect(request.method, 'GET');
        expect(request.url.path, contains('/incidents/my'));
        expect(request.headers['Authorization'], 'Bearer $testToken');

        return http.Response(
          jsonEncode([
            {
              'id': 'inc-my-1',
              'title': 'Traffic Incident',
              'incident_type': 'ROAD_ACCIDENT',
              'severity': 'HIGH',
              'status': 'IN_PROGRESS',
              'latitude': 21.1702,
              'longitude': 72.8311,
              'address': 'Varachha Main Road',
              'created_at': '2026-09-27T10:00:00.000Z',
            },
            {
              'id': 'inc-my-2',
              'title': 'Small fire',
              'incident_type': 'FIRE',
              'severity': 'MEDIUM',
              'status': 'RESOLVED',
              'latitude': 21.1800,
              'longitude': 72.8400,
              'address': null,
              'created_at': '2026-09-27T09:00:00.000Z',
            },
          ]),
          200,
          headers: {'content-type': 'application/json'},
        );
      });

      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final incidentService = IncidentService(apiClient: apiClient);

      final incidents = await incidentService.getMyIncidents();

      expect(incidents.length, 2);
      expect(incidents[0].id, 'inc-my-1');
      expect(incidents[0].title, 'Traffic Incident');
      expect(incidents[0].incidentTypeLabel, 'Road Accident');
      expect(incidents[0].severityLabel, 'High');
      expect(incidents[0].statusLabel, 'In Progress');
      expect(incidents[0].address, 'Varachha Main Road');

      expect(incidents[1].id, 'inc-my-2');
      expect(incidents[1].title, 'Small fire');
      expect(incidents[1].incidentTypeLabel, 'Fire');
      expect(incidents[1].statusLabel, 'Resolved');
    });

    test('getMyIncidents handles empty list from backend', () async {
      final fakeStorage = FakeStorageService(testToken);
      final mockClient = MockClient((request) async {
        return http.Response(
          jsonEncode([]),
          200,
          headers: {'content-type': 'application/json'},
        );
      });

      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final incidentService = IncidentService(apiClient: apiClient);

      final incidents = await incidentService.getMyIncidents();

      expect(incidents, isEmpty);
    });

    test('getIncident sends GET /incidents/{id} and returns Incident details', () async {
      final fakeStorage = FakeStorageService(testToken);
      final mockClient = MockClient((request) async {
        expect(request.method, 'GET');
        expect(request.url.path, contains('/incidents/inc-detail-123'));
        expect(request.headers['Authorization'], 'Bearer $testToken');

        return http.Response(
          jsonEncode({
            'id': 'inc-detail-123',
            'title': 'Chemical Leakage',
            'description': 'Storage drum leaking in warehouse',
            'incident_type': 'OTHER',
            'severity': 'CRITICAL',
            'status': 'PENDING',
            'latitude': 21.2000,
            'longitude': 72.8500,
            'address': 'Pandesara GIDC',
            'reporter_id': 'user-100',
            'created_at': '2026-09-27T08:00:00.000Z',
            'updated_at': '2026-09-27T08:30:00.000Z',
          }),
          200,
          headers: {'content-type': 'application/json'},
        );
      });

      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final incidentService = IncidentService(apiClient: apiClient);

      final incident = await incidentService.getIncident('inc-detail-123');

      expect(incident.id, 'inc-detail-123');
      expect(incident.title, 'Chemical Leakage');
      expect(incident.description, 'Storage drum leaking in warehouse');
      expect(incident.incidentType, 'OTHER');
      expect(incident.incidentTypeLabel, 'Other');
      expect(incident.severityLabel, 'Critical');
      expect(incident.statusLabel, 'Pending');
      expect(incident.latitude, 21.2000);
      expect(incident.longitude, 72.8500);
      expect(incident.address, 'Pandesara GIDC');
      expect(incident.reporterId, 'user-100');
      expect(incident.updatedAt, DateTime.parse('2026-09-27T08:30:00.000Z'));
    });

    test('getIncident propagates 404 ApiException when incident not found', () async {
      final fakeStorage = FakeStorageService(testToken);
      final mockClient = MockClient((request) async {
        return http.Response(
          jsonEncode({'detail': 'Incident not found'}),
          404,
          headers: {'content-type': 'application/json'},
        );
      });

      final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
      final incidentService = IncidentService(apiClient: apiClient);

      await expectLater(
        () => incidentService.getIncident('inc-non-existent'),
        throwsA(
          isA<ApiException>()
              .having((e) => e.statusCode, 'statusCode', 404)
              .having((e) => e.message, 'message', 'Incident not found'),
        ),
      );
    });

    // =========================================================================
    // Phase 9: Volunteer Coordination API Service Tests
    // =========================================================================
    group('Volunteer Coordination Tests', () {
      test('getPendingIncidents sends GET /incidents?status=PENDING with Bearer auth and parses list', () async {
        final fakeStorage = FakeStorageService(testToken);
        http.Request? capturedRequest;

        final mockClient = MockClient((request) async {
          capturedRequest = request;
          return http.Response(
            jsonEncode([
              {
                'id': 'inc-pending-1',
                'title': 'Fire in Market',
                'description': 'Shop catching fire',
                'incident_type': 'FIRE',
                'severity': 'HIGH',
                'status': 'PENDING',
                'latitude': 21.1702,
                'longitude': 72.8311,
                'address': 'Ring Road Market',
                'reporter_id': 'user-1',
                'created_at': '2026-09-29T10:00:00.000Z',
              },
              {
                'id': 'inc-pending-2',
                'title': 'Traffic Collision',
                'description': 'Two cars collided',
                'incident_type': 'ROAD_ACCIDENT',
                'severity': 'MEDIUM',
                'status': 'PENDING',
                'latitude': 21.1800,
                'longitude': 72.8400,
                'address': 'Athwa Gate',
                'reporter_id': 'user-2',
                'created_at': '2026-09-29T10:05:00.000Z',
              },
            ]),
            200,
            headers: {'content-type': 'application/json'},
          );
        });

        final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
        final incidentService = IncidentService(apiClient: apiClient);

        final incidents = await incidentService.getPendingIncidents();

        expect(incidents.length, 2);
        expect(incidents[0].id, 'inc-pending-1');
        expect(incidents[0].title, 'Fire in Market');
        expect(incidents[0].status, 'PENDING');
        expect(incidents[0].statusEnum, IncidentStatus.pending);
        expect(incidents[1].id, 'inc-pending-2');
        expect(incidents[1].incidentType, 'ROAD_ACCIDENT');
        expect(incidents[1].status, 'PENDING');

        expect(capturedRequest, isNotNull);
        expect(capturedRequest!.method, 'GET');
        expect(capturedRequest!.url.path, contains('/incidents'));
        expect(capturedRequest!.url.queryParameters['status'], 'PENDING');
        expect(capturedRequest!.headers['Authorization'], 'Bearer $testToken');
      });

      test('getPendingIncidents returns empty list when no pending incidents exist', () async {
        final fakeStorage = FakeStorageService(testToken);
        final mockClient = MockClient((request) async {
          return http.Response(jsonEncode([]), 200, headers: {'content-type': 'application/json'});
        });

        final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
        final incidentService = IncidentService(apiClient: apiClient);

        final incidents = await incidentService.getPendingIncidents();
        expect(incidents, isEmpty);
      });

      test('acceptIncident sends POST /incidents/{id}/accept with Bearer auth and parses response', () async {
        final fakeStorage = FakeStorageService(testToken);
        http.Request? capturedRequest;

        final mockClient = MockClient((request) async {
          capturedRequest = request;
          return http.Response(
            jsonEncode({
              'id': 'inc-accept-101',
              'title': 'Warehouse Smoke',
              'description': 'Heavy smoke reported',
              'incident_type': 'FIRE',
              'severity': 'CRITICAL',
              'status': 'ASSIGNED',
              'latitude': 21.1900,
              'longitude': 72.8200,
              'address': 'Katargam GIDC',
              'reporter_id': 'user-citizen-1',
              'created_at': '2026-09-29T11:00:00.000Z',
              'updated_at': '2026-09-29T11:05:00.000Z',
            }),
            200,
            headers: {'content-type': 'application/json'},
          );
        });

        final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
        final incidentService = IncidentService(apiClient: apiClient);

        final incident = await incidentService.acceptIncident('inc-accept-101');

        expect(incident.id, 'inc-accept-101');
        expect(incident.status, 'ASSIGNED');
        expect(incident.statusEnum, IncidentStatus.assigned);
        expect(incident.title, 'Warehouse Smoke');

        expect(capturedRequest, isNotNull);
        expect(capturedRequest!.method, 'POST');
        expect(capturedRequest!.url.path, contains('/incidents/inc-accept-101/accept'));
        expect(capturedRequest!.headers['Authorization'], 'Bearer $testToken');
      });

      test('acceptIncident propagates 409 Conflict when incident already accepted', () async {
        final fakeStorage = FakeStorageService(testToken);
        final mockClient = MockClient((request) async {
          return http.Response(
            jsonEncode({
              'detail': 'Cannot accept incident with status \'ASSIGNED\'. Only PENDING incidents can be accepted.',
            }),
            409,
            headers: {'content-type': 'application/json'},
          );
        });

        final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
        final incidentService = IncidentService(apiClient: apiClient);

        await expectLater(
          () => incidentService.acceptIncident('inc-already-assigned'),
          throwsA(
            isA<ApiException>()
                .having((e) => e.statusCode, 'statusCode', 409)
                .having((e) => e.isConflict, 'isConflict', isTrue)
                .having(
                  (e) => e.message,
                  'message',
                  contains('Only PENDING incidents can be accepted'),
                ),
          ),
        );
      });

      test('updateIncidentStatus sends PATCH /incidents/{id}/status with IN_PROGRESS and parses response', () async {
        final fakeStorage = FakeStorageService(testToken);
        http.Request? capturedRequest;

        final mockClient = MockClient((request) async {
          capturedRequest = request;
          final sentBody = jsonDecode(request.body) as Map<String, dynamic>;
          expect(sentBody['status'], 'IN_PROGRESS');

          return http.Response(
            jsonEncode({
              'id': 'inc-status-201',
              'title': 'Chemical Spill',
              'description': 'Acid barrel leaking',
              'incident_type': 'OTHER',
              'severity': 'HIGH',
              'status': 'IN_PROGRESS',
              'latitude': 21.2100,
              'longitude': 72.8600,
              'address': 'Sachin GIDC',
              'reporter_id': 'user-citizen-2',
              'created_at': '2026-09-29T12:00:00.000Z',
              'updated_at': '2026-09-29T12:10:00.000Z',
            }),
            200,
            headers: {'content-type': 'application/json'},
          );
        });

        final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
        final incidentService = IncidentService(apiClient: apiClient);

        final incident = await incidentService.updateIncidentStatus(
          'inc-status-201',
          IncidentStatus.inProgress,
        );

        expect(incident.id, 'inc-status-201');
        expect(incident.status, 'IN_PROGRESS');
        expect(incident.statusEnum, IncidentStatus.inProgress);

        expect(capturedRequest, isNotNull);
        expect(capturedRequest!.method, 'PATCH');
        expect(capturedRequest!.url.path, contains('/incidents/inc-status-201/status'));
        expect(capturedRequest!.headers['Authorization'], 'Bearer $testToken');
        expect(capturedRequest!.headers['Content-Type'], contains('application/json'));

        final body = jsonDecode(capturedRequest!.body) as Map<String, dynamic>;
        expect(body, {'status': 'IN_PROGRESS'});
      });

      test('updateIncidentStatus sends PATCH /incidents/{id}/status with RESOLVED and parses response', () async {
        final fakeStorage = FakeStorageService(testToken);
        http.Request? capturedRequest;

        final mockClient = MockClient((request) async {
          capturedRequest = request;
          final sentBody = jsonDecode(request.body) as Map<String, dynamic>;
          expect(sentBody['status'], 'RESOLVED');

          return http.Response(
            jsonEncode({
              'id': 'inc-status-201',
              'title': 'Chemical Spill',
              'description': 'Acid barrel leaking',
              'incident_type': 'OTHER',
              'severity': 'HIGH',
              'status': 'RESOLVED',
              'latitude': 21.2100,
              'longitude': 72.8600,
              'address': 'Sachin GIDC',
              'reporter_id': 'user-citizen-2',
              'created_at': '2026-09-29T12:00:00.000Z',
              'updated_at': '2026-09-29T12:30:00.000Z',
            }),
            200,
            headers: {'content-type': 'application/json'},
          );
        });

        final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
        final incidentService = IncidentService(apiClient: apiClient);

        final incident = await incidentService.updateIncidentStatus(
          'inc-status-201',
          IncidentStatus.resolved,
        );

        expect(incident.id, 'inc-status-201');
        expect(incident.status, 'RESOLVED');
        expect(incident.statusEnum, IncidentStatus.resolved);
        expect(capturedRequest, isNotNull);
        expect(capturedRequest!.method, 'PATCH');
      });

      test('updateIncidentStatus propagates 400 Bad Request on invalid transition', () async {
        final fakeStorage = FakeStorageService(testToken);
        final mockClient = MockClient((request) async {
          return http.Response(
            jsonEncode({
              'detail': 'Invalid status transition from \'ASSIGNED\' to \'RESOLVED\'',
            }),
            400,
            headers: {'content-type': 'application/json'},
          );
        });

        final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
        final incidentService = IncidentService(apiClient: apiClient);

        await expectLater(
          () => incidentService.updateIncidentStatus(
            'inc-status-invalid',
            IncidentStatus.resolved,
          ),
          throwsA(
            isA<ApiException>()
                .having((e) => e.statusCode, 'statusCode', 400)
                .having(
                  (e) => e.message,
                  'message',
                  contains('Invalid status transition'),
                ),
          ),
        );
      });

      test('getMyAssignedIncidents sends GET /incidents/assigned/me with Bearer auth and parses response', () async {
        final fakeStorage = FakeStorageService(testToken);
        http.Request? capturedRequest;

        final mockClient = MockClient((request) async {
          capturedRequest = request;
          return http.Response(
            jsonEncode([
              {
                'id': 'inc-assigned-1',
                'title': 'Building Collapse Alert',
                'description': 'Partial wall collapse near station',
                'incident_type': 'BUILDING_COLLAPSE',
                'severity': 'CRITICAL',
                'status': 'ASSIGNED',
                'latitude': 21.2000,
                'longitude': 72.8500,
                'address': 'Station Road',
                'reporter_id': 'user-cit-10',
                'created_at': '2026-09-29T14:00:00.000Z',
              },
            ]),
            200,
            headers: {'content-type': 'application/json'},
          );
        });

        final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
        final incidentService = IncidentService(apiClient: apiClient);

        final incidents = await incidentService.getMyAssignedIncidents();

        expect(incidents.length, 1);
        expect(incidents[0].id, 'inc-assigned-1');
        expect(incidents[0].title, 'Building Collapse Alert');
        expect(incidents[0].status, 'ASSIGNED');

        expect(capturedRequest, isNotNull);
        expect(capturedRequest!.method, 'GET');
        expect(capturedRequest!.url.path, contains('/incidents/assigned/me'));
        expect(capturedRequest!.headers['Authorization'], 'Bearer $testToken');
      });

      test('getMyAssignedIncidents propagates 403 Forbidden when called by non-volunteer', () async {
        final fakeStorage = FakeStorageService(testToken);
        final mockClient = MockClient((request) async {
          return http.Response(
            jsonEncode({'detail': 'Operation not permitted for role \'CITIZEN\''}),
            403,
            headers: {'content-type': 'application/json'},
          );
        });

        final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
        final incidentService = IncidentService(apiClient: apiClient);

        await expectLater(
          () => incidentService.getMyAssignedIncidents(),
          throwsA(
            isA<ApiException>()
                .having((e) => e.statusCode, 'statusCode', 403)
                .having((e) => e.isForbidden, 'isForbidden', isTrue)
                .having(
                  (e) => e.message,
                  'message',
                  contains('Operation not permitted for role \'CITIZEN\''),
                ),
          ),
        );
      });
    });

    group('AI Severity Analysis Preview Tests', () {
      test('analyzeSeverityPreview calls POST /incidents/analyze-severity and returns preview', () async {
        final fakeStorage = FakeStorageService(testToken);
        http.Request? capturedRequest;

        final mockClient = MockClient((request) async {
          capturedRequest = request;
          return http.Response(
            jsonEncode({
              'suggested_severity': 'HIGH',
              'confidence': 0.85,
              'reasoning': 'Fire spreading to adjacent structures',
              'factors': ['fire_spread', 'structural_threat'],
              'source': 'RULE_BASED',
            }),
            200,
            headers: {'content-type': 'application/json'},
          );
        });

        final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
        final incidentService = IncidentService(apiClient: apiClient);

        final result = await incidentService.analyzeSeverityPreview(
          title: 'Fire in apartment',
          description: 'Flames spreading quickly',
          incidentType: 'FIRE',
        );

        expect(result, isNotNull);
        expect(result!.suggestedSeverity, 'HIGH');
        expect(result.confidence, 0.85);
        expect(result.factors, contains('fire_spread'));

        expect(capturedRequest, isNotNull);
        expect(capturedRequest!.method, 'POST');
        expect(capturedRequest!.url.path, contains('/incidents/analyze-severity'));
      });

      test('analyzeSeverityPreview handles server error non-blockingly returning null', () async {
        final fakeStorage = FakeStorageService(testToken);
        final mockClient = MockClient((request) async {
          return http.Response(
            jsonEncode({'detail': 'Internal server error'}),
            500,
            headers: {'content-type': 'application/json'},
          );
        });

        final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
        final incidentService = IncidentService(apiClient: apiClient);

        final result = await incidentService.analyzeSeverityPreview(
          title: 'Unknown disturbance',
        );

        expect(result, isNull);
      });
    });
  });
}

