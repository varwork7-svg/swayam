import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:mobile/core/network/api_client.dart';
import 'package:mobile/core/storage/storage_service.dart';
import 'package:mobile/screens/auth/register_screen.dart';
import 'package:mobile/services/auth_service.dart';

class FakeStorageService implements StorageService {
  String? _token;

  FakeStorageService([this._token]);

  @override
  Future<void> saveAccessToken(String token) async => _token = token;

  @override
  Future<String?> getAccessToken() async => _token;

  @override
  Future<void> deleteAccessToken() async => _token = null;

  @override
  Future<bool> hasAccessToken() async => _token != null && _token!.isNotEmpty;
}

void main() {
  group('RegisterScreen Role Selection & Registration Widget Tests', () {
    void setupScreenSize(WidgetTester tester) {
      tester.view.physicalSize = const Size(800, 1600);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });
    }

    Future<void> pumpRegisterScreen(
      WidgetTester tester,
      AuthService authService,
    ) async {
      setupScreenSize(tester);
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: Builder(
              builder: (context) => ElevatedButton(
                onPressed: () => Navigator.push(
                  context,
                  MaterialPageRoute(
                    builder: (_) => RegisterScreen(authService: authService),
                  ),
                ),
                child: const Text('Open Register'),
              ),
            ),
          ),
        ),
      );

      await tester.tap(find.text('Open Register'));
      await tester.pumpAndSettle();
    }

    testWidgets('A. Citizen role is selected by default and Admin is not displayed', (tester) async {
      final fakeStorage = FakeStorageService();
      final mockClient = MockClient((request) async => http.Response('{}', 200));
      final authService = AuthService(
        apiClient: ApiClient(client: mockClient, storageService: fakeStorage),
        storageService: fakeStorage,
      );

      await pumpRegisterScreen(tester, authService);

      // Verify header and title
      expect(find.text('Create Account'), findsWidgets);

      // Verify role selection UI elements exist
      expect(find.text('I am registering as *'), findsOneWidget);
      expect(find.text('Citizen'), findsOneWidget);
      expect(find.text('Volunteer Responder'), findsOneWidget);

      // Verify Citizen is selected by default via SegmentedButton
      final segmentedButtonFinder = find.byKey(const Key('role_segmented_button'));
      expect(segmentedButtonFinder, findsOneWidget);
      final segmentedButton = tester.widget<SegmentedButton<String>>(segmentedButtonFinder);
      expect(segmentedButton.selected, contains('CITIZEN'));
      expect(segmentedButton.selected, isNot(contains('VOLUNTEER')));

      // Verify explanatory text for Citizen is shown
      expect(
        find.text('Citizens can report incidents, request emergency assistance, and trigger SOS.'),
        findsOneWidget,
      );

      // Verify ADMIN does NOT appear anywhere in the registration UI
      expect(find.textContaining('Admin', findRichText: true), findsNothing);
      expect(find.textContaining('ADMIN', findRichText: true), findsNothing);
    });

    testWidgets('B. Citizen registration sends role = CITIZEN to backend', (tester) async {
      final fakeStorage = FakeStorageService();
      http.Request? capturedRequest;

      final mockClient = MockClient((request) async {
        capturedRequest = request;
        return http.Response(
          jsonEncode({
            'id': 'citizen-uuid-1',
            'full_name': 'Jane Citizen',
            'phone_number': '+919876543210',
            'email': 'jane@example.com',
            'role': 'CITIZEN',
            'is_active': true,
            'created_at': '2026-10-03T10:00:00.000Z',
            'updated_at': '2026-10-03T10:00:00.000Z',
          }),
          201,
          headers: {'content-type': 'application/json'},
        );
      });

      final authService = AuthService(
        apiClient: ApiClient(client: mockClient, storageService: fakeStorage),
        storageService: fakeStorage,
      );

      await pumpRegisterScreen(tester, authService);

      // Fill in all valid fields while keeping default Citizen selection
      await tester.enterText(
        find.widgetWithText(TextFormField, 'Full Name *'),
        'Jane Citizen',
      );
      await tester.enterText(
        find.widgetWithText(TextFormField, 'Phone Number *'),
        '+919876543210',
      );
      await tester.enterText(
        find.widgetWithText(TextFormField, 'Email Address (Optional)'),
        'jane@example.com',
      );
      await tester.enterText(
        find.widgetWithText(TextFormField, 'Password *'),
        'SecurePassword123!',
      );
      await tester.enterText(
        find.widgetWithText(TextFormField, 'Confirm Password *'),
        'SecurePassword123!',
      );

      // Scroll to button if needed and submit registration
      final submitButton = find.widgetWithText(ElevatedButton, 'Create Account');
      await tester.ensureVisible(submitButton);
      await tester.tap(submitButton);
      await tester.pumpAndSettle();

      // Verify request payload was transmitted with role = CITIZEN
      expect(capturedRequest, isNotNull);
      expect(capturedRequest!.url.path, contains('/auth/register'));
      final requestJson = jsonDecode(capturedRequest!.body) as Map<String, dynamic>;
      expect(requestJson['full_name'], 'Jane Citizen');
      expect(requestJson['phone_number'], '+919876543210');
      expect(requestJson['email'], 'jane@example.com');
      expect(requestJson['password'], 'SecurePassword123!');
      expect(requestJson['role'], 'CITIZEN');

      // Verify screen popped and returned to previous screen with SnackBar
      expect(find.byType(RegisterScreen), findsNothing);
      expect(find.text('Registration successful! Please sign in.'), findsOneWidget);
    });

    testWidgets('C. Volunteer Responder role can be selected', (tester) async {
      final fakeStorage = FakeStorageService();
      final mockClient = MockClient((request) async => http.Response('{}', 200));
      final authService = AuthService(
        apiClient: ApiClient(client: mockClient, storageService: fakeStorage),
        storageService: fakeStorage,
      );

      await pumpRegisterScreen(tester, authService);

      // Initially Citizen
      final segmentedButtonFinder = find.byKey(const Key('role_segmented_button'));
      var segmentedButton = tester.widget<SegmentedButton<String>>(segmentedButtonFinder);
      expect(segmentedButton.selected, contains('CITIZEN'));

      // Tap Volunteer Responder segment
      await tester.tap(find.text('Volunteer Responder'));
      await tester.pumpAndSettle();

      // Verify Volunteer Responder is now selected
      segmentedButton = tester.widget<SegmentedButton<String>>(segmentedButtonFinder);
      expect(segmentedButton.selected, contains('VOLUNTEER'));
      expect(segmentedButton.selected, isNot(contains('CITIZEN')));

      // Verify explanatory text updates for Volunteer Responder
      expect(
        find.text('Volunteers receive and respond to nearby emergency incidents.'),
        findsOneWidget,
      );

      // Tap back to Citizen
      await tester.tap(find.text('Citizen'));
      await tester.pumpAndSettle();

      segmentedButton = tester.widget<SegmentedButton<String>>(segmentedButtonFinder);
      expect(segmentedButton.selected, contains('CITIZEN'));
      expect(
        find.text('Citizens can report incidents, request emergency assistance, and trigger SOS.'),
        findsOneWidget,
      );
    });

    testWidgets('D. Volunteer registration sends role = VOLUNTEER to backend', (tester) async {
      final fakeStorage = FakeStorageService();
      http.Request? capturedRequest;

      final mockClient = MockClient((request) async {
        capturedRequest = request;
        return http.Response(
          jsonEncode({
            'id': 'volunteer-uuid-1',
            'full_name': 'Sarah Responder',
            'phone_number': '+919876543222',
            'email': 'sarah@example.com',
            'role': 'VOLUNTEER',
            'is_active': true,
            'created_at': '2026-10-03T10:00:00.000Z',
            'updated_at': '2026-10-03T10:00:00.000Z',
          }),
          201,
          headers: {'content-type': 'application/json'},
        );
      });

      final authService = AuthService(
        apiClient: ApiClient(client: mockClient, storageService: fakeStorage),
        storageService: fakeStorage,
      );

      await pumpRegisterScreen(tester, authService);

      // Select Volunteer Responder role
      await tester.tap(find.text('Volunteer Responder'));
      await tester.pumpAndSettle();

      // Fill in details
      await tester.enterText(
        find.widgetWithText(TextFormField, 'Full Name *'),
        'Sarah Responder',
      );
      await tester.enterText(
        find.widgetWithText(TextFormField, 'Phone Number *'),
        '+919876543222',
      );
      await tester.enterText(
        find.widgetWithText(TextFormField, 'Email Address (Optional)'),
        'sarah@example.com',
      );
      await tester.enterText(
        find.widgetWithText(TextFormField, 'Password *'),
        'VolunteerPassword123!',
      );
      await tester.enterText(
        find.widgetWithText(TextFormField, 'Confirm Password *'),
        'VolunteerPassword123!',
      );

      // Submit registration
      final submitButton = find.widgetWithText(ElevatedButton, 'Create Account');
      await tester.ensureVisible(submitButton);
      await tester.tap(submitButton);
      await tester.pumpAndSettle();

      // Verify request payload was transmitted with role = VOLUNTEER
      expect(capturedRequest, isNotNull);
      expect(capturedRequest!.url.path, contains('/auth/register'));
      final requestJson = jsonDecode(capturedRequest!.body) as Map<String, dynamic>;
      expect(requestJson['full_name'], 'Sarah Responder');
      expect(requestJson['phone_number'], '+919876543222');
      expect(requestJson['email'], 'sarah@example.com');
      expect(requestJson['password'], 'VolunteerPassword123!');
      expect(requestJson['role'], 'VOLUNTEER');

      // Verify screen popped and returned to previous screen with SnackBar
      expect(find.byType(RegisterScreen), findsNothing);
      expect(find.text('Registration successful! Please sign in.'), findsOneWidget);
    });

    testWidgets('E. Form validation prevents submission with invalid fields', (tester) async {
      final fakeStorage = FakeStorageService();
      bool requestMade = false;

      final mockClient = MockClient((request) async {
        requestMade = true;
        return http.Response('{}', 200);
      });

      final authService = AuthService(
        apiClient: ApiClient(client: mockClient, storageService: fakeStorage),
        storageService: fakeStorage,
      );

      await pumpRegisterScreen(tester, authService);

      // 1. Submit empty form
      final submitButton = find.widgetWithText(ElevatedButton, 'Create Account');
      await tester.ensureVisible(submitButton);
      await tester.tap(submitButton);
      await tester.pumpAndSettle();

      expect(find.text('Please enter your full name'), findsOneWidget);
      expect(find.text('Please enter your phone number'), findsOneWidget);
      expect(find.text('Please enter a password'), findsOneWidget);
      expect(find.text('Please confirm your password'), findsOneWidget);
      expect(requestMade, isFalse);

      // 2. Short password validation (< 8 chars)
      await tester.enterText(
        find.widgetWithText(TextFormField, 'Full Name *'),
        'Test User',
      );
      await tester.enterText(
        find.widgetWithText(TextFormField, 'Phone Number *'),
        '+919876543210',
      );
      await tester.enterText(
        find.widgetWithText(TextFormField, 'Password *'),
        'short',
      );
      await tester.enterText(
        find.widgetWithText(TextFormField, 'Confirm Password *'),
        'short',
      );

      await tester.ensureVisible(submitButton);
      await tester.tap(submitButton);
      await tester.pumpAndSettle();

      expect(find.text('Password must be at least 8 characters'), findsOneWidget);
      expect(requestMade, isFalse);

      // 3. Password mismatch validation
      await tester.enterText(
        find.widgetWithText(TextFormField, 'Password *'),
        'ValidPassword123!',
      );
      await tester.enterText(
        find.widgetWithText(TextFormField, 'Confirm Password *'),
        'DifferentPassword123!',
      );

      await tester.ensureVisible(submitButton);
      await tester.tap(submitButton);
      await tester.pumpAndSettle();

      expect(find.text('Passwords do not match'), findsOneWidget);
      expect(requestMade, isFalse);
    });

    testWidgets('F. Backend registration error displays error message card', (tester) async {
      final fakeStorage = FakeStorageService();

      final mockClient = MockClient((request) async {
        return http.Response(
          jsonEncode({'detail': 'Phone number is already registered'}),
          409,
          headers: {'content-type': 'application/json'},
        );
      });

      final authService = AuthService(
        apiClient: ApiClient(client: mockClient, storageService: fakeStorage),
        storageService: fakeStorage,
      );

      await pumpRegisterScreen(tester, authService);

      // Fill in valid details
      await tester.enterText(
        find.widgetWithText(TextFormField, 'Full Name *'),
        'Duplicate User',
      );
      await tester.enterText(
        find.widgetWithText(TextFormField, 'Phone Number *'),
        '+919876543210',
      );
      await tester.enterText(
        find.widgetWithText(TextFormField, 'Password *'),
        'ValidPassword123!',
      );
      await tester.enterText(
        find.widgetWithText(TextFormField, 'Confirm Password *'),
        'ValidPassword123!',
      );

      // Submit
      final submitButton = find.widgetWithText(ElevatedButton, 'Create Account');
      await tester.ensureVisible(submitButton);
      await tester.tap(submitButton);
      await tester.pumpAndSettle();

      // Error message card is shown on RegisterScreen (which stays mounted)
      expect(find.byType(RegisterScreen), findsOneWidget);
      expect(find.text('Phone number is already registered'), findsOneWidget);
    });
  });
}
