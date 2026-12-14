import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../core/network/api_client.dart';
import '../../models/user.dart';
import '../../services/auth_service.dart';
import '../../services/incident_service.dart';
import '../../services/location_service.dart';
import '../volunteer/volunteer_dashboard_screen.dart';

/// Primary citizen home dashboard.
///
/// Features greeting, functional emergency SOS broadcast (Step 8.5),
/// Emergency Contacts management (Step 8.4), and links to Incident Reporting (Step 8.6),
/// History (Step 8.7), and Profile.
class HomeScreen extends StatefulWidget {
  final AuthService? authService;
  final IncidentService? incidentService;
  final LocationService? locationService;

  const HomeScreen({
    super.key,
    this.authService,
    this.incidentService,
    this.locationService,
  });

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  late final AuthService _authService;
  late final IncidentService _incidentService;
  late final LocationService _locationService;

  User? _currentUser;
  bool _isLoadingUser = true;
  bool _isTriggeringSos = false;

  @override
  void initState() {
    super.initState();
    if (widget.authService != null) {
      _authService = widget.authService!;
    } else {
      try {
        _authService = Provider.of<AuthService>(context, listen: false);
      } catch (_) {
        _authService = AuthService();
      }
    }
    _incidentService = widget.incidentService ?? IncidentService();
    _locationService = widget.locationService ?? LocationService();
    _loadCurrentUser();
  }

  Future<void> _loadCurrentUser() async {
    try {
      final user = await _authService.getCurrentUser();
      await _authService.syncPushToken();
      if (!mounted) return;
      setState(() {
        _currentUser = user;
        _isLoadingUser = false;
      });
    } catch (_) {
      if (!mounted) return;
      setState(() {
        _isLoadingUser = false;
      });
    }
  }

  Future<void> _handleSosTap() async {
    if (_isTriggeringSos) return;

    final confirmed = await showDialog<bool>(
      context: context,
      barrierDismissible: false,
      builder: (context) => AlertDialog(
        icon: const Icon(
          Icons.warning_amber_rounded,
          color: Color(0xFFD32F2F),
          size: 40,
        ),
        title: const Text(
          'Trigger Emergency SOS?',
          style: TextStyle(fontWeight: FontWeight.bold),
        ),
        content: const Text(
          'This will send an emergency SOS alert with your device\'s current location coordinates to the response network.\n\n'
          'Are you sure you want to proceed?',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: const Text('Cancel'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(context, true),
            style: FilledButton.styleFrom(
              backgroundColor: const Color(0xFFD32F2F),
            ),
            child: const Text('Confirm SOS'),
          ),
        ],
      ),
    );

    if (confirmed != true) return;
    if (!mounted) return;

    await _executeSos();
  }

