import 'dart:async';
import 'dart:convert';

import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:mobile/core/network/api_client.dart';
import 'package:mobile/core/storage/storage_service.dart';
import 'package:mobile/services/auth_service.dart';
import 'package:mobile/services/push_notification_service.dart';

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

class MockMessagingAdapter implements MessagingAdapter {
  bool permissionGranted;
  String? token;
  RemoteMessage? initialMessage;

  int requestPermissionCalls = 0;
  int getTokenCalls = 0;

  final StreamController<String> _tokenRefreshController =
      StreamController<String>.broadcast();
  final StreamController<RemoteMessage> _onMessageController =
      StreamController<RemoteMessage>.broadcast();
  final StreamController<RemoteMessage> _onMessageOpenedAppController =
      StreamController<RemoteMessage>.broadcast();

  MockMessagingAdapter({
    this.permissionGranted = true,
    this.token = 'mock_fcm_token_initial_123',
    this.initialMessage,
  });

  @override
  Future<bool> requestPermission() async {
    requestPermissionCalls++;
    return permissionGranted;
  }

  @override
  Future<String?> getToken() async {
    getTokenCalls++;
    return token;
  }

  @override
  Stream<String> get onTokenRefresh => _tokenRefreshController.stream;

  @override
  Stream<RemoteMessage> get onMessage => _onMessageController.stream;

  @override
  Stream<RemoteMessage> get onMessageOpenedApp => _onMessageOpenedAppController.stream;

  @override
  Future<RemoteMessage?> getInitialMessage() async => initialMessage;

  void emitTokenRefresh(String newToken) {
    _tokenRefreshController.add(newToken);
  }

  void emitForegroundMessage(RemoteMessage message) {
    _onMessageController.add(message);
  }

  void emitNotificationTap(RemoteMessage message) {
    _onMessageOpenedAppController.add(message);
  }

  void dispose() {
    _tokenRefreshController.close();
    _onMessageController.close();
    _onMessageOpenedAppController.close();
  }
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  late FakeStorageService fakeStorage;
  late MockMessagingAdapter mockMessaging;
  late List<http.Request> recordedRequests;
  late http.Client mockClient;
  late ApiClient apiClient;
  late PushNotificationService pushService;

  setUp(() {
    fakeStorage = FakeStorageService('auth_bearer_jwt_token_999');
    mockMessaging = MockMessagingAdapter();
    recordedRequests = [];

    mockClient = MockClient((request) async {
      recordedRequests.add(request);

      if (request.url.path.contains('/notifications/devices')) {
        if (request.method == 'POST') {
          return http.Response(
            jsonEncode({
              'message': 'Device token registered successfully',
              'platform': 'ANDROID',
            }),
            200,
          );
        } else if (request.method == 'DELETE') {
          return http.Response(
            jsonEncode({
              'message': 'Device token deregistered successfully',
            }),
            200,
          );
        }
      }

      if (request.url.path.contains('/auth/login')) {
        return http.Response(
          jsonEncode({
            'access_token': 'new_jwt_login_token_abc',
            'token_type': 'bearer',
          }),
          200,
        );
      }

      return http.Response(jsonEncode({'error': 'Not found'}), 404);
    });

    apiClient = ApiClient(
      client: mockClient,
      storageService: fakeStorage,
    );

    pushService = PushNotificationService(
      apiClient: apiClient,
      adapter: mockMessaging,
    );
  });

  tearDown(() {
    pushService.dispose();
    mockMessaging.dispose();
  });

  group('Token Registration & Masking Tests', () {
    test('maskToken safely masks tokens without exposing full credentials', () {
      expect(maskToken(null), 'null');
      expect(maskToken(''), 'null');
      expect(maskToken('12345'), '***');
      expect(maskToken('12345678'), '***');
      expect(maskToken('abcdef123456ghij'), 'abcd...ghij');
    });

    test('initial token registration sends POST /notifications/devices with expected schema', () async {
      final success = await pushService.syncToken();

      expect(success, isTrue);
      expect(mockMessaging.requestPermissionCalls, 1);
      expect(mockMessaging.getTokenCalls, 1);
      expect(pushService.currentRegisteredToken, 'mock_fcm_token_initial_123');
      expect(pushService.isListening, isTrue);

      expect(recordedRequests.length, 1);
      final req = recordedRequests.first;
      expect(req.method, 'POST');
      expect(req.url.path, contains('/notifications/devices'));
      expect(req.headers['Authorization'], 'Bearer auth_bearer_jwt_token_999');

      final body = jsonDecode(req.body) as Map<String, dynamic>;
      expect(body['token'], 'mock_fcm_token_initial_123');
      expect(body['platform'], 'ANDROID');
    });

    test('repeated syncToken calls with same token avoid duplicate network registrations', () async {
      await pushService.syncToken();
      expect(recordedRequests.length, 1);

      // Second sync should recognize existing token
      final secondSuccess = await pushService.syncToken();
      expect(secondSuccess, isTrue);
      expect(recordedRequests.length, 1); // No new network request
    });
  });

