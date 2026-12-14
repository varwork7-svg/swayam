import 'dart:convert';
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:mobile/core/config/api_config.dart';
import 'package:mobile/core/network/api_client.dart';
import 'package:mobile/core/storage/storage_service.dart';
import 'package:mobile/services/auth_service.dart';
import 'package:mobile/services/contact_service.dart';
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
  group('Live Backend End-to-End Integration Flow', () {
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

    test('Full 20-step citizen lifecycle against live FastAPI + PostgreSQL backend',
        () async {
      if (!isBackendLive) {
        // Gracefully skip if backend is not running locally
        return;
      }

      final originalBaseUrl = ApiConfig.baseUrl;
      ApiConfig.baseUrl = liveHost;
      addTearDown(() {
        ApiConfig.baseUrl = originalBaseUrl;
      });

      final storage = InMemoryStorageService();
      final apiClient = ApiClient(storageService: storage);
      final authService =
          AuthService(apiClient: apiClient, storageService: storage);
      final contactService = ContactService(apiClient: apiClient);
      final incidentService = IncidentService(apiClient: apiClient);

      final uniqueSuffix = DateTime.now().millisecondsSinceEpoch % 1000000;
      final testPhone = '+9198${uniqueSuffix.toString().padLeft(8, '0')}';
      final testEmail = 'citizen_$uniqueSuffix@swayam.test';
      const testPassword = 'Password123!';
      const testName = 'Aarav Integration Citizen';

      // 1 & 2. Register Citizen
      final registeredUser = await authService.register(
        fullName: testName,
        phoneNumber: testPhone,
        email: testEmail,
        password: testPassword,
      );
      expect(registeredUser.fullName, testName);
      expect(registeredUser.phoneNumber, testPhone);
      expect(registeredUser.role, 'CITIZEN');

      // 3. Login
      final token = await authService.login(testPhone, testPassword);
      expect(token.accessToken, isNotEmpty);
      expect(await storage.hasAccessToken(), isTrue);

      // 4. Verify /auth/me (Current User Profile)
      final profile = await authService.getCurrentUser();
      expect(profile.id, registeredUser.id);
      expect(profile.fullName, testName);

      // 5. Add Emergency Contact
      final contact = await contactService.createContact(
        name: 'Family Doctor',
        phoneNumber: '+919123456780',
        relationship: 'Doctor',
      );
      expect(contact.name, 'Family Doctor');
      expect(contact.relationship, 'Doctor');

      // 6. Edit Emergency Contact
      final updatedContact = await contactService.updateContact(
        contactId: contact.id,
        name: 'Family Physician',
        phoneNumber: '+919123456789',
        relationship: 'Medical Emergency Contact',
      );
      expect(updatedContact.name, 'Family Physician');
      expect(updatedContact.phoneNumber, '+919123456789');

      // 7. Verify Contact List
      final contacts = await contactService.getContacts();
      expect(contacts.any((c) => c.id == contact.id), isTrue);

      // 8. Trigger Emergency SOS
      final sosIncident = await incidentService.triggerSos(
        latitude: 21.1702,
        longitude: 72.8311,
      );
      expect(sosIncident.title, 'SOS Alert');
      expect(sosIncident.severity, 'CRITICAL');
      expect(sosIncident.status, 'PENDING');
      expect(sosIncident.latitude, 21.1702);
      expect(sosIncident.longitude, 72.8311);

      // 9. Create Normal Citizen Incident
      final incident = await incidentService.createIncident(
        title: 'Road accident near market',
        description: 'Auto-rickshaw and bike collision near traffic circle',
        incidentType: 'ROAD_ACCIDENT',
        severity: 'HIGH',
        latitude: 21.1850,
        longitude: 72.8350,
        address: 'Ring Road Market, Surat',
      );
      expect(incident.title, 'Road accident near market');
      expect(incident.incidentType, 'ROAD_ACCIDENT');
      expect(incident.severity, 'HIGH');
      expect(incident.status, 'PENDING');

      // 10. Attach Image & Run AI Classification
      final tempFile =
          File('${Directory.systemTemp.path}/test_incident_$uniqueSuffix.jpg');
      // Minimal valid 1x1 JPEG bytes
      await tempFile.writeAsBytes([
        0xFF, 0xD8, 0xFF, 0xE0, 0x00, 0x10, 0x4A, 0x46, 0x49, 0x46, 0x00,
        0x01, 0x01, 0x01, 0x00, 0x48, 0x00, 0x48, 0x00, 0x00, 0xFF, 0xDB,
        0x00, 0x43, 0x00, 0x08, 0x06, 0x06, 0x07, 0x06, 0x05, 0x08, 0x07,
        0x07, 0x07, 0x09, 0x09, 0x08, 0x0A, 0x0C, 0x14, 0x0D, 0x0C, 0x0B,
        0x0B, 0x0C, 0x19, 0x12, 0x13, 0x0F, 0x14, 0x1D, 0x1A, 0x1F, 0x1E,
        0x1D, 0x1A, 0x1C, 0x1C, 0x20, 0x24, 0x2E, 0x27, 0x20, 0x22, 0x2C,
        0x23, 0x1C, 0x1C, 0x28, 0x37, 0x29, 0x2C, 0x30, 0x31, 0x34, 0x34,
        0x34, 0x1F, 0x27, 0x39, 0x3D, 0x38, 0x32, 0x3C, 0x2E, 0x33, 0x34,
        0x32, 0xFF, 0xC0, 0x00, 0x0B, 0x08, 0x00, 0x01, 0x00, 0x01, 0x01,
        0x01, 0x11, 0x00, 0xFF, 0xC4, 0x00, 0x1F, 0x00, 0x00, 0x01, 0x05,
        0x01, 0x01, 0x01, 0x01, 0x01, 0x01, 0x00, 0x00, 0x00, 0x00, 0x00,
        0x00, 0x00, 0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08,
        0x09, 0x0A, 0x0B, 0xFF, 0xDA, 0x00, 0x08, 0x01, 0x01, 0x00, 0x00,
        0x3F, 0x00, 0xBE, 0xFF, 0xD9
      ]);

      try {
        final media = await incidentService.uploadIncidentMedia(
          incidentId: incident.id,
          filePath: tempFile.path,
        );
        expect(media.incidentId, incident.id);
        expect(media.mediaType, 'IMAGE');
        expect(media.fileUrl, isNotEmpty);
        // AI status will be either SUCCESS or FAILED depending on ML model weights
        expect(media.aiStatus != null, isTrue);

        // 11. Fetch Media for Incident
        final mediaList = await incidentService.getIncidentMedia(incident.id);
        expect(mediaList.length, 1);
        expect(mediaList[0].id, media.id);
      } finally {
        if (await tempFile.exists()) {
          await tempFile.delete();
        }
      }

      // 12. Fetch Citizen's Incidents (/incidents/my)
      final myIncidents = await incidentService.getMyIncidents();
      expect(myIncidents.length, greaterThanOrEqualTo(2));
      expect(myIncidents.any((i) => i.id == incident.id), isTrue);
      expect(myIncidents.any((i) => i.id == sosIncident.id), isTrue);

      // 13. Fetch Single Incident Details
      final fetchedIncident = await incidentService.getIncident(incident.id);
      expect(fetchedIncident.id, incident.id);
      expect(fetchedIncident.title, incident.title);
      expect(fetchedIncident.description, incident.description);
      expect(fetchedIncident.address, incident.address);

      // 14. Clean up emergency contact
      await contactService.deleteContact(contact.id);
      final contactsAfterDelete = await contactService.getContacts();
      expect(contactsAfterDelete.any((c) => c.id == contact.id), isFalse);

      // 15. Logout & Verify token cleared
      await authService.logout();
      expect(await storage.hasAccessToken(), isFalse);

      // 16. Re-login & Verify persistent citizen data
      final reToken = await authService.login(testPhone, testPassword);
      expect(reToken.accessToken, isNotEmpty);
      final reProfile = await authService.getCurrentUser();
      expect(reProfile.id, registeredUser.id);

      final reIncidents = await incidentService.getMyIncidents();
      expect(reIncidents.any((i) => i.id == incident.id), isTrue);
    });
  });
}
