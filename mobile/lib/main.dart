import 'package:flutter/material.dart';
import 'package:flutter_local_notifications/flutter_local_notifications.dart';
import 'package:provider/provider.dart';

import 'screens/auth/login_screen.dart';
import 'screens/auth/register_screen.dart';
import 'screens/auth/splash_screen.dart';
import 'screens/contacts/contacts_screen.dart';
import 'screens/home/home_screen.dart';
import 'screens/home/sos_screen.dart';
import 'screens/incidents/incident_details_screen.dart';
import 'screens/incidents/incident_history_screen.dart';
import 'screens/incidents/report_incident_screen.dart';
import 'screens/profile/profile_screen.dart';
import 'screens/volunteer/assigned_incidents_screen.dart';
import 'screens/volunteer/volunteer_dashboard_screen.dart';
import 'services/auth_service.dart';
import 'services/contact_service.dart';
import 'services/incident_service.dart';
import 'services/location_service.dart';
import 'services/push_notification_service.dart';

final GlobalKey<NavigatorState> appNavigatorKey = GlobalKey<NavigatorState>();

void main() async {
  WidgetsFlutterBinding.ensureInitialized();

  await PushNotificationService.initializeFirebase();

  final pushService = PushNotificationService(
    navigatorKey: appNavigatorKey,
    localNotifications: FlutterLocalNotificationsPlugin(),
  );
  await pushService.initializeLocalNotifications();
  await pushService.checkInitialMessage();

  runApp(
    MultiProvider(
      providers: [
        Provider<PushNotificationService>.value(value: pushService),
        Provider<AuthService>(
          create: (_) => AuthService(pushNotificationService: pushService),
        ),
        Provider<ContactService>(create: (_) => ContactService()),
        Provider<IncidentService>(create: (_) => IncidentService()),
        Provider<LocationService>(create: (_) => LocationService()),
      ],
      child: SwayamApp(navigatorKey: appNavigatorKey),
    ),
  );
}

/// Root widget for the SWAYAM mobile application.
class SwayamApp extends StatelessWidget {
  final String initialRoute;
  final Widget? home;
  final GlobalKey<NavigatorState>? navigatorKey;

  const SwayamApp({
    super.key,
    this.initialRoute = '/splash',
    this.home,
    this.navigatorKey,
  });

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      navigatorKey: navigatorKey,
      title: 'SWAYAM',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        useMaterial3: true,
        colorScheme: ColorScheme.fromSeed(
          seedColor: const Color(0xFFD32F2F), // Crimson Red emergency accent
          brightness: Brightness.light,
        ),
        appBarTheme: const AppBarTheme(centerTitle: true, elevation: 0),
      ),
      home: home,
      initialRoute: home == null ? initialRoute : null,
      routes: {
        '/splash': (context) => SplashScreen(authService: Provider.of<AuthService>(context, listen: false)),
        '/login': (context) => LoginScreen(authService: Provider.of<AuthService>(context, listen: false)),
        '/register': (context) => RegisterScreen(authService: Provider.of<AuthService>(context, listen: false)),
        '/home': (context) => HomeScreen(authService: Provider.of<AuthService>(context, listen: false)),
        '/profile': (context) => const ProfileScreen(),
        '/contacts': (context) => const ContactsScreen(),
        '/report-incident': (context) => const ReportIncidentScreen(),
        '/incident-history': (context) => const IncidentHistoryScreen(),
        '/incident-details': (context) => const IncidentDetailsScreen(),
        '/volunteer-dashboard': (context) => VolunteerDashboardScreen(authService: Provider.of<AuthService>(context, listen: false)),
        '/assigned-incidents': (context) => const AssignedIncidentsScreen(),
        '/sos': (context) => const SosScreen(),
      },
    );
  }
}