  group('Permission Denial and Missing Token Tests', () {
    test('permission denial skips registration cleanly without throwing', () async {
      mockMessaging.permissionGranted = false;

      final success = await pushService.syncToken();
      expect(success, isFalse);
      expect(recordedRequests.isEmpty, isTrue);
      expect(pushService.currentRegisteredToken, isNull);
    });

    test('missing or empty token skips registration cleanly without throwing', () async {
      mockMessaging.token = null;

      final success = await pushService.syncToken();
      expect(success, isFalse);
      expect(recordedRequests.isEmpty, isTrue);
      expect(pushService.currentRegisteredToken, isNull);

      mockMessaging.token = '   ';
      final whitespaceSuccess = await pushService.syncToken();
      expect(whitespaceSuccess, isFalse);
      expect(recordedRequests.isEmpty, isTrue);
    });
  });

  group('Token Refresh Synchronization Tests', () {
    test('token refresh event registers new token through backend and updates state', () async {
      await pushService.syncToken();
      expect(recordedRequests.length, 1);

      // Emit refreshed token
      mockMessaging.emitTokenRefresh('new_refreshed_fcm_token_456');

      // Wait a microtask tick for async listener
      await Future<void>.delayed(const Duration(milliseconds: 10));

      expect(recordedRequests.length, 2);
      final refreshReq = recordedRequests.last;
      expect(refreshReq.method, 'POST');
      final body = jsonDecode(refreshReq.body) as Map<String, dynamic>;
      expect(body['token'], 'new_refreshed_fcm_token_456');
      expect(body['platform'], 'ANDROID');
      expect(pushService.currentRegisteredToken, 'new_refreshed_fcm_token_456');
    });
  });

  group('Authentication Lifecycle Integration Tests', () {
    test('AuthService.login synchronizes device token automatically', () async {
      final authService = AuthService(
        apiClient: apiClient,
        storageService: fakeStorage,
        pushNotificationService: pushService,
      );

      final token = await authService.login('9876543210', 'Password123!');
      expect(token.accessToken, 'new_jwt_login_token_abc');

      // Should have made login request and token registration request
      expect(recordedRequests.length, 2);
      expect(recordedRequests[0].url.path, contains('/auth/login'));
      expect(recordedRequests[1].url.path, contains('/notifications/devices'));
      expect(pushService.currentRegisteredToken, 'mock_fcm_token_initial_123');
    });

    test('AuthService.syncPushToken enables manual session restoration sync', () async {
      final authService = AuthService(
        apiClient: apiClient,
        storageService: fakeStorage,
        pushNotificationService: pushService,
      );

      await authService.syncPushToken();
      expect(recordedRequests.length, 1);
      expect(recordedRequests[0].url.path, contains('/notifications/devices'));
      expect(pushService.currentRegisteredToken, 'mock_fcm_token_initial_123');
    });

    test('AuthService.logout deregisters token and deletes local storage credentials', () async {
      final authService = AuthService(
        apiClient: apiClient,
        storageService: fakeStorage,
        pushNotificationService: pushService,
      );

      await pushService.syncToken();
      expect(recordedRequests.length, 1);

      await authService.logout();

      expect(recordedRequests.length, 2);
      final deleteReq = recordedRequests.last;
      expect(deleteReq.method, 'DELETE');
      expect(
        deleteReq.url.path,
        contains('/notifications/devices/mock_fcm_token_initial_123'),
      );
      expect(await fakeStorage.hasAccessToken(), isFalse);
      expect(pushService.currentRegisteredToken, isNull);
      expect(pushService.isListening, isFalse);
    });

    test('AuthService.logout deletes local credentials even if backend deregistration fails', () async {
      final failingClient = MockClient((request) async {
        if (request.method == 'DELETE') {
          return http.Response(jsonEncode({'detail': 'Server down'}), 500);
        }
        return http.Response(jsonEncode({'message': 'OK'}), 200);
      });

      final failingApiClient = ApiClient(
        client: failingClient,
        storageService: fakeStorage,
      );
      final failingPushService = PushNotificationService(
        apiClient: failingApiClient,
        adapter: mockMessaging,
      );

      final authService = AuthService(
        apiClient: failingApiClient,
        storageService: fakeStorage,
        pushNotificationService: failingPushService,
      );

      await failingPushService.syncToken();
      expect(await fakeStorage.hasAccessToken(), isTrue);

      // Logout must not throw and MUST clear local storage
      await authService.logout();
      expect(await fakeStorage.hasAccessToken(), isFalse);
      expect(failingPushService.currentRegisteredToken, isNull);

      failingPushService.dispose();
    });

    test('Account switching cleanly tears down previous listener and registers new token', () async {
      final authService = AuthService(
        apiClient: apiClient,
        storageService: fakeStorage,
        pushNotificationService: pushService,
      );

      // User A logs in
      await authService.login('user_a', 'Password123!');
      expect(pushService.currentRegisteredToken, 'mock_fcm_token_initial_123');
      expect(pushService.isListening, isTrue);

      // User A logs out
      await authService.logout();
      expect(pushService.currentRegisteredToken, isNull);
      expect(pushService.isListening, isFalse);

      // User B logs in with refreshed token
      mockMessaging.token = 'user_b_token_777';
      await authService.login('user_b', 'Password123!');
      expect(pushService.currentRegisteredToken, 'user_b_token_777');
      expect(pushService.isListening, isTrue);
    });
  });

