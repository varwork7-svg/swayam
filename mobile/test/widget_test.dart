import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:mobile/core/network/api_client.dart';
import 'package:mobile/core/storage/storage_service.dart';
import 'package:mobile/main.dart';
import 'package:mobile/services/auth_service.dart';
import 'package:provider/provider.dart';

class _FakeStorageService implements StorageService {
  @override
  Future<void> saveAccessToken(String token) async {}

  @override
  Future<String?> getAccessToken() async => null;

  @override
  Future<void> deleteAccessToken() async {}

  @override
  Future<bool> hasAccessToken() async => false;
}

Widget _buildTestApp(String initialRoute) {
  final fakeStorage = _FakeStorageService();
  final mockClient = MockClient((request) async => http.Response('{}', 200));
  final apiClient = ApiClient(client: mockClient, storageService: fakeStorage);
  final authService = AuthService(apiClient: apiClient, storageService: fakeStorage);

  return MultiProvider(
    providers: [
      Provider<AuthService>.value(value: authService),
    ],
    child: SwayamApp(initialRoute: initialRoute),
  );
}

void main() {
  testWidgets('SWAYAM app loads splash screen by default', (WidgetTester tester) async {
    await tester.pumpWidget(_buildTestApp('/splash'));

    expect(find.text('SWAYAM'), findsOneWidget);
    expect(find.text('Checking session...'), findsOneWidget);
  });

  testWidgets('SWAYAM app can route to login screen', (WidgetTester tester) async {
    await tester.pumpWidget(_buildTestApp('/login'));

    expect(find.text('Citizen Login'), findsOneWidget);
    expect(find.text('Sign In'), findsOneWidget);
    expect(find.text('Phone Number or Email'), findsOneWidget);
  });

  testWidgets('SWAYAM app can route to home screen', (WidgetTester tester) async {
    tester.view.physicalSize = const Size(800, 1600);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
    });

    await tester.pumpWidget(_buildTestApp('/home'));
    await tester.pumpAndSettle();

    expect(find.text('SWAYAM'), findsOneWidget);
    expect(find.text('EMERGENCY SOS'), findsOneWidget);
    expect(find.text('Emergency Services & Tools'), findsOneWidget);
  });
}

