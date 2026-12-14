import 'dart:async';

import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter/material.dart';
import 'package:flutter_local_notifications/flutter_local_notifications.dart';

import '../core/network/api_client.dart';

/// Top-level background message handler required by Firebase Messaging.
///
/// Must be an entry point and not contain sensitive credential logging.
@pragma('vm:entry-point')
Future<void> firebaseMessagingBackgroundHandler(RemoteMessage message) async {
  debugPrint('firebaseMessagingBackgroundHandler: received background message ${message.messageId}');
}

/// Masks a device token for safe diagnostic logging without leaking full credentials.
String maskToken(String? token) {
  if (token == null || token.isEmpty) return 'null';
  if (token.length <= 8) return '***';
  return '${token.substring(0, 4)}...${token.substring(token.length - 4)}';
}

/// Abstract adapter to decouple FirebaseMessaging from PushNotificationService
/// and enable comprehensive automated unit/widget testing without platform channels.
abstract class MessagingAdapter {
  Future<bool> requestPermission();
  Future<String?> getToken();
  Stream<String> get onTokenRefresh;
  Stream<RemoteMessage> get onMessage;
  Stream<RemoteMessage> get onMessageOpenedApp;
  Future<RemoteMessage?> getInitialMessage();
}

/// Production implementation of [MessagingAdapter] delegating to [FirebaseMessaging].
class FirebaseMessagingAdapter implements MessagingAdapter {
  final FirebaseMessaging _messaging;

  FirebaseMessagingAdapter({FirebaseMessaging? messaging})
      : _messaging = messaging ?? FirebaseMessaging.instance;

  @override
  Future<bool> requestPermission() async {
    try {
      final settings = await _messaging.requestPermission(
        alert: true,
        badge: true,
        sound: true,
      );
      return settings.authorizationStatus == AuthorizationStatus.authorized ||
          settings.authorizationStatus == AuthorizationStatus.provisional;
    } catch (e) {
      debugPrint('FirebaseMessagingAdapter: requestPermission failed: $e');
      return false;
    }
  }

  @override
  Future<String?> getToken() async {
    try {
      return await _messaging.getToken();
    } catch (e) {
      debugPrint('FirebaseMessagingAdapter: getToken failed: $e');
      return null;
    }
  }

  @override
  Stream<String> get onTokenRefresh => _messaging.onTokenRefresh;

  @override
  Stream<RemoteMessage> get onMessage => FirebaseMessaging.onMessage;

  @override
  Stream<RemoteMessage> get onMessageOpenedApp => FirebaseMessaging.onMessageOpenedApp;

  @override
  Future<RemoteMessage?> getInitialMessage() => _messaging.getInitialMessage();
}

/// Service managing device push token registration, token refresh synchronization,
/// notification tap handling, and foreground alert display.
class PushNotificationService {
  final ApiClient _apiClient;
  final MessagingAdapter _adapter;
  final FlutterLocalNotificationsPlugin? localNotifications;
  GlobalKey<NavigatorState>? navigatorKey;

  static bool _firebaseInitialized = false;

  /// Whether Firebase has been initialized.
  static bool get isFirebaseInitialized => _firebaseInitialized;

  /// Tracks the currently registered token to prevent redundant network requests.
  String? _currentRegisteredToken;

  /// Pending incident ID to navigate to once the navigator is ready.
  String? _pendingIncidentId;

  StreamSubscription<String>? _tokenRefreshSub;
  StreamSubscription<RemoteMessage>? _onMessageSub;
  StreamSubscription<RemoteMessage>? _onMessageOpenedAppSub;

  final StreamController<String> _incidentNavigationController =
      StreamController<String>.broadcast();
  final StreamController<RemoteMessage> _foregroundMessageController =
      StreamController<RemoteMessage>.broadcast();

  /// Stream of validated incident IDs triggered by notification taps.
  Stream<String> get onIncidentNavigation => _incidentNavigationController.stream;

  /// Stream of foreground messages received.
  Stream<RemoteMessage> get onForegroundMessage => _foregroundMessageController.stream;

  /// Returns the current token registered with the backend.
  String? get currentRegisteredToken => _currentRegisteredToken;

  /// Returns pending incident ID if navigation is waiting for the navigator.
  String? get pendingIncidentId => _pendingIncidentId;

  /// Whether active push notification stream listeners are attached.
  bool get isListening =>
      _tokenRefreshSub != null || _onMessageSub != null || _onMessageOpenedAppSub != null;

  PushNotificationService({
    ApiClient? apiClient,
    MessagingAdapter? adapter,
    this.localNotifications,
    this.navigatorKey,
  })  : _apiClient = apiClient ?? ApiClient(),
        _adapter = adapter ?? FirebaseMessagingAdapter();

  /// Safely initializes Firebase during application startup.
  ///
  /// Initialization failures do not silently crash startup; safe diagnostic
  /// info is logged.
  static Future<bool> initializeFirebase() async {
    try {
      await Firebase.initializeApp();
      FirebaseMessaging.onBackgroundMessage(firebaseMessagingBackgroundHandler);
      _firebaseInitialized = true;
      debugPrint('PushNotificationService: Firebase initialized successfully');
      return true;
    } catch (e) {
      debugPrint('PushNotificationService: Firebase initialization skipped/failed: $e');
      _firebaseInitialized = false;
      return false;
    }
  }

