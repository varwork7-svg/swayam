import 'dart:math' as math;
import 'package:flutter/material.dart';
import 'package:intl/intl.dart';

import '../../core/network/api_client.dart';
import '../../models/incident.dart';
import '../../models/user.dart';
import '../../models/volunteer_profile.dart';
import '../../services/auth_service.dart';
import '../../services/incident_service.dart';
import '../../services/location_service.dart';
import '../../services/volunteer_service.dart';

/// Read-only dashboard for registered emergency volunteers (Phase 9.5B & Phase 14).
///
/// Displays active pending emergency incidents awaiting volunteer response,
/// on-duty availability controls, live GPS sync for nearest-N matching,
/// pull-to-refresh, and distance calculation.
class VolunteerDashboardScreen extends StatefulWidget {
  final User? currentUser;
  final AuthService? authService;
  final IncidentService? incidentService;
  final VolunteerService? volunteerService;
  final LocationService? locationService;

  const VolunteerDashboardScreen({
    super.key,
    this.currentUser,
    this.authService,
    this.incidentService,
    this.volunteerService,
    this.locationService,
  });

  @override
  State<VolunteerDashboardScreen> createState() =>
      _VolunteerDashboardScreenState();
}

class _VolunteerDashboardScreenState extends State<VolunteerDashboardScreen> {
  late final AuthService _authService;
  late final IncidentService _incidentService;
  late final VolunteerService _volunteerService;
  late final LocationService _locationService;

  User? _currentUser;
  VolunteerProfile? _volunteerProfile;
  List<Incident> _incidents = [];
  bool _isLoading = true;
  bool _isUpdatingStatus = false;
  bool _isSyncingLocation = false;
  String? _errorMessage;

  @override
  void initState() {
    super.initState();
    _authService = widget.authService ?? AuthService();
    _incidentService = widget.incidentService ?? IncidentService();
    _volunteerService = widget.volunteerService ?? VolunteerService();
    _locationService = widget.locationService ?? LocationService();
    _currentUser = widget.currentUser;

    if (_currentUser == null) {
      _loadCurrentUser();
    }
    _loadVolunteerProfile();
    _loadPendingIncidents();
  }

  Future<void> _loadCurrentUser() async {
    try {
      final user = await _authService.getCurrentUser();
      if (!mounted) return;
      setState(() {
        _currentUser = user;
      });
    } catch (_) {
      // Non-fatal if user profile fails to load in background
    }
  }

  Future<void> _loadVolunteerProfile() async {
    try {
      final profile = await _volunteerService.getProfile();
      if (!mounted) return;
      setState(() {
        _volunteerProfile = profile;
      });
    } catch (_) {
      // Non-fatal if volunteer profile is not initialized yet
    }
  }

