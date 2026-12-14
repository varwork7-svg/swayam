import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:mobile/core/network/api_client.dart';
import 'package:mobile/core/storage/storage_service.dart';
import 'package:mobile/screens/contacts/contact_form_screen.dart';
import 'package:mobile/screens/contacts/contacts_screen.dart';
import 'package:mobile/screens/home/home_screen.dart';
import 'package:mobile/services/auth_service.dart';
import 'package:mobile/services/contact_service.dart';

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
  group('Step 8.4 Widget Tests', () {
    testWidgets('Contacts screen renders empty state when no contacts found', (tester) async {
      final mockClient = MockClient((request) async {
        return http.Response('[]', 200, headers: {'content-type': 'application/json'});
      });
      final fakeStorage = FakeStorageService('test_token');
      final contactService = ContactService(
        apiClient: ApiClient(client: mockClient, storageService: fakeStorage),
      );

      await tester.pumpWidget(
        MaterialApp(
          home: ContactsScreen(contactService: contactService),
        ),
      );

      // Initially shows progress indicator
      expect(find.byType(CircularProgressIndicator), findsOneWidget);

      await tester.pumpAndSettle();

      // Empty state visible
      expect(find.text('No Emergency Contacts'), findsOneWidget);
      expect(
        find.text('Add family, friends, or doctors who should be contacted during an emergency.'),
        findsOneWidget,
      );
      expect(find.text('Add First Contact'), findsOneWidget);
      expect(find.text('Add Contact'), findsOneWidget);
    });

    testWidgets('Contacts screen displays contact details accurately', (tester) async {
      final mockClient = MockClient((request) async {
        return http.Response(
          jsonEncode([
            {
              'id': 'contact-uuid-1',
              'user_id': 'user-uuid-1',
              'name': 'Jane Doe',
              'phone_number': '+919876543210',
              'relationship': 'Mother',
              'created_at': '2026-09-26T16:21:00.000Z',
              'updated_at': '2026-09-26T16:21:00.000Z',
            }
          ]),
          200,
          headers: {'content-type': 'application/json'},
        );
      });
      final fakeStorage = FakeStorageService('test_token');
      final contactService = ContactService(
        apiClient: ApiClient(client: mockClient, storageService: fakeStorage),
      );

      await tester.pumpWidget(
        MaterialApp(
          home: ContactsScreen(contactService: contactService),
        ),
      );

      await tester.pumpAndSettle();

      expect(find.text('Jane Doe'), findsOneWidget);
      expect(find.text('+919876543210'), findsOneWidget);
      expect(find.text('Mother'), findsOneWidget);
      expect(find.byIcon(Icons.edit_outlined), findsOneWidget);
      expect(find.byIcon(Icons.delete_outline), findsOneWidget);
    });

    testWidgets('Contact form screen renders correctly in create mode', (tester) async {
      await tester.pumpWidget(
        const MaterialApp(
          home: ContactFormScreen(),
        ),
      );

      expect(find.text('Add Emergency Contact'), findsOneWidget);
      expect(find.text('Contact Name *'), findsOneWidget);
      expect(find.text('Phone Number *'), findsOneWidget);
      expect(find.text('Relationship (Optional)'), findsOneWidget);
      expect(find.text('Save Contact'), findsOneWidget);
    });

    testWidgets('Home screen displays the main dashboard sections', (tester) async {
      final mockClient = MockClient((request) async {
        return http.Response(
          jsonEncode({
            'id': 'user-1',
            'full_name': 'Aarav Patel',
            'phone_number': '+919876543210',
            'email': null,
            'role': 'CITIZEN',
            'is_active': true,
            'created_at': '2026-09-26T16:20:00.000Z',
            'updated_at': '2026-09-26T16:20:00.000Z',
          }),
          200,
          headers: {'content-type': 'application/json'},
        );
      });
      final fakeStorage = FakeStorageService('test_token');
      final authService = AuthService(
        apiClient: ApiClient(client: mockClient, storageService: fakeStorage),
        storageService: fakeStorage,
      );

      await tester.pumpWidget(
        MaterialApp(
          home: HomeScreen(authService: authService),
          routes: {
            '/contacts': (context) => const Scaffold(body: Text('Contacts Route Mock')),
            '/profile': (context) => const Scaffold(body: Text('Profile Route Mock')),
          },
        ),
      );

      await tester.pumpAndSettle();

      expect(find.text('SWAYAM'), findsOneWidget);
      expect(find.text('Hello, Aarav'), findsOneWidget);
      expect(find.text('EMERGENCY SOS'), findsOneWidget);
      expect(find.text('TRIGGER SOS'), findsOneWidget);
      expect(find.text('Emergency Services & Tools'), findsOneWidget);
      expect(find.text('Emergency Contacts'), findsOneWidget);
      expect(find.text('Report Incident'), findsOneWidget);
      expect(find.text('Incident History'), findsOneWidget);
      expect(find.text('User Profile & Settings'), findsOneWidget);
    });
  });
}