  /// Initializes foreground local notification display plugin.
  Future<void> initializeLocalNotifications() async {
    final notifications = localNotifications;
    if (notifications == null) return;
    try {
      const androidSettings = AndroidInitializationSettings('@mipmap/ic_launcher');
      const initSettings = InitializationSettings(android: androidSettings);
      await notifications.initialize(
        settings: initSettings,
        onDidReceiveNotificationResponse: (NotificationResponse response) {
          final payload = response.payload;
          if (payload != null && isValidIncidentId(payload)) {
            navigateToIncident(payload.trim());
          }
        },
      );

      final androidPlugin = notifications
          .resolvePlatformSpecificImplementation<AndroidFlutterLocalNotificationsPlugin>();
      if (androidPlugin != null) {
        const channel = AndroidNotificationChannel(
          'emergency_alerts',
          'Emergency Alerts',
          description: 'Emergency notifications and incident alerts',
          importance: Importance.high,
        );
        await androidPlugin.createNotificationChannel(channel);
      }
    } catch (e) {
      debugPrint('PushNotificationService: failed to initialize local notifications: $e');
    }
  }

  /// Synchronizes device push token with the backend for the current authenticated user.
  ///
  /// Requests notification permission, fetches FCM token, and registers it via
  /// `POST /api/v1/notifications/devices` with payload `{"token": "...", "platform": "ANDROID"}`.
  /// Avoids duplicate registration and redundant network calls.
  Future<bool> syncToken() async {
    try {
      final granted = await _adapter.requestPermission();
      if (!granted) {
        debugPrint('PushNotificationService: notification permission denied or dismissed');
        return false;
      }

      final token = await _adapter.getToken();
      if (token == null || token.trim().isEmpty) {
        debugPrint('PushNotificationService: FCM token is null or empty');
        return false;
      }

      final trimmedToken = token.trim();
      if (_currentRegisteredToken == trimmedToken) {
        // Token already registered for this session; ensure listeners are active
        _setupListeners();
        return true;
      }

      await _apiClient.post(
        '/notifications/devices',
        body: {
          'token': trimmedToken,
          'platform': 'ANDROID',
        },
        requiresAuth: true,
      );

      _currentRegisteredToken = trimmedToken;
      debugPrint('PushNotificationService: registered token ${maskToken(trimmedToken)}');

      _setupListeners();
      return true;
    } on ApiException catch (e) {
      debugPrint('PushNotificationService: backend registration failed (${e.statusCode}): ${e.message}');
      return false;
    } catch (e) {
      debugPrint('PushNotificationService: token sync error: $e');
      return false;
    }
  }

  /// Subscribes to token refresh and incoming message streams.
  ///
  /// Cancels previous subscriptions to avoid duplicate listeners.
  void _setupListeners() {
    _tokenRefreshSub?.cancel();
    _tokenRefreshSub = _adapter.onTokenRefresh.listen((newToken) {
      _handleTokenRefresh(newToken);
    });

    _onMessageSub?.cancel();
    _onMessageSub = _adapter.onMessage.listen((message) {
      handleForegroundMessage(message);
    });

    _onMessageOpenedAppSub?.cancel();
    _onMessageOpenedAppSub = _adapter.onMessageOpenedApp.listen((message) {
      handleNotificationTap(message);
    });
  }

  /// Handles FCM token refresh by updating registration with the backend.
  Future<void> _handleTokenRefresh(String newToken) async {
    final trimmed = newToken.trim();
    if (trimmed.isEmpty || trimmed == _currentRegisteredToken) return;

    try {
      await _apiClient.post(
        '/notifications/devices',
        body: {
          'token': trimmed,
          'platform': 'ANDROID',
        },
        requiresAuth: true,
      );
      _currentRegisteredToken = trimmed;
      debugPrint('PushNotificationService: refreshed token registered ${maskToken(trimmed)}');
    } catch (e) {
      debugPrint('PushNotificationService: refreshed token registration failed: $e');
    }
  }

  /// Deregisters the device token from the backend and cleans up active subscriptions.
  ///
  /// Calls `DELETE /api/v1/notifications/devices/{token}` with URL-encoded token.
  /// Guarantees that failure to deregister will not crash and will still clean local listeners.
  Future<bool> deregisterToken() async {
    final tokenToDeregister = _currentRegisteredToken;
    _disposeSubscriptions();
    _currentRegisteredToken = null;

    if (tokenToDeregister == null || tokenToDeregister.isEmpty) {
      return true;
    }

    try {
      final encodedToken = Uri.encodeComponent(tokenToDeregister);
      await _apiClient.delete(
        '/notifications/devices/$encodedToken',
        requiresAuth: true,
      );
      debugPrint('PushNotificationService: deregistered token ${maskToken(tokenToDeregister)}');
      return true;
    } catch (e) {
      debugPrint('PushNotificationService: deregistration failed: $e');
      return false;
    }
  }

