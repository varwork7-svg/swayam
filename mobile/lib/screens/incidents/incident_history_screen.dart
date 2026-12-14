import 'package:flutter/material.dart';
import 'package:intl/intl.dart';

import '../../core/network/api_client.dart';
import '../../models/incident.dart';
import '../../services/incident_service.dart';

/// Screen listing all past emergency incidents reported by the authenticated citizen.
///
/// Features loading, empty, and error/retry states, pull-to-refresh,
/// human-readable status/type/severity tags, and navigation to incident details.
class IncidentHistoryScreen extends StatefulWidget {
  final IncidentService? incidentService;

  const IncidentHistoryScreen({super.key, this.incidentService});

  @override
  State<IncidentHistoryScreen> createState() => _IncidentHistoryScreenState();
}

class _IncidentHistoryScreenState extends State<IncidentHistoryScreen> {
  late final IncidentService _incidentService;

  List<Incident> _incidents = [];
  bool _isLoading = true;
  String? _errorMessage;

  @override
  void initState() {
    super.initState();
    _incidentService = widget.incidentService ?? IncidentService();
    _loadIncidents();
  }

  Future<void> _loadIncidents() async {
    setState(() {
      _isLoading = true;
      _errorMessage = null;
    });

    try {
      final incidents = await _incidentService.getMyIncidents();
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
        _errorMessage = 'Failed to load incident history. Please retry.';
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

  Color _statusColor(String status) {
    switch (status.toUpperCase()) {
      case 'PENDING':
        return Colors.orange.shade800;
      case 'ASSIGNED':
        return Colors.blue.shade800;
      case 'IN_PROGRESS':
        return Colors.indigo.shade800;
      case 'RESOLVED':
        return Colors.green.shade800;
      case 'CANCELLED':
        return Colors.grey.shade800;
      default:
        return Colors.grey.shade800;
    }
  }

  Color _statusBackground(String status) {
    switch (status.toUpperCase()) {
      case 'PENDING':
        return Colors.orange.shade50;
      case 'ASSIGNED':
        return Colors.blue.shade50;
      case 'IN_PROGRESS':
        return Colors.indigo.shade50;
      case 'RESOLVED':
        return Colors.green.shade50;
      case 'CANCELLED':
        return Colors.grey.shade100;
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

    return Scaffold(
      appBar: AppBar(
        title: const Text('Incident History'),
      ),
      body: SafeArea(
        child: RefreshIndicator(
          onRefresh: _loadIncidents,
          child: _buildBody(theme),
        ),
      ),
    );
  }

  Widget _buildBody(ThemeData theme) {
    if (_isLoading) {
      return const Center(
        child: CircularProgressIndicator(),
      );
    }

    if (_errorMessage != null) {
      return ListView(
        physics: const AlwaysScrollableScrollPhysics(),
        padding: const EdgeInsets.all(24.0),
        children: [
          SizedBox(height: MediaQuery.of(context).size.height * 0.15),
          Icon(
            Icons.error_outline_rounded,
            size: 64,
            color: Colors.red.shade700,
          ),
          const SizedBox(height: 16),
          Text(
            'Failed to Load History',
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
          const SizedBox(height: 24),
          Center(
            child: ElevatedButton.icon(
              key: const Key('retry_history_button'),
              onPressed: _loadIncidents,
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
          SizedBox(height: MediaQuery.of(context).size.height * 0.15),
          Icon(
            Icons.history_outlined,
            size: 64,
            color: Colors.grey.shade400,
          ),
          const SizedBox(height: 16),
          Text(
            'No Incident Reports Yet',
            textAlign: TextAlign.center,
            style: theme.textTheme.titleMedium?.copyWith(
              fontWeight: FontWeight.bold,
            ),
          ),
          const SizedBox(height: 8),
          Text(
            'When you report an emergency incident or trigger an SOS alert, your incidents will appear here.',
            textAlign: TextAlign.center,
            style: theme.textTheme.bodyMedium?.copyWith(
              color: Colors.grey.shade600,
            ),
          ),
        ],
      );
    }

    return ListView.separated(
      physics: const AlwaysScrollableScrollPhysics(),
      padding: const EdgeInsets.symmetric(horizontal: 16.0, vertical: 12.0),
      itemCount: _incidents.length,
      separatorBuilder: (_, _) => const SizedBox(height: 10),
      itemBuilder: (context, index) {
        final incident = _incidents[index];
        return _buildIncidentCard(incident, theme);
      },
    );
  }

  Widget _buildIncidentCard(Incident incident, ThemeData theme) {
    return Card(
      elevation: 0,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(12),
        side: BorderSide(color: theme.colorScheme.outlineVariant),
      ),
      child: InkWell(
        key: Key('incident_card_${incident.id}'),
        borderRadius: BorderRadius.circular(12),
        onTap: () {
          Navigator.pushNamed(
            context,
            '/incident-details',
            arguments: incident.id,
          );
        },
        child: Padding(
          padding: const EdgeInsets.all(16.0),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              // Top Row: Title + Chevron
              Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Expanded(
                    child: Text(
                      incident.displayTitle,
                      style: const TextStyle(
                        fontWeight: FontWeight.bold,
                        fontSize: 16,
                      ),
                    ),
                  ),
                  const SizedBox(width: 8),
                  const Icon(
                    Icons.chevron_right,
                    color: Colors.grey,
                  ),
                ],
              ),
              const SizedBox(height: 10),

              // Badges row: Incident Type, Severity, Status
              Wrap(
                spacing: 8,
                runSpacing: 6,
                children: [
                  _Badge(
                    text: incident.incidentTypeLabel,
                    backgroundColor: theme.colorScheme.secondaryContainer.withValues(alpha: 0.5),
                    textColor: theme.colorScheme.onSecondaryContainer,
                  ),
                  _Badge(
                    text: incident.severityLabel,
                    backgroundColor: _severityBackground(incident.severity),
                    textColor: _severityColor(incident.severity),
                  ),
                  _Badge(
                    text: incident.statusLabel,
                    backgroundColor: _statusBackground(incident.status),
                    textColor: _statusColor(incident.status),
                  ),
                ],
              ),
              const SizedBox(height: 12),

              // Address when available
              if (incident.address != null && incident.address!.trim().isNotEmpty) ...[
                Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Icon(
                      Icons.location_on_outlined,
                      size: 15,
                      color: Colors.grey.shade600,
                    ),
                    const SizedBox(width: 4),
                    Expanded(
                      child: Text(
                        incident.address!,
                        style: TextStyle(
                          fontSize: 12,
                          color: Colors.grey.shade700,
                        ),
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 6),
              ],

              // Creation timestamp
              Row(
                children: [
                  Icon(
                    Icons.access_time,
                    size: 14,
                    color: Colors.grey.shade500,
                  ),
                  const SizedBox(width: 4),
                  Text(
                    _formatDateTime(incident.createdAt),
                    style: TextStyle(
                      fontSize: 12,
                      color: Colors.grey.shade600,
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