  group('Notification Handling & Navigation Tests', () {
    test('foreground message emits to onForegroundMessage stream', () async {
      await pushService.syncToken();

      final emittedMessages = <RemoteMessage>[];
      final sub = pushService.onForegroundMessage.listen(emittedMessages.add);

      const message = RemoteMessage(
        messageId: 'msg_001',
        data: {
          'incident_id': '11111111-2222-3333-4444-555555555555',
          'event_type': 'INCIDENT_ASSIGNED',
        },
        notification: RemoteNotification(
          title: 'Incident Assigned',
          body: 'Volunteer accepted the incident',
        ),
      );

      mockMessaging.emitForegroundMessage(message);
      await Future<void>.delayed(const Duration(milliseconds: 10));

      expect(emittedMessages.length, 1);
      expect(emittedMessages.first.messageId, 'msg_001');

      await sub.cancel();
    });

    test('background notification tap emits to onIncidentNavigation with validated ID', () async {
      await pushService.syncToken();

      final navigatedIds = <String>[];
      final sub = pushService.onIncidentNavigation.listen(navigatedIds.add);

      const message = RemoteMessage(
        messageId: 'msg_002',
        data: {
          'incident_id': '99999999-8888-7777-6666-555555555555',
          'event_type': 'STATUS_CHANGED',
        },
      );

      mockMessaging.emitNotificationTap(message);
      await Future<void>.delayed(const Duration(milliseconds: 10));

      expect(navigatedIds.length, 1);
      expect(navigatedIds.first, '99999999-8888-7777-6666-555555555555');

      await sub.cancel();
    });

    test('notification tap with invalid or missing incident_id is ignored safely', () async {
      await pushService.syncToken();

      final navigatedIds = <String>[];
      final sub = pushService.onIncidentNavigation.listen(navigatedIds.add);

      // Missing incident_id
      const msgNoId = RemoteMessage(
        messageId: 'msg_003',
        data: {'event_type': 'INCIDENT_CREATED'},
      );
      mockMessaging.emitNotificationTap(msgNoId);

      // Empty incident_id
      const msgEmptyId = RemoteMessage(
        messageId: 'msg_004',
        data: {'incident_id': '   '},
      );
      mockMessaging.emitNotificationTap(msgEmptyId);

      // 'null' literal string
      const msgNullString = RemoteMessage(
        messageId: 'msg_005',
        data: {'incident_id': 'null'},
      );
      mockMessaging.emitNotificationTap(msgNullString);

      await Future<void>.delayed(const Duration(milliseconds: 10));

      expect(navigatedIds.isEmpty, isTrue);
      expect(pushService.pendingIncidentId, isNull);

      await sub.cancel();
    });

    test('terminated-app initial message is processed on startup', () async {
      mockMessaging.initialMessage = const RemoteMessage(
        messageId: 'cold_start_001',
        data: {
          'incident_id': '77777777-6666-5555-4444-333333333333',
          'event_type': 'INCIDENT_CREATED',
        },
      );

      final navigatedIds = <String>[];
      final sub = pushService.onIncidentNavigation.listen(navigatedIds.add);

      await pushService.checkInitialMessage();
      await Future<void>.delayed(const Duration(milliseconds: 10));

      expect(navigatedIds.length, 1);
      expect(navigatedIds.first, '77777777-6666-5555-4444-333333333333');
      expect(pushService.pendingIncidentId, '77777777-6666-5555-4444-333333333333');

      await sub.cancel();
    });

    test('handles INCIDENT_STATUS_UPDATED and SOS_ALERT notification events', () async {
      await pushService.syncToken();

      final navigatedIds = <String>[];
      final sub = pushService.onIncidentNavigation.listen(navigatedIds.add);

      const sosMsg = RemoteMessage(
        messageId: 'sos_tap_001',
        data: {
          'incident_id': '11111111-2222-3333-4444-555555555555',
          'event_type': 'SOS_ALERT',
        },
      );
      mockMessaging.emitNotificationTap(sosMsg);

      const statusMsg = RemoteMessage(
        messageId: 'status_tap_001',
        data: {
          'incident_id': '22222222-3333-4444-5555-666666666666',
          'event_type': 'INCIDENT_STATUS_UPDATED',
        },
      );
      mockMessaging.emitNotificationTap(statusMsg);

      await Future<void>.delayed(const Duration(milliseconds: 10));

      expect(navigatedIds, [
        '11111111-2222-3333-4444-555555555555',
        '22222222-3333-4444-5555-666666666666',
      ]);

      await sub.cancel();
    });
  });
}