  /// Handles incoming foreground notification.
  void handleForegroundMessage(RemoteMessage message) {
    _foregroundMessageController.add(message);

    final eventType = extractEventType(message);
    final incidentId = extractIncidentId(message);

    final title = message.notification?.title ?? _defaultTitleForEvent(eventType);
    final body = message.notification?.body ?? 'Incident update received';

    _showLocalNotification(
      title: title,
      body: body,
      incidentId: incidentId,
    );
  }

  /// Handles notification tap when app is backgrounded or launched.
  void handleNotificationTap(RemoteMessage message) {
    final incidentId = extractIncidentId(message);
    if (incidentId == null) {
      debugPrint('PushNotificationService: notification tap ignored - invalid or missing incident_id');
      return;
    }

    navigateToIncident(incidentId);
  }

  /// Checks if the app was launched from a terminated state via a notification tap.
  Future<void> checkInitialMessage() async {
    try {
      final message = await _adapter.getInitialMessage();
      if (message != null) {
        handleNotificationTap(message);
      }
    } catch (e) {
      debugPrint('PushNotificationService: checkInitialMessage error: $e');
    }
  }

  /// Navigates to `/incident-details` with [incidentId] string argument.
  ///
  /// If the navigator is not yet available, stores [incidentId] in [_pendingIncidentId]
  /// for deferred execution via [processPendingNavigation].
  void navigateToIncident(String incidentId) {
    final cleanId = incidentId.trim();
    if (!isValidIncidentId(cleanId)) return;

    _incidentNavigationController.add(cleanId);

    if (navigatorKey?.currentState != null) {
      navigatorKey!.currentState!.pushNamed(
        '/incident-details',
        arguments: cleanId,
      );
      _pendingIncidentId = null;
    } else {
      _pendingIncidentId = cleanId;
      debugPrint('PushNotificationService: navigator unavailable, saved pending incident $cleanId');
    }
  }

  /// Processes pending navigation once the navigator is ready.
  void processPendingNavigation() {
    if (_pendingIncidentId != null && navigatorKey?.currentState != null) {
      final id = _pendingIncidentId!;
      _pendingIncidentId = null;
      navigatorKey!.currentState!.pushNamed(
        '/incident-details',
        arguments: id,
      );
    }
  }

  /// Validates whether an incident ID string is present and valid.
  bool isValidIncidentId(String? id) {
    if (id == null) return false;
    final trimmed = id.trim();
    if (trimmed.isEmpty) return false;
    if (trimmed == 'null' || trimmed == 'undefined') return false;
    return true;
  }

  /// Extracts validated incident ID from [message.data].
  String? extractIncidentId(RemoteMessage message) {
    final raw = message.data['incident_id'] ?? message.data['incidentId'];
    if (raw is String && isValidIncidentId(raw)) {
      return raw.trim();
    }
    return null;
  }

  /// Extracts event type from [message.data].
  String? extractEventType(RemoteMessage message) {
    final raw = message.data['event_type'] ?? message.data['eventType'];
    if (raw is String && raw.trim().isNotEmpty) {
      return raw.trim();
    }
    return null;
  }

  String _defaultTitleForEvent(String? eventType) {
    switch (eventType) {
      case 'INCIDENT_CREATED':
        return 'Emergency Incident Reported';
      case 'INCIDENT_ASSIGNED':
        return 'Incident Assigned';
      case 'INCIDENT_STATUS_UPDATED':
      case 'STATUS_CHANGED':
        return 'Incident Status Update';
      case 'SOS_ALERT':
      case 'SOS_TRIGGERED':
        return 'Emergency SOS Alert';
      default:
        return 'Emergency Alert';
    }
  }

  Future<void> _showLocalNotification({
    required String title,
    required String body,
    String? incidentId,
  }) async {
    final notifications = localNotifications;
    if (notifications == null) return;
    try {
      const androidDetails = AndroidNotificationDetails(
        'emergency_alerts',
        'Emergency Alerts',
        channelDescription: 'Emergency notifications and incident status updates',
        importance: Importance.high,
        priority: Priority.high,
        icon: '@mipmap/ic_launcher',
      );
      const notificationDetails = NotificationDetails(android: androidDetails);
      await notifications.show(
        id: DateTime.now().millisecondsSinceEpoch.remainder(100000),
        title: title,
        body: body,
        notificationDetails: notificationDetails,
        payload: incidentId,
      );
    } catch (e) {
      debugPrint('PushNotificationService: failed to display local notification: $e');
    }
  }

  void _disposeSubscriptions() {
    _tokenRefreshSub?.cancel();
    _tokenRefreshSub = null;
    _onMessageSub?.cancel();
    _onMessageSub = null;
    _onMessageOpenedAppSub?.cancel();
    _onMessageOpenedAppSub = null;
  }

  /// Cancels all listeners and stream controllers.
  void dispose() {
    _disposeSubscriptions();
    _incidentNavigationController.close();
    _foregroundMessageController.close();
  }
}