  Future<void> _executeSos() async {
    if (_isTriggeringSos) return;

    setState(() {
      _isTriggeringSos = true;
    });

    try {
      // 1. Obtain current GPS coordinates
      final position = await _locationService.getCurrentLocation();

      // 2. Transmit SOS request to backend
      final incident = await _incidentService.triggerSos(
        latitude: position.latitude,
        longitude: position.longitude,
      );

      if (!mounted) return;

      setState(() {
        _isTriggeringSos = false;
      });

      // 3. Show clear success confirmation dialog
      await showDialog<void>(
        context: context,
        builder: (context) => AlertDialog(
          icon: const Icon(
            Icons.check_circle_outline,
            color: Colors.green,
            size: 48,
          ),
          title: const Text(
            'SOS Alert Submitted',
            style: TextStyle(fontWeight: FontWeight.bold),
          ),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Text(
                'Your emergency SOS alert was submitted successfully.',
              ),
              const SizedBox(height: 12),
              Container(
                padding: const EdgeInsets.all(10),
                decoration: BoxDecoration(
                  color: Colors.grey.shade100,
                  borderRadius: BorderRadius.circular(8),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'Incident ID: ${incident.id}',
                      style: const TextStyle(
                        fontWeight: FontWeight.w600,
                        fontSize: 12,
                      ),
                    ),
                    const SizedBox(height: 4),
                    Text(
                      'Status: ${incident.status} • Severity: ${incident.severity}',
                      style: TextStyle(
                        fontSize: 11,
                        color: Colors.grey.shade800,
                      ),
                    ),
                    const SizedBox(height: 4),
                    Text(
                      'Coordinates: ${incident.latitude.toStringAsFixed(4)}, ${incident.longitude.toStringAsFixed(4)}',
                      style: TextStyle(
                        fontSize: 11,
                        color: Colors.grey.shade700,
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ),
          actions: [
            FilledButton(
              onPressed: () => Navigator.pop(context),
              child: const Text('OK'),
            ),
          ],
        ),
      );
    } on LocationServiceDisabledException catch (e) {
      if (!mounted) return;
      setState(() {
        _isTriggeringSos = false;
      });
      await _showLocationActionDialog(
        title: 'Location Services Disabled',
        message: e.message,
        actionLabel: 'Open Location Settings',
        onAction: () => _locationService.openLocationSettings(),
      );
    } on LocationPermissionPermanentlyDeniedException catch (e) {
      if (!mounted) return;
      setState(() {
        _isTriggeringSos = false;
      });
      await _showLocationActionDialog(
        title: 'Location Permission Required',
        message: e.message,
        actionLabel: 'Open App Settings',
        onAction: () => _locationService.openAppSettings(),
      );
    } on LocationPermissionDeniedException catch (e) {
      if (!mounted) return;
      setState(() {
        _isTriggeringSos = false;
      });
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(e.message),
          backgroundColor: Colors.red.shade800,
        ),
      );
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() {
        _isTriggeringSos = false;
      });
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text('SOS Failed: ${e.message}'),
          backgroundColor: Colors.red.shade800,
        ),
      );
    } catch (_) {
      if (!mounted) return;
      setState(() {
        _isTriggeringSos = false;
      });
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: const Text(
            'Unable to trigger SOS. Please check your network and location settings.',
          ),
          backgroundColor: Colors.red.shade800,
        ),
      );
    } finally {
      if (mounted && _isTriggeringSos) {
        setState(() {
          _isTriggeringSos = false;
        });
      }
    }
  }

  Future<void> _showLocationActionDialog({
    required String title,
    required String message,
    required String actionLabel,
    required Future<bool> Function() onAction,
  }) async {
    await showDialog<void>(
      context: context,
      builder: (context) => AlertDialog(
        icon: const Icon(
          Icons.location_off_outlined,
          color: Colors.orange,
          size: 36,
        ),
        title: Text(title),
        content: Text(message),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: const Text('Cancel'),
          ),
          FilledButton(
            onPressed: () {
              Navigator.pop(context);
              onAction();
            },
            child: Text(actionLabel),
          ),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    if (_currentUser?.isVolunteer == true) {
      return VolunteerDashboardScreen(
        currentUser: _currentUser,
        authService: _authService,
        incidentService: _incidentService,
      );
    }

    final theme = Theme.of(context);
    final userName = _currentUser?.fullName.isNotEmpty == true
        ? _currentUser!.fullName.split(' ').first
        : 'Citizen';

    return Scaffold(
      appBar: AppBar(
        title: const Text(
          'SWAYAM',
          style: TextStyle(fontWeight: FontWeight.bold, letterSpacing: 1),
        ),
        actions: [
          IconButton(
            icon: const Icon(Icons.account_circle_outlined),
            tooltip: 'My Profile',
            onPressed: () {
              Navigator.pushNamed(context, '/profile');
            },
          ),
        ],
      ),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.symmetric(horizontal: 20.0, vertical: 16.0),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              // 1. User Greeting Banner
              Card(
                elevation: 0,
                color: theme.colorScheme.surfaceContainerHighest.withValues(
                  alpha: 0.5,
                ),
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(12),
                ),
                child: Padding(
                  padding: const EdgeInsets.all(16.0),
                  child: Row(
                    children: [
                      CircleAvatar(
                        radius: 24,
                        backgroundColor: theme.colorScheme.primaryContainer,
                        child: Icon(
                          Icons.person,
                          color: theme.colorScheme.onPrimaryContainer,
                        ),
                      ),
                      const SizedBox(width: 16),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              _isLoadingUser
                                  ? 'Welcome back'
                                  : 'Hello, $userName',
                              style: theme.textTheme.titleMedium?.copyWith(
                                fontWeight: FontWeight.bold,
                              ),
                            ),
                            const SizedBox(height: 2),
                            Text(
                              'Emergency Response Network Active',
                              style: theme.textTheme.bodySmall?.copyWith(
                                color: theme.colorScheme.onSurfaceVariant,
                              ),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                ),
              ),
              const SizedBox(height: 20),

              // 2. Emergency SOS Action Card
              Card(
                elevation: 3,
                color: const Color(0xFFFFEBEE), // Alert background
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(16),
                  side: const BorderSide(color: Color(0xFFD32F2F), width: 1.5),
                ),
                child: Padding(
                  padding: const EdgeInsets.all(20.0),
                  child: Column(
                    children: [
                      Row(
                        mainAxisAlignment: MainAxisAlignment.center,
                        children: [
                          Container(
                            padding: const EdgeInsets.all(12),
                            decoration: const BoxDecoration(
                              color: Color(0xFFD32F2F),
                              shape: BoxShape.circle,
                            ),
                            child: const Icon(
                              Icons.emergency,
                              color: Colors.white,
                              size: 36,
                            ),
                          ),
                          const SizedBox(width: 14),
                          Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              const Text(
                                'EMERGENCY SOS',
                                style: TextStyle(
                                  fontSize: 18,
                                  fontWeight: FontWeight.bold,
                                  color: Color(0xFFB71C1C),
                                  letterSpacing: 1.2,
                                ),
                              ),
                              Text(
                                'Instant coordinates broadcast',
                                style: TextStyle(
                                  fontSize: 12,
                                  color: Colors.grey.shade700,
                                ),
                              ),
                            ],
                          ),
                        ],
                      ),
                      const SizedBox(height: 16),
                      if (_isTriggeringSos) ...[
                        const Column(
                          children: [
                            SizedBox(
                              height: 24,
                              width: 24,
                              child: CircularProgressIndicator(
                                strokeWidth: 2.5,
                                valueColor: AlwaysStoppedAnimation<Color>(
                                  Color(0xFFD32F2F),
                                ),
                              ),
                            ),
                            SizedBox(height: 10),
                            Text(
                              'Acquiring location & transmitting SOS alert...',
                              style: TextStyle(
                                fontSize: 13,
                                fontWeight: FontWeight.w600,
                                color: Color(0xFFB71C1C),
                              ),
                            ),
                          ],
                        ),
                      ] else ...[
                        SizedBox(
                          width: double.infinity,
                          child: ElevatedButton.icon(
                            key: const Key('sos_trigger_button'),
                            onPressed: _handleSosTap,
                            icon: const Icon(
                              Icons.warning,
                              color: Colors.white,
                            ),
                            label: const Text(
                              'TRIGGER SOS',
                              style: TextStyle(
                                fontSize: 16,
                                fontWeight: FontWeight.bold,
                                letterSpacing: 1,
                                color: Colors.white,
                              ),
                            ),
                            style: ElevatedButton.styleFrom(
                              backgroundColor: const Color(0xFFD32F2F),
                              foregroundColor: Colors.white,
                              padding: const EdgeInsets.symmetric(vertical: 14),
                              shape: RoundedRectangleBorder(
                                borderRadius: BorderRadius.circular(10),
                              ),
                            ),
                          ),
                        ),
                      ],
                    ],
                  ),
                ),
              ),
              const SizedBox(height: 24),

              // 3. Quick Action Sections
              Text(
                'Emergency Services & Tools',
                style: theme.textTheme.titleMedium?.copyWith(
                  fontWeight: FontWeight.bold,
                ),
              ),
              const SizedBox(height: 12),

              // Emergency Contacts Entry (Step 8.4 active)
              _DashboardActionTile(
                icon: Icons.contact_phone,
                iconColor: Colors.blue.shade700,
                title: 'Emergency Contacts',
                subtitle: 'Manage trusted contacts notified during emergencies',
                badgeText: 'Active',
                badgeColor: Colors.blue.shade50,
                badgeTextColor: Colors.blue.shade800,
                onTap: () {
                  Navigator.pushNamed(context, '/contacts');
                },
              ),
              const SizedBox(height: 10),

              // Report Incident Entry (Step 8.6 Active)
              _DashboardActionTile(
                icon: Icons.add_alert_outlined,
                iconColor: Colors.orange.shade800,
                title: 'Report Incident',
                subtitle: 'Report fire, road accident, or hazard with photo',
                badgeText: 'Active',
                badgeColor: Colors.orange.shade50,
                badgeTextColor: Colors.orange.shade900,
                onTap: () {
                  Navigator.pushNamed(context, '/report-incident');
                },
              ),
              const SizedBox(height: 10),

              // Incident History Entry (Step 8.7 Active)
              _DashboardActionTile(
                icon: Icons.history,
                iconColor: Colors.purple.shade700,
                title: 'Incident History',
                subtitle:
                    'Track status and updates on your reported emergencies',
                badgeText: 'Active',
                badgeColor: Colors.purple.shade50,
                badgeTextColor: Colors.purple.shade900,
                onTap: () {
                  Navigator.pushNamed(context, '/incident-history');
                },
              ),
              const SizedBox(height: 10),

              // Profile Entry
              _DashboardActionTile(
                icon: Icons.person_outline,
                iconColor: Colors.teal.shade700,
                title: 'User Profile & Settings',
                subtitle: 'View citizen details and account session',
                onTap: () {
                  Navigator.pushNamed(context, '/profile');
                },
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _DashboardActionTile extends StatelessWidget {
  final IconData icon;
  final Color iconColor;
  final String title;
  final String subtitle;
  final String? badgeText;
  final Color? badgeColor;
  final Color? badgeTextColor;
  final VoidCallback onTap;

  const _DashboardActionTile({
    required this.icon,
    required this.iconColor,
    required this.title,
    required this.subtitle,
    this.badgeText,
    this.badgeColor,
    this.badgeTextColor,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return Card(
      elevation: 0,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(12),
        side: BorderSide(color: theme.colorScheme.outlineVariant),
      ),
      child: InkWell(
        borderRadius: BorderRadius.circular(12),
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 16.0, vertical: 14.0),
          child: Row(
            children: [
              Container(
                padding: const EdgeInsets.all(10),
                decoration: BoxDecoration(
                  color: iconColor.withValues(alpha: 0.12),
                  borderRadius: BorderRadius.circular(10),
                ),
                child: Icon(icon, color: iconColor, size: 26),
              ),
              const SizedBox(width: 14),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        Flexible(
                          child: Text(
                            title,
                            style: const TextStyle(
                              fontWeight: FontWeight.bold,
                              fontSize: 15,
                            ),
                          ),
                        ),
                        if (badgeText != null) ...[
                          const SizedBox(width: 8),
                          Container(
                            padding: const EdgeInsets.symmetric(
                              horizontal: 6,
                              vertical: 2,
                            ),
                            decoration: BoxDecoration(
                              color:
                                  badgeColor ??
                                  theme.colorScheme.secondaryContainer,
                              borderRadius: BorderRadius.circular(4),
                            ),
                            child: Text(
                              badgeText!,
                              style: TextStyle(
                                fontSize: 10,
                                fontWeight: FontWeight.bold,
                                color:
                                    badgeTextColor ??
                                    theme.colorScheme.onSecondaryContainer,
                              ),
                            ),
                          ),
                        ],
                      ],
                    ),
                    const SizedBox(height: 3),
                    Text(
                      subtitle,
                      style: theme.textTheme.bodySmall?.copyWith(
                        color: theme.colorScheme.onSurfaceVariant,
                      ),
                    ),
                  ],
                ),
              ),
              const Icon(Icons.chevron_right, color: Colors.grey),
            ],
          ),
        ),
      ),
    );
  }
}
