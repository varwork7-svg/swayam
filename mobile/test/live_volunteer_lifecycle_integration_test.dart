import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:mobile/core/config/api_config.dart';
import 'package:mobile/core/network/api_client.dart';
import 'package:mobile/core/storage/storage_service.dart';
import 'package:mobile/models/incident.dart';
import 'package:mobile/services/auth_service.dart';
import 'package:mobile/services/incident_service.dart';

class InMemoryStorageService implements StorageService {
  String? _token;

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
  group('Step 9.6 Live Volunteer ↔ Backend Lifecycle Integration Flow', () {
    const liveHost = 'http://127.0.0.1:8000';
    bool isBackendLive = false;

    setUpAll(() async {
      try {
        final client = http.Client();
        final response = await client
            .get(Uri.parse('$liveHost/api/v1/health'))
            .timeout(const Duration(seconds: 2));
        if (response.statusCode == 200) {
          final data = jsonDecode(response.body);
          if (data['status'] == 'ok') {
            isBackendLive = true;
          }
        }
      } catch (_) {
        isBackendLive = false;
      }
    });

    test('Complete end-to-end volunteer flow against live FastAPI + PostgreSQL backend', () async {
      if (!isBackendLive) {
        // Skip gracefully if live backend is unavailable
        return;
      }

      final originalBaseUrl = ApiConfig.baseUrl;
      ApiConfig.baseUrl = liveHost;
      addTearDown(() {
        ApiConfig.baseUrl = originalBaseUrl;
      });

      final uniqueSuffix = DateTime.now().millisecondsSinceEpoch % 1000000;

      // ==========================================
      // Step A: Setup Citizen & Create Test Incident
      // ==========================================
      final citizenStorage = InMemoryStorageService();
      final citizenApiClient = ApiClient(storageService: citizenStorage);
      final citizenAuthService = AuthService(
        apiClient: citizenApiClient,
        storageService: citizenStorage,
      );
      final citizenIncidentService = IncidentService(
        apiClient: citizenApiClient,
      );

      final citizenPhone = '+9197${uniqueSuffix.toString().padLeft(8, '0')}';
      final citizenEmail = 'cit_step96_$uniqueSuffix@swayam.test';
      const citizenPassword = 'Password123!';

      await citizenAuthService.register(
        fullName: 'Citizen Reporter 9.6',
        phoneNumber: citizenPhone,
        email: citizenEmail,
        password: citizenPassword,
        role: 'CITIZEN',
      );

      final citizenLogin = await citizenAuthService.login(
        citizenPhone,
        citizenPassword,
      );
      expect(citizenLogin.accessToken, isNotEmpty);

      final createdIncident = await citizenIncidentService.createIncident(
        title: 'Emergency Flood in Underpass $uniqueSuffix',
        description: 'Severe waterlogging with submerged cars requiring volunteer rescue',
        incidentType: 'FLOOD',
        severity: 'HIGH',
        latitude: 21.1702,
        longitude: 72.8311,
        address: 'Majura Gate Underpass, Surat',
      );
      expect(createdIncident.id, isNotEmpty);
      expect(createdIncident.status, 'PENDING');
      expect(createdIncident.statusEnum, IncidentStatus.pending);

      // ==========================================
      // Step B: Volunteer Registration & Login
      // ==========================================
      final volunteerStorage = InMemoryStorageService();
      final volunteerApiClient = ApiClient(storageService: volunteerStorage);
      final volunteerAuthService = AuthService(
        apiClient: volunteerApiClient,
        storageService: volunteerStorage,
      );
      final volunteerIncidentService = IncidentService(
        apiClient: volunteerApiClient,
      );

      final volunteerPhone = '+9196${uniqueSuffix.toString().padLeft(8, '0')}';
      final volunteerEmail = 'vol_step96_$uniqueSuffix@swayam.test';
      const volunteerPassword = 'Password123!';
      const volunteerName = 'Priya Volunteer 9.6';

      final registeredVolunteer = await volunteerAuthService.register(
        fullName: volunteerName,
        phoneNumber: volunteerPhone,
        email: volunteerEmail,
        password: volunteerPassword,
        role: 'VOLUNTEER',
      );
      expect(registeredVolunteer.role, 'VOLUNTEER');

      final volunteerToken = await volunteerAuthService.login(
        volunteerPhone,
        volunteerPassword,
      );
      expect(volunteerToken.accessToken, isNotEmpty);
      expect(await volunteerStorage.hasAccessToken(), isTrue);

      final volunteerProfile = await volunteerAuthService.getCurrentUser();
      expect(volunteerProfile.role, 'VOLUNTEER');
      expect(volunteerProfile.fullName, volunteerName);

      // ==========================================
      // Step C: Load Pending Incidents (GET /incidents?status=PENDING)
      // ==========================================
      final pendingIncidents = await volunteerIncidentService
          .getPendingIncidents();
      expect(pendingIncidents, isNotEmpty);
      expect(
        pendingIncidents.any((i) => i.id == createdIncident.id),
        isTrue,
        reason: 'Pending list must include the newly reported incident',
      );

      // ==========================================
      // Step D: Open Incident Details (GET /incidents/{id})
      // ==========================================
      final fetchedIncident = await volunteerIncidentService.getIncident(
        createdIncident.id,
      );
      expect(fetchedIncident.id, createdIncident.id);
      expect(fetchedIncident.title, createdIncident.title);
      expect(fetchedIncident.status, 'PENDING');

      // ==========================================
      // Step E: Accept Incident (POST /incidents/{id}/accept)
      // ==========================================
      final acceptedIncident = await volunteerIncidentService.acceptIncident(
        createdIncident.id,
      );
      expect(acceptedIncident.id, createdIncident.id);
      expect(acceptedIncident.status, 'ASSIGNED');
      expect(acceptedIncident.statusEnum, IncidentStatus.assigned);

      // Re-fetching pending list must NOT include the accepted incident
      final pendingAfterAccept = await volunteerIncidentService
          .getPendingIncidents();
      expect(
        pendingAfterAccept.any((i) => i.id == createdIncident.id),
        isFalse,
        reason: 'Assigned incident must not appear in pending feed',
      );

      // Duplicate accept must be rejected (409 Conflict)
      expect(
        () => volunteerIncidentService.acceptIncident(createdIncident.id),
        throwsA(
          isA<ApiException>().having((e) => e.statusCode, 'statusCode', 409),
        ),
      );

      // ==========================================
      // Step F: Start Response (PATCH /incidents/{id}/status -> IN_PROGRESS)
      // ==========================================
      final inProgressIncident = await volunteerIncidentService
          .updateIncidentStatus(createdIncident.id, IncidentStatus.inProgress);
      expect(inProgressIncident.id, createdIncident.id);
      expect(inProgressIncident.status, 'IN_PROGRESS');
      expect(inProgressIncident.statusEnum, IncidentStatus.inProgress);

      // Invalid transition (e.g. IN_PROGRESS -> PENDING) must be rejected (400 Bad Request)
      expect(
        () => volunteerIncidentService.updateIncidentStatus(
          createdIncident.id,
          IncidentStatus.pending,
        ),
        throwsA(
          isA<ApiException>().having((e) => e.statusCode, 'statusCode', 400),
        ),
      );

      // ==========================================
      // Step G: Resolve Incident (PATCH /incidents/{id}/status -> RESOLVED)
      // ==========================================
      final resolvedIncident = await volunteerIncidentService
          .updateIncidentStatus(createdIncident.id, IncidentStatus.resolved);
      expect(resolvedIncident.id, createdIncident.id);
      expect(resolvedIncident.status, 'RESOLVED');
      expect(resolvedIncident.statusEnum, IncidentStatus.resolved);

      // Further transition from RESOLVED must be rejected (400 Bad Request)
      expect(
        () => volunteerIncidentService.updateIncidentStatus(
          createdIncident.id,
          IncidentStatus.inProgress,
        ),
        throwsA(
          isA<ApiException>().having((e) => e.statusCode, 'statusCode', 400),
        ),
      );

      // ==========================================
      // Step H: My Assigned Incidents (GET /incidents/assigned/me)
      // ==========================================
      final assignedIncidents = await volunteerIncidentService
          .getMyAssignedIncidents();
      expect(assignedIncidents, isNotEmpty);
      final myIncident = assignedIncidents.firstWhere(
        (i) => i.id == createdIncident.id,
      );
      expect(myIncident.status, 'RESOLVED');
      expect(myIncident.title, createdIncident.title);
      expect(myIncident.severity, 'HIGH');
      expect(myIncident.incidentType, 'FLOOD');

      // ==========================================
      // Step I: Authorization Boundaries Verification
      // ==========================================
      // 1. Citizen cannot accept incidents (403 Forbidden)
      final otherIncident = await citizenIncidentService.createIncident(
        title: 'Minor Incident for Auth Test $uniqueSuffix',
        latitude: 21.1800,
        longitude: 72.8400,
      );

      expect(
        () => citizenIncidentService.acceptIncident(otherIncident.id),
        throwsA(
          isA<ApiException>().having((e) => e.statusCode, 'statusCode', 403),
        ),
      );

      // 2. Citizen cannot access /incidents/assigned/me (403 Forbidden)
      expect(
        () => citizenIncidentService.getMyAssignedIncidents(),
        throwsA(
          isA<ApiException>().having((e) => e.statusCode, 'statusCode', 403),
        ),
      );

      // 3. Unauthenticated request rejected (401 Unauthorized)
      final unauthClient = ApiClient(storageService: InMemoryStorageService());
      final unauthIncidentService = IncidentService(apiClient: unauthClient);

      expect(
        () => unauthIncidentService.getMyAssignedIncidents(),
        throwsA(
          isA<ApiException>().having((e) => e.statusCode, 'statusCode', 401),
        ),
      );
    });
  });
}