  Future<void> _toggleAvailability(bool newValue) async {
    setState(() {
      _isUpdatingStatus = true;
    });
    try {
      final updated =
          await _volunteerService.updateAvailability(isAvailable: newValue);
      if (!mounted) return;
      setState(() {
        _volunteerProfile = updated;
        _isUpdatingStatus = false;
      });
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(
            newValue
                ? 'You are now ON DUTY. Available for nearest emergency dispatches.'
                : 'You are now OFF DUTY. You will not receive emergency dispatch alerts.',
          ),
          backgroundColor:
              newValue ? const Color(0xFF2E7D32) : Colors.grey.shade800,
        ),
      );
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _isUpdatingStatus = false;
      });
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text('Failed to update duty status: $e'),
          backgroundColor: Colors.red.shade800,
        ),
      );
    }
  }

  Future<void> _syncLiveLocation() async {
    setState(() {
      _isSyncingLocation = true;
    });
    try {
      final position = await _locationService.getCurrentLocation();
      final updated = await _volunteerService.updateLocation(
        latitude: position.latitude,
        longitude: position.longitude,
      );
      if (!mounted) return;
      setState(() {
        _volunteerProfile = updated;
        _isSyncingLocation = false;
      });
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Live GPS location synchronized with dispatch engine.'),
          backgroundColor: Color(0xFF2E7D32),
        ),
      );
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _isSyncingLocation = false;
      });
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text('Failed to sync location: $e'),
          backgroundColor: Colors.red.shade800,
        ),
      );
    }
  }

  double? _calculateDistanceKm(
    double lat1,
    double lon1,
    double lat2,
    double lon2,
  ) {
    const earthRadiusKm = 6371.0;
    final dLat = (lat2 - lat1) * (math.pi / 180.0);
    final dLon = (lon2 - lon1) * (math.pi / 180.0);
    final a =
        math.sin(dLat / 2) * math.sin(dLat / 2) +
        math.cos(lat1 * (math.pi / 180.0)) *
            math.cos(lat2 * (math.pi / 180.0)) *
            math.sin(dLon / 2) *
            math.sin(dLon / 2);
    final c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a));
    return earthRadiusKm * c;
  }

  Future<void> _loadPendingIncidents() async {
    setState(() {
      _isLoading = true;
      _errorMessage = null;
    });

    _loadVolunteerProfile();

    try {
      final incidents = await _incidentService.getPendingIncidents();
      if (!mounted) return;
      setState(() {
        _incidents = incidents;
        _isLoading = false;
      });
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() {
        _errorMessage = e.message;
        _isLoading = false;
      });
    } catch (_) {
      if (!mounted) return;
      setState(() {
        _errorMessage = 'Failed to load pending incidents. Please retry.';
        _isLoading = false;
      });
    }
  }

  Color _severityColor(String severity) {
    switch (severity.toUpperCase()) {
      case 'CRITICAL':
        return const Color(0xFFB71C1C);
      case 'HIGH':
        return const Color(0xFFE65100);
      case 'MEDIUM':
        return const Color(0xFFF57F17);
      case 'LOW':
        return const Color(0xFF2E7D32);
      default:
        return Colors.grey.shade700;
    }
  }

  Color _severityBackground(String severity) {
    switch (severity.toUpperCase()) {
      case 'CRITICAL':
        return const Color(0xFFFFEBEE);
      case 'HIGH':
        return const Color(0xFFFFF3E0);
      case 'MEDIUM':
        return const Color(0xFFFFFDE7);
      case 'LOW':
        return const Color(0xFFE8F5E9);
      default:
        return Colors.grey.shade100;
    }
  }

  String _formatDateTime(DateTime dateTime) {
    try {
      return DateFormat('MMM d, yyyy • h:mm a').format(dateTime.toLocal());
    } catch (_) {
      return dateTime.toIso8601String();
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final volunteerName = _currentUser?.fullName.isNotEmpty == true
        ? _currentUser!.fullName.split(' ').first
        : 'Volunteer';

    return Scaffold(
      appBar: AppBar(
        title: const Text(
          'SWAYAM Volunteer',
          style: TextStyle(fontWeight: FontWeight.bold, letterSpacing: 0.5),
        ),
        actions: [
          IconButton(
            key: const Key('volunteer_sos_appbar_button'),
            icon: const Icon(Icons.emergency, color: Color(0xFFD32F2F)),
            tooltip: 'Emergency SOS',
            onPressed: () => Navigator.pushNamed(context, '/sos'),
          ),
          IconButton(
            key: const Key('sync_gps_button'),
            icon: _isSyncingLocation
                ? const SizedBox(
                    width: 18,
                    height: 18,
                    child: CircularProgressIndicator(strokeWidth: 2),
                  )
                : const Icon(Icons.my_location),
            tooltip: 'Sync GPS Location',
            onPressed: _isSyncingLocation ? null : _syncLiveLocation,
          ),
          IconButton(
            key: const Key('assigned_incidents_nav_button'),
            icon: const Icon(Icons.assignment_ind_outlined),
            tooltip: 'My Assigned Incidents',
            onPressed: () async {
              await Navigator.pushNamed(context, '/assigned-incidents');
              if (mounted) {
                _loadPendingIncidents();
              }
            },
          ),
          IconButton(
            icon: const Icon(Icons.refresh),
            tooltip: 'Refresh Incidents',
            onPressed: _loadPendingIncidents,
          ),
          IconButton(
            key: const Key('volunteer_appbar_profile_button'),
            icon: const Icon(Icons.account_circle_outlined),
            tooltip: 'My Profile',
            onPressed: () {
              Navigator.pushNamed(context, '/profile');
            },
          ),
        ],
      ),
      drawer: _buildVolunteerDrawer(context, theme, volunteerName),
      body: SafeArea(
        child: RefreshIndicator(
          onRefresh: _loadPendingIncidents,
          child: CustomScrollView(
            physics: const AlwaysScrollableScrollPhysics(),
            slivers: [
              SliverToBoxAdapter(
                child: Padding(
                  padding: const EdgeInsets.fromLTRB(16, 16, 16, 12),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      // 1. Volunteer Identity Card / Banner
                      // 1. Volunteer Identity & Duty Status Card
                      Card(
                        key: const Key('volunteer_duty_status_card'),
                        elevation: 0,
                        color: (_volunteerProfile?.isAvailable ?? false)
                            ? const Color(0xFFE8F5E9)
                            : theme.colorScheme.primaryContainer.withValues(
                                alpha: 0.35,
                              ),
                        shape: RoundedRectangleBorder(
                          borderRadius: BorderRadius.circular(14),
                          side: BorderSide(
                            color: (_volunteerProfile?.isAvailable ?? false)
                                ? const Color(0xFF81C784)
                                : theme.colorScheme.primary.withValues(
                                    alpha: 0.25,
                                  ),
                          ),
                        ),
                        child: Padding(
                          padding: const EdgeInsets.all(16.0),
                          child: Row(
                            children: [
                              Container(
                                padding: const EdgeInsets.all(12),
                                decoration: BoxDecoration(
                                  color: (_volunteerProfile?.isAvailable ?? false)
                                      ? const Color(0xFF2E7D32)
                                      : theme.colorScheme.primary,
                                  shape: BoxShape.circle,
                                ),
                                child: const Icon(
                                  Icons.volunteer_activism,
                                  color: Colors.white,
                                  size: 26,
                                ),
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
                                            'Hello, $volunteerName',
                                            overflow: TextOverflow.ellipsis,
                                            maxLines: 1,
                                            style: theme.textTheme.titleMedium
                                                ?.copyWith(
                                                  fontWeight: FontWeight.bold,
                                                ),
                                          ),
                                        ),
                                        const SizedBox(width: 8),
                                        Container(
                                          padding: const EdgeInsets.symmetric(
                                            horizontal: 7,
                                            vertical: 2,
                                          ),
                                          decoration: BoxDecoration(
                                            color: theme.colorScheme.primary,
                                            borderRadius:
                                                BorderRadius.circular(4),
                                          ),
                                          child: const Text(
                                            'VOLUNTEER',
                                            style: TextStyle(
                                              fontSize: 10,
                                              fontWeight: FontWeight.bold,
                                              color: Colors.white,
                                              letterSpacing: 0.5,
                                            ),
                                          ),
                                        ),
                                      ],
                                    ),
                                    const SizedBox(height: 3),
                                    Text(
                                      'Emergency Responder Active • Live Incident Feed',
                                      style: theme.textTheme.bodySmall
                                          ?.copyWith(
                                            color: theme
                                                .colorScheme
                                                .onSurfaceVariant,
                                          ),
                                    ),
                                  ],
                                ),
                              ),
                              if (_isUpdatingStatus)
                                const SizedBox(
                                  width: 24,
                                  height: 24,
                                  child: CircularProgressIndicator(
                                    strokeWidth: 2,
                                  ),
                                )
                              else
                                Switch(
                                  key: const Key(
                                    'volunteer_availability_switch',
                                  ),
                                  value:
                                      _volunteerProfile?.isAvailable ?? false,
                                  onChanged: _toggleAvailability,
                                  activeColor: const Color(0xFF2E7D32),
                                ),
                            ],
                          ),
                        ),
                      ),
                      const SizedBox(height: 16),

                      // 2. My Assigned Incidents Navigation Card
                      Card(
                        key: const Key('my_assigned_incidents_card'),
                        elevation: 0,
                        color: theme.colorScheme.surfaceContainerHighest
                            .withValues(alpha: 0.35),
                        shape: RoundedRectangleBorder(
                          borderRadius: BorderRadius.circular(14),
                          side: BorderSide(
                            color: theme.colorScheme.outlineVariant,
                          ),
                        ),
                        child: InkWell(
                          key: const Key('my_assigned_incidents_button'),
                          borderRadius: BorderRadius.circular(14),
                          onTap: () async {
                            await Navigator.pushNamed(
                              context,
                              '/assigned-incidents',
                            );
                            if (mounted) {
                              _loadPendingIncidents();
                            }
                          },
                          child: Padding(
                            padding: const EdgeInsets.symmetric(
                              horizontal: 16.0,
                              vertical: 14.0,
                            ),
                            child: Row(
                              children: [
                                Container(
                                  padding: const EdgeInsets.all(10),
                                  decoration: BoxDecoration(
                                    color: theme.colorScheme.primaryContainer,
                                    borderRadius: BorderRadius.circular(10),
                                  ),
                                  child: Icon(
                                    Icons.assignment_ind_outlined,
                                    color: theme.colorScheme.onPrimaryContainer,
                                    size: 24,
                                  ),
                                ),
                                const SizedBox(width: 14),
                                Expanded(
                                  child: Column(
                                    crossAxisAlignment:
                                        CrossAxisAlignment.start,
                                    children: [
                                      Text(
                                        'My Assigned Incidents',
                                        style: theme.textTheme.titleMedium
                                            ?.copyWith(
                                              fontWeight: FontWeight.bold,
                                            ),
                                      ),
                                      const SizedBox(height: 2),
                                      Text(
                                        'Track active responses and update status',
                                        style: theme.textTheme.bodySmall
                                            ?.copyWith(
                                              color: theme
                                                  .colorScheme
                                                  .onSurfaceVariant,
                                            ),
                                      ),
                                    ],
                                  ),
                                ),
                                Icon(
                                  Icons.chevron_right,
                                  color: Colors.grey.shade400,
                                ),
                              ],
                            ),
                          ),
                        ),
                      ),
                      const SizedBox(height: 20),

                      // 3. Section Heading with Incident Count Badge
                      Row(
                        mainAxisAlignment: MainAxisAlignment.spaceBetween,
                        children: [
                          Expanded(
                            child: Text(
                              'Pending Emergency Incidents',
                              overflow: TextOverflow.ellipsis,
                              maxLines: 1,
                              style: theme.textTheme.titleMedium?.copyWith(
                                fontWeight: FontWeight.bold,
                              ),
                            ),
                          ),
                          if (!_isLoading && _errorMessage == null)
                            Container(
                              padding: const EdgeInsets.symmetric(
                                horizontal: 9,
                                vertical: 3,
                              ),
                              decoration: BoxDecoration(
                                color: Colors.orange.shade50,
                                borderRadius: BorderRadius.circular(12),
                                border: Border.all(
                                  color: Colors.orange.shade300,
                                ),
                              ),
                              child: Text(
                                '${_incidents.length} Pending',
                                style: TextStyle(
                                  fontSize: 12,
                                  fontWeight: FontWeight.bold,
                                  color: Colors.orange.shade900,
                                ),
                              ),
                            ),
                        ],
                      ),
                      const SizedBox(height: 8),
                      Text(
                        'Incidents waiting for emergency response. Tap an incident to view details.',
                        style: theme.textTheme.bodySmall?.copyWith(
                          color: theme.colorScheme.onSurfaceVariant,
                        ),
                      ),
                      const SizedBox(height: 12),
                    ],
                  ),
                ),
              ),

              // 3. Dynamic Section: Loading, Error, Empty, or List
              if (_isLoading)
                const SliverFillRemaining(
                  hasScrollBody: false,
                  child: Center(
                    child: Padding(
                      padding: EdgeInsets.all(32.0),
                      child: Column(
                        mainAxisAlignment: MainAxisAlignment.center,
                        children: [
                          CircularProgressIndicator(
                            key: Key('volunteer_loading_indicator'),
                          ),
                          SizedBox(height: 16),
                          Text(
                            'Fetching pending emergency incidents...',
                            style: TextStyle(fontSize: 13, color: Colors.grey),
                          ),
                        ],
                      ),
                    ),
                  ),
                )
              else if (_errorMessage != null)
                SliverFillRemaining(
                  hasScrollBody: false,
                  child: Center(
                    child: Padding(
                      padding: const EdgeInsets.all(24.0),
                      child: Column(
                        mainAxisAlignment: MainAxisAlignment.center,
                        children: [
                          Icon(
                            Icons.error_outline_rounded,
                            size: 56,
                            color: Colors.red.shade700,
                          ),
                          const SizedBox(height: 16),
                          Text(
                            'Unable to Load Incidents',
                            textAlign: TextAlign.center,
                            style: theme.textTheme.titleMedium?.copyWith(
                              fontWeight: FontWeight.bold,
                            ),
                          ),
                          const SizedBox(height: 8),
                          Text(
                            _errorMessage!,
                            textAlign: TextAlign.center,
                            style: theme.textTheme.bodyMedium?.copyWith(
                              color: Colors.grey.shade700,
                            ),
                          ),
                          const SizedBox(height: 20),
                          ElevatedButton.icon(
                            key: const Key('retry_pending_incidents_button'),
                            onPressed: _loadPendingIncidents,
                            icon: const Icon(Icons.refresh),
                            label: const Text('Retry'),
                          ),
                        ],
                      ),
                    ),
                  ),
                )
              else if (_incidents.isEmpty)
                SliverFillRemaining(
                  hasScrollBody: false,
                  child: Center(
                    child: Padding(
                      padding: const EdgeInsets.all(32.0),
                      child: Column(
                        mainAxisAlignment: MainAxisAlignment.center,
                        children: [
                          Container(
                            padding: const EdgeInsets.all(18),
                            decoration: BoxDecoration(
                              color: Colors.green.shade50,
                              shape: BoxShape.circle,
                            ),
                            child: Icon(
                              Icons.check_circle_outline,
                              size: 48,
                              color: Colors.green.shade700,
                            ),
                          ),
                          const SizedBox(height: 16),
                          Text(
                            'No Pending Incidents',
                            textAlign: TextAlign.center,
                            style: theme.textTheme.titleMedium?.copyWith(
                              fontWeight: FontWeight.bold,
                            ),
                          ),
                          const SizedBox(height: 8),
                          Text(
                            'There are currently no emergency incidents awaiting volunteer response.\nPull down to refresh.',
                            textAlign: TextAlign.center,
                            style: theme.textTheme.bodySmall?.copyWith(
                              color: theme.colorScheme.onSurfaceVariant,
                            ),
                          ),
                          const SizedBox(height: 20),
                          OutlinedButton.icon(
                            onPressed: _loadPendingIncidents,
                            icon: const Icon(Icons.refresh, size: 18),
                            label: const Text('Refresh Feed'),
                          ),
                        ],
                      ),
                    ),
                  ),
                )
              else
                SliverPadding(
                  padding: const EdgeInsets.fromLTRB(16, 0, 16, 24),
                  sliver: SliverList(
                    delegate: SliverChildBuilderDelegate((context, index) {
                      final incident = _incidents[index];
                      return Padding(
                        padding: const EdgeInsets.only(bottom: 12.0),
                        child: _buildIncidentCard(incident, theme),
                      );
                    }, childCount: _incidents.length),
                  ),
                ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildIncidentCard(Incident incident, ThemeData theme) {
    final locationText =
        (incident.address != null && incident.address!.trim().isNotEmpty)
        ? incident.address!
        : '${incident.latitude.toStringAsFixed(4)}, ${incident.longitude.toStringAsFixed(4)}';

    return Card(
      elevation: 0,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(14),
        side: BorderSide(color: theme.colorScheme.outlineVariant),
      ),
      child: InkWell(
        borderRadius: BorderRadius.circular(14),
        onTap: () async {
          await Navigator.pushNamed(
            context,
            '/incident-details',
            arguments: incident.id,
          );
          if (mounted) {
            _loadPendingIncidents();
          }
        },
        child: Padding(
          padding: const EdgeInsets.all(16.0),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              // 1. Header: Title and Chevron
              Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Expanded(
                    child: Text(
                      incident.displayTitle,
                      style: const TextStyle(
                        fontSize: 16,
                        fontWeight: FontWeight.bold,
                      ),
                    ),
                  ),
                  const SizedBox(width: 8),
                  Icon(Icons.chevron_right, color: Colors.grey.shade400),
                ],
              ),
              const SizedBox(height: 8),

              // 2. Badges Row: Type, Severity, Status
              Wrap(
                spacing: 8,
                runSpacing: 6,
                children: [
                  _Badge(
                    text: incident.incidentTypeLabel,
                    backgroundColor: theme.colorScheme.secondaryContainer
                        .withValues(alpha: 0.5),
                    textColor: theme.colorScheme.onSecondaryContainer,
                  ),
                  _Badge(
                    text: incident.severityLabel,
                    backgroundColor: _severityBackground(incident.severity),
                    textColor: _severityColor(incident.severity),
                  ),
                  _Badge(
                    text: incident.statusLabel,
                    backgroundColor: Colors.orange.shade50,
                    textColor: Colors.orange.shade900,
                  ),
                  if (_volunteerProfile?.currentLatitude != null &&
                      _volunteerProfile?.currentLongitude != null) ...[
                    Builder(
                      builder: (context) {
                        final dist = _calculateDistanceKm(
                          _volunteerProfile!.currentLatitude!,
                          _volunteerProfile!.currentLongitude!,
                          incident.latitude,
                          incident.longitude,
                        );
                        if (dist == null) return const SizedBox.shrink();
                        return _Badge(
                          text: '${dist.toStringAsFixed(1)} km away',
                          backgroundColor: Colors.blue.shade50,
                          textColor: Colors.blue.shade900,
                        );
                      },
                    ),
                  ],
                ],
              ),

              // 3. Optional Description
              if (incident.description != null &&
                  incident.description!.trim().isNotEmpty) ...[
                const SizedBox(height: 10),
                Text(
                  incident.description!,
                  maxLines: 2,
                  overflow: TextOverflow.ellipsis,
                  style: theme.textTheme.bodyMedium?.copyWith(
                    color: Colors.grey.shade800,
                  ),
                ),
              ],
              const SizedBox(height: 12),
              const Divider(height: 1),
              const SizedBox(height: 10),

              // 4. Metadata: Location and Created Time
              Row(
                children: [
                  Icon(
                    Icons.location_on_outlined,
                    size: 16,
                    color: Colors.grey.shade600,
                  ),
                  const SizedBox(width: 4),
                  Expanded(
                    child: Text(
                      locationText,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: TextStyle(
                        fontSize: 12,
                        color: Colors.grey.shade700,
                      ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 4),
              Row(
                children: [
                  Icon(
                    Icons.access_time,
                    size: 16,
                    color: Colors.grey.shade600,
                  ),
                  const SizedBox(width: 4),
                  Expanded(
                    child: Text(
                      _formatDateTime(incident.createdAt),
                      overflow: TextOverflow.ellipsis,
                      maxLines: 1,
                      style: TextStyle(fontSize: 12, color: Colors.grey.shade600),
                    ),
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildVolunteerDrawer(
    BuildContext context,
    ThemeData theme,
    String volunteerName,
  ) {
    return Drawer(
      child: SafeArea(
        top: false,
        child: ListView(
          padding: EdgeInsets.zero,
          children: [
            Container(
              padding: const EdgeInsets.fromLTRB(16, 44, 16, 14),
              decoration: BoxDecoration(
                color: theme.colorScheme.primary,
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                mainAxisSize: MainAxisSize.min,
                children: [
                  Row(
                    children: [
                      Container(
                        padding: const EdgeInsets.all(7),
                        decoration: const BoxDecoration(
                          color: Colors.white24,
                          shape: BoxShape.circle,
                        ),
                        child: const Icon(
                          Icons.volunteer_activism,
                          color: Colors.white,
                          size: 24,
                        ),
                      ),
                      const SizedBox(width: 12),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              volunteerName,
                              style: const TextStyle(
                                color: Colors.white,
                                fontSize: 16,
                                fontWeight: FontWeight.bold,
                              ),
                            ),
                            Container(
                              margin: const EdgeInsets.only(top: 3),
                              padding: const EdgeInsets.symmetric(
                                horizontal: 6,
                                vertical: 2,
                              ),
                              decoration: BoxDecoration(
                                color: Colors.white,
                                borderRadius: BorderRadius.circular(4),
                              ),
                              child: Text(
                                'VOLUNTEER',
                                style: TextStyle(
                                  fontSize: 9,
                                  fontWeight: FontWeight.bold,
                                  color: theme.colorScheme.primary,
                                  letterSpacing: 0.5,
                                ),
                              ),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 8),
                  const Text(
                    'Emergency Tools & Citizen Services',
                    style: TextStyle(
                      color: Colors.white70,
                      fontSize: 11,
                    ),
                  ),
                ],
              ),
            ),
          ListTile(
            key: const Key('volunteer_sos_nav_button'),
            dense: true,
            leading: const Icon(Icons.emergency, color: Color(0xFFD32F2F)),
            title: const Text(
              'Emergency SOS',
              style: TextStyle(fontWeight: FontWeight.w600),
            ),
            subtitle: const Text('Broadcast distress signal with GPS'),
            onTap: () {
              Navigator.pop(context);
              Navigator.pushNamed(context, '/sos');
            },
          ),
          ListTile(
            key: const Key('volunteer_report_incident_nav_button'),
            dense: true,
            leading: Icon(
              Icons.add_alert_outlined,
              color: Colors.orange.shade800,
            ),
            title: const Text(
              'Report Incident',
              style: TextStyle(fontWeight: FontWeight.w600),
            ),
            subtitle: const Text('Report fire, road accident, or hazard'),
            onTap: () {
              Navigator.pop(context);
              Navigator.pushNamed(context, '/report-incident');
            },
          ),
          ListTile(
            key: const Key('volunteer_incident_history_nav_button'),
            dense: true,
            leading: Icon(
              Icons.history,
              color: Colors.purple.shade700,
            ),
            title: const Text(
              'Incident History',
              style: TextStyle(fontWeight: FontWeight.w600),
            ),
            subtitle: const Text('View your reported emergencies'),
            onTap: () {
              Navigator.pop(context);
              Navigator.pushNamed(context, '/incident-history');
            },
          ),
          ListTile(
            key: const Key('volunteer_contacts_nav_button'),
            dense: true,
            leading: Icon(
              Icons.contact_phone_outlined,
              color: Colors.blue.shade700,
            ),
            title: const Text(
              'Emergency Contacts',
              style: TextStyle(fontWeight: FontWeight.w600),
            ),
            subtitle: const Text('Manage trusted emergency contacts'),
            onTap: () {
              Navigator.pop(context);
              Navigator.pushNamed(context, '/contacts');
            },
          ),
          const Divider(height: 1),
          ListTile(
            key: const Key('volunteer_profile_nav_button'),
            dense: true,
            leading: const Icon(Icons.account_circle_outlined),
            title: const Text('Profile & Settings'),
            subtitle: const Text('View volunteer profile & account session'),
            onTap: () {
              Navigator.pop(context);
              Navigator.pushNamed(context, '/profile');
            },
          ),
        ],
      ),
    ),
  );
}
}

class _Badge extends StatelessWidget {
  final String text;
  final Color backgroundColor;
  final Color textColor;

  const _Badge({
    required this.text,
    required this.backgroundColor,
    required this.textColor,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
      decoration: BoxDecoration(
        color: backgroundColor,
        borderRadius: BorderRadius.circular(6),
      ),
      child: Text(
        text,
        style: TextStyle(
          fontSize: 11,
          fontWeight: FontWeight.w600,
          color: textColor,
        ),
      ),
    );
  }
}

