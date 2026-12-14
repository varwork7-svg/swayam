import 'package:flutter/material.dart';
import 'package:intl/intl.dart';

import '../../core/network/api_client.dart';
import '../../models/incident.dart';
import '../../services/incident_service.dart';

/// Screen displaying all emergency incidents assigned to the currently authenticated volunteer.
///
/// Implements Phase 9.5E of the volunteer coordination system.
/// Fetches authoritative assignments via `GET /incidents/assigned/me`,
/// displays status-aware incident cards (ASSIGNED, IN_PROGRESS, RESOLVED),
/// supports pull-to-refresh and explicit reload, and navigates to the existing
/// [IncidentDetailsScreen] for lifecycle action execution.
class AssignedIncidentsScreen extends StatefulWidget {
  final IncidentService? incidentService;

  const AssignedIncidentsScreen({super.key, this.incidentService});

  @override
  State<AssignedIncidentsScreen> createState() =>
      _AssignedIncidentsScreenState();
}

class _AssignedIncidentsScreenState extends State<AssignedIncidentsScreen> {
  late final IncidentService _incidentService;

  List<Incident> _incidents = [];
  bool _isLoading = true;
  String? _errorMessage;

  @override
  void initState() {
    super.initState();
    _incidentService = widget.incidentService ?? IncidentService();
    _loadAssignedIncidents();
  }

  Future<void> _loadAssignedIncidents() async {
    setState(() {
      _isLoading = true;
      _errorMessage = null;
    });

    try {
      final incidents = await _incidentService.getMyAssignedIncidents();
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
        _errorMessage = 'Failed to load assigned incidents. Please check your connection and retry.';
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
        return const Color(0xFF616161);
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
        return const Color(0xFFF5F5F5);
    }
  }

  Color _statusColor(IncidentStatus status) {
    switch (status) {
      case IncidentStatus.assigned:
        return const Color(0xFF1565C0); // Blue 800
      case IncidentStatus.inProgress:
        return const Color(0xFF283593); // Indigo 800
      case IncidentStatus.resolved:
        return const Color(0xFF2E7D32); // Green 800
      case IncidentStatus.cancelled:
        return const Color(0xFF616161);
      case IncidentStatus.pending:
        return const Color(0xFFE65100); // Orange 900
    }
  }

  Color _statusBackground(IncidentStatus status) {
    switch (status) {
      case IncidentStatus.assigned:
        return const Color(0xFFE3F2FD); // Blue 50
      case IncidentStatus.inProgress:
        return const Color(0xFFEDE7F6); // Deep Purple 50
      case IncidentStatus.resolved:
        return const Color(0xFFE8F5E9); // Green 50
      case IncidentStatus.cancelled:
        return const Color(0xFFEEEEEE);
      case IncidentStatus.pending:
        return const Color(0xFFFFF3E0); // Orange 50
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

    return Scaffold(
      appBar: AppBar(
        title: const Text(
          'My Assigned Incidents',
          style: TextStyle(fontWeight: FontWeight.bold, letterSpacing: 0.5),
        ),
        actions: [
          IconButton(
            key: const Key('refresh_assigned_incidents_button'),
            icon: const Icon(Icons.refresh),
            tooltip: 'Refresh Assigned Incidents',
            onPressed: _loadAssignedIncidents,
          ),
        ],
      ),
      body: SafeArea(
        child: RefreshIndicator(
          onRefresh: _loadAssignedIncidents,
          child: _buildBody(theme),
        ),
      ),
    );
  }

  Widget _buildBody(ThemeData theme) {
    if (_isLoading) {
      return const Center(
        child: Padding(
          padding: EdgeInsets.all(32.0),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              CircularProgressIndicator(key: Key('assigned_loading_indicator')),
              SizedBox(height: 16),
              Text(
                'Fetching assigned incidents...',
                style: TextStyle(fontSize: 13, color: Colors.grey),
              ),
            ],
          ),
        ),
      );
    }

    if (_errorMessage != null) {
      return ListView(
        physics: const AlwaysScrollableScrollPhysics(),
        padding: const EdgeInsets.all(24.0),
        children: [
          SizedBox(height: MediaQuery.of(context).size.height * 0.12),
          const Icon(
            Icons.error_outline_rounded,
            size: 56,
            color: Color(0xFFC62828),
          ),
          const SizedBox(height: 16),
          Text(
            'Unable to Load Assigned Incidents',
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
          Center(
            child: ElevatedButton.icon(
              key: const Key('retry_assigned_incidents_button'),
              onPressed: _loadAssignedIncidents,
              icon: const Icon(Icons.refresh),
              label: const Text('Retry'),
            ),
          ),
        ],
      );
    }

    if (_incidents.isEmpty) {
      return ListView(
        physics: const AlwaysScrollableScrollPhysics(),
        padding: const EdgeInsets.all(24.0),
        children: [
          SizedBox(height: MediaQuery.of(context).size.height * 0.12),
          Container(
            padding: const EdgeInsets.all(18),
            decoration: const BoxDecoration(
              color: Color(0xFFE8F5E9),
              shape: BoxShape.circle,
            ),
            child: const Icon(
              Icons.assignment_turned_in_outlined,
              size: 48,
              color: Color(0xFF2E7D32),
            ),
          ),
          const SizedBox(height: 16),
          Text(
            'No Assigned Incidents',
            textAlign: TextAlign.center,
            style: theme.textTheme.titleMedium?.copyWith(
              fontWeight: FontWeight.bold,
            ),
          ),
          const SizedBox(height: 8),
          Text(
            'You currently have no incidents assigned to you.\nAccept a pending incident from the dashboard to begin response.',
            textAlign: TextAlign.center,
            style: theme.textTheme.bodySmall?.copyWith(
              color: theme.colorScheme.onSurfaceVariant,
            ),
          ),
          const SizedBox(height: 20),
          Center(
            child: OutlinedButton.icon(
              key: const Key('refresh_empty_assigned_button'),
              onPressed: _loadAssignedIncidents,
              icon: const Icon(Icons.refresh, size: 18),
              label: const Text('Refresh'),
            ),
          ),
        ],
      );
    }

    return ListView.builder(
      physics: const AlwaysScrollableScrollPhysics(),
      padding: const EdgeInsets.fromLTRB(16, 12, 16, 24),
      itemCount: _incidents.length,
      itemBuilder: (context, index) {
        final incident = _incidents[index];
        return Padding(
          padding: const EdgeInsets.only(bottom: 12.0),
          child: _buildIncidentCard(incident, theme),
        );
      },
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
        key: Key('assigned_incident_card_${incident.id}'),
        borderRadius: BorderRadius.circular(14),
        onTap: () async {
          // Open existing IncidentDetailsScreen with authoritative incident ID
          await Navigator.pushNamed(
            context,
            '/incident-details',
            arguments: incident.id,
          );
          // Refresh list on return to reflect any lifecycle status changes
          if (mounted) {
            _loadAssignedIncidents();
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
                    backgroundColor: _statusBackground(incident.statusEnum),
                    textColor: _statusColor(incident.statusEnum),
                  ),
                ],
              ),

              // 3. Optional Description Snippet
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
