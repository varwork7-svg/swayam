import 'dart:io' show Platform;

import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:intl/intl.dart';
import 'package:latlong2/latlong.dart';

import '../../core/config/api_config.dart';
import '../../core/network/api_client.dart';
import '../../models/incident.dart';
import '../../models/incident_media.dart';
import '../../services/incident_service.dart';
import '../../services/map_navigation_service.dart';

/// Screen displaying the complete details of a specific emergency incident,
/// including attached media files and backend AI classification results.
class IncidentDetailsScreen extends StatefulWidget {
  final String? incidentId;
  final IncidentService? incidentService;
  final MapNavigationService? mapNavigationService;
  final TileProvider? tileProvider;
  final Widget Function(
    BuildContext context,
    double latitude,
    double longitude,
  )?
  mapWidgetBuilder;

  const IncidentDetailsScreen({
    super.key,
    this.incidentId,
    this.incidentService,
    this.mapNavigationService,
    this.tileProvider,
    this.mapWidgetBuilder,
  });

  @override
  State<IncidentDetailsScreen> createState() => _IncidentDetailsScreenState();
}

class _IncidentDetailsScreenState extends State<IncidentDetailsScreen> {
  late final IncidentService _incidentService;
  late final MapNavigationService _mapNavigationService;

  String? _incidentId;
  Incident? _incident;
  List<IncidentMedia> _mediaList = [];

  bool _isLoading = true;
  String? _errorMessage;

  bool _isLoadingMedia = false;
  String? _mediaErrorMessage;

  bool _isAccepting = false;
  bool _isStartingResponse = false;
  bool _isResolving = false;
  bool _isNavigating = false;
  bool _hasAccepted = false;
  bool _hasModifiedLifecycle = false;

  bool get _isProcessingAction =>
      _isAccepting || _isStartingResponse || _isResolving || _isNavigating;

  @override
  void initState() {
    super.initState();
    _incidentService = widget.incidentService ?? IncidentService();
    _mapNavigationService =
        widget.mapNavigationService ?? MapNavigationService();
    if (widget.incidentId != null) {
      _incidentId = widget.incidentId;
      _loadDetails();
    }
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_incidentId == null) {
      final args = ModalRoute.of(context)?.settings.arguments;
      if (args is String && args.isNotEmpty) {
        _incidentId = args;
        _loadDetails();
      } else if (widget.incidentId == null) {
        setState(() {
          _isLoading = false;
          _errorMessage = 'Invalid or missing incident identifier.';
        });
      }
    }
  }

  Future<void> _loadDetails() async {
    final id = _incidentId;
    if (id == null || id.isEmpty) return;

    setState(() {
      _isLoading = true;
      _errorMessage = null;
      _mediaErrorMessage = null;
    });

    try {
      final incident = await _incidentService.getIncident(id);
      if (!mounted) return;
      setState(() {
        _incident = incident;
        _isLoading = false;
      });
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() {
        _errorMessage = e.message;
        _isLoading = false;
      });
      return;
    } catch (_) {
      if (!mounted) return;
      setState(() {
        _errorMessage = 'Failed to load incident details. Please retry.';
        _isLoading = false;
      });
      return;
    }

    // Load media asynchronously without blocking incident display
    await _loadMedia(id);
  }

  Future<void> _loadMedia(String incidentId) async {
    setState(() {
      _isLoadingMedia = true;
      _mediaErrorMessage = null;
    });

    try {
      final media = await _incidentService.getIncidentMedia(incidentId);
      if (!mounted) return;
      setState(() {
        _mediaList = media;
        _isLoadingMedia = false;
      });
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() {
        _mediaErrorMessage = e.message;
        _isLoadingMedia = false;
      });
    } catch (_) {
      if (!mounted) return;
      setState(() {
        _mediaErrorMessage = 'Failed to load media attachments.';
        _isLoadingMedia = false;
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

  Future<void> _handleAcceptIncident() async {
    final incident = _incident;
    if (incident == null || _isProcessingAction) return;

    setState(() {
      _isAccepting = true;
    });

    try {
      final updatedIncident = await _incidentService.acceptIncident(
        incident.id,
      );
      if (!mounted) return;

      setState(() {
        _incident = updatedIncident;
        _isAccepting = false;
        _hasAccepted = true;
      });

      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text(
            'Incident accepted successfully. You have been assigned.',
          ),
          backgroundColor: Color(0xFF2E7D32),
        ),
      );
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() {
        _isAccepting = false;
      });

      if (e.isConflict) {
        // 409 Conflict: Incident already accepted by another volunteer
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text(
              e.message.isNotEmpty ? e.message : 'This incident is no longer available. Another volunteer has already accepted it.',
            ),
            backgroundColor: Colors.orange.shade900,
          ),
        );
        // Refresh details state from backend
        await _loadDetails();
      } else if (e.isForbidden) {
        // 403 Forbidden
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text(
              e.message.isNotEmpty ? e.message : 'You do not have permission to accept this incident. Only active volunteers can accept.',
            ),
            backgroundColor: Colors.red.shade800,
          ),
        );
      } else if (e.isNotFound) {
        // 404 Not Found
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text(
              e.message.isNotEmpty
                  ? e.message
                  : 'Incident not found. It may have been removed.',
            ),
            backgroundColor: Colors.red.shade800,
          ),
        );
      } else {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text('Failed to accept incident: ${e.message}'),
            backgroundColor: Colors.red.shade800,
          ),
        );
      }
    } catch (_) {
      if (!mounted) return;
      setState(() {
        _isAccepting = false;
      });
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text(
            'Failed to accept incident. Please check your connection and retry.',
          ),
          backgroundColor: Color(0xFFC62828),
        ),
      );
    }
  }

  Future<void> _handleStartResponse() async {
    final incident = _incident;
    if (incident == null || _isProcessingAction) return;

    setState(() {
      _isStartingResponse = true;
    });

    try {
      final updatedIncident = await _incidentService.updateIncidentStatus(
        incident.id,
        IncidentStatus.inProgress,
      );
      if (!mounted) return;

      setState(() {
        _incident = updatedIncident;
        _isStartingResponse = false;
        _hasModifiedLifecycle = true;
      });

      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Response started. Incident is now in progress.'),
          backgroundColor: Color(0xFF1565C0),
        ),
      );
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() {
        _isStartingResponse = false;
      });

      if (e.isValidationError || e.statusCode == 400) {
        // 400 Bad Request: Invalid status transition according to backend state machine
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text(
              e.message.isNotEmpty ? e.message : 'Cannot start response. Invalid status transition from current state.',
            ),
            backgroundColor: Colors.orange.shade900,
          ),
        );
        await _loadDetails();
      } else if (e.isForbidden) {
        // 403 Forbidden
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text(
              e.message.isNotEmpty ? e.message : 'You do not have permission to start response on this incident.',
            ),
            backgroundColor: Colors.red.shade800,
          ),
        );
      } else if (e.isNotFound) {
        // 404 Not Found
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text(
              e.message.isNotEmpty
                  ? e.message
                  : 'Incident not found. It may have been removed.',
            ),
            backgroundColor: Colors.red.shade800,
          ),
        );
      } else {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text('Failed to start response: ${e.message}'),
            backgroundColor: Colors.red.shade800,
          ),
        );
      }
    } catch (_) {
      if (!mounted) return;
      setState(() {
        _isStartingResponse = false;
      });
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text(
            'Failed to start response. Please check your connection and retry.',
          ),
          backgroundColor: Color(0xFFC62828),
        ),
      );
    }
  }

  Future<void> _handleResolveIncident() async {
    final incident = _incident;
    if (incident == null || _isProcessingAction) return;

    // Minimal confirmation dialog before performing irreversible resolve action
    final confirmed = await showDialog<bool>(
      context: context,
      barrierDismissible: false,
      builder: (context) => AlertDialog(
        icon: const Icon(Icons.task_alt, color: Color(0xFF2E7D32), size: 36),
        title: const Text(
          'Resolve Incident?',
          style: TextStyle(fontWeight: FontWeight.bold),
        ),
        content: const Text('Confirm that this incident has been resolved.'),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: const Text('Cancel'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(context, true),
            style: FilledButton.styleFrom(
              backgroundColor: const Color(0xFF2E7D32),
            ),
            child: const Text('Resolve'),
          ),
        ],
      ),
    );

    if (confirmed != true) return;
    if (!mounted) return;

    setState(() {
      _isResolving = true;
    });

    try {
      final updatedIncident = await _incidentService.updateIncidentStatus(
        incident.id,
        IncidentStatus.resolved,
      );
      if (!mounted) return;

      setState(() {
        _incident = updatedIncident;
        _isResolving = false;
        _hasModifiedLifecycle = true;
      });

      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Incident resolved successfully.'),
          backgroundColor: Color(0xFF2E7D32),
        ),
      );
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() {
        _isResolving = false;
      });

      if (e.isValidationError || e.statusCode == 400) {
        // 400 Bad Request
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text(
              e.message.isNotEmpty ? e.message : 'Cannot resolve incident. Invalid status transition from current state.',
            ),
            backgroundColor: Colors.orange.shade900,
          ),
        );
        await _loadDetails();
      } else if (e.isForbidden) {
        // 403 Forbidden
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text(
              e.message.isNotEmpty
                  ? e.message
                  : 'You do not have permission to resolve this incident.',
            ),
            backgroundColor: Colors.red.shade800,
          ),
        );
      } else if (e.isNotFound) {
        // 404 Not Found
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text(
              e.message.isNotEmpty
                  ? e.message
                  : 'Incident not found. It may have been removed.',
            ),
            backgroundColor: Colors.red.shade800,
          ),
        );
      } else {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text('Failed to resolve incident: ${e.message}'),
            backgroundColor: Colors.red.shade800,
          ),
        );
      }
    } catch (_) {
      if (!mounted) return;
      setState(() {
        _isResolving = false;
      });
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text(
            'Failed to resolve incident. Please check your network and retry.',
          ),
          backgroundColor: Color(0xFFC62828),
        ),
      );
    }
  }

  Widget _buildAcceptButton(ThemeData theme) {
    return ElevatedButton.icon(
      key: const Key('accept_incident_button'),
      onPressed: _isProcessingAction ? null : _handleAcceptIncident,
      icon: _isAccepting
          ? const SizedBox(
              width: 18,
              height: 18,
              child: CircularProgressIndicator(
                strokeWidth: 2,
                valueColor: AlwaysStoppedAnimation<Color>(Colors.white),
              ),
            )
          : const Icon(Icons.check_circle_outline, color: Colors.white),
      label: Text(
        _isAccepting ? 'Accepting Incident...' : 'Accept Incident',
        style: const TextStyle(
          fontSize: 16,
          fontWeight: FontWeight.bold,
          letterSpacing: 0.5,
          color: Colors.white,
        ),
      ),
      style: ElevatedButton.styleFrom(
        backgroundColor: const Color(0xFF2E7D32),
        foregroundColor: Colors.white,
        padding: const EdgeInsets.symmetric(vertical: 14),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
      ),
    );
  }

  Widget _buildStartResponseButton(ThemeData theme) {
    return ElevatedButton.icon(
      key: const Key('start_response_button'),
      onPressed: _isProcessingAction ? null : _handleStartResponse,
      icon: _isStartingResponse
          ? const SizedBox(
              width: 18,
              height: 18,
              child: CircularProgressIndicator(
                strokeWidth: 2,
                valueColor: AlwaysStoppedAnimation<Color>(Colors.white),
              ),
            )
          : const Icon(Icons.directions_run, color: Colors.white),
      label: Text(
        _isStartingResponse ? 'Starting Response...' : 'Start Response',
        style: const TextStyle(
          fontSize: 16,
          fontWeight: FontWeight.bold,
          letterSpacing: 0.5,
          color: Colors.white,
        ),
      ),
      style: ElevatedButton.styleFrom(
        backgroundColor: const Color(0xFF1565C0),
        foregroundColor: Colors.white,
        padding: const EdgeInsets.symmetric(vertical: 14),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
      ),
    );
  }

  Widget _buildResolveButton(ThemeData theme) {
    return ElevatedButton.icon(
      key: const Key('resolve_incident_button'),
      onPressed: _isProcessingAction ? null : _handleResolveIncident,
      icon: _isResolving
          ? const SizedBox(
              width: 18,
              height: 18,
              child: CircularProgressIndicator(
                strokeWidth: 2,
                valueColor: AlwaysStoppedAnimation<Color>(Colors.white),
              ),
            )
          : const Icon(Icons.task_alt, color: Colors.white),
      label: Text(
        _isResolving ? 'Resolving Incident...' : 'Resolve Incident',
        style: const TextStyle(
          fontSize: 16,
          fontWeight: FontWeight.bold,
          letterSpacing: 0.5,
          color: Colors.white,
        ),
      ),
      style: ElevatedButton.styleFrom(
        backgroundColor: const Color(0xFF2E7D32),
        foregroundColor: Colors.white,
        padding: const EdgeInsets.symmetric(vertical: 14),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
      ),
    );
  }

  Future<void> _handleNavigate(Incident incident) async {
    if (_isProcessingAction) return;

    if (!_mapNavigationService.isValidCoordinates(
      incident.latitude,
      incident.longitude,
    )) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: const Text(
            'Navigation unavailable: Incident location coordinates are missing or invalid.',
          ),
          backgroundColor: Colors.orange.shade900,
        ),
      );
      return;
    }

    setState(() {
      _isNavigating = true;
    });

    try {
      final success = await _mapNavigationService.navigateToCoordinates(
        incident.latitude,
        incident.longitude,
      );

      if (!mounted) return;

      if (!success) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: const Text(
              'Unable to open map or navigation application.',
            ),
            backgroundColor: Colors.red.shade800,
          ),
        );
      }
    } catch (_) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: const Text('Unable to open map or navigation application.'),
          backgroundColor: Colors.red.shade800,
        ),
      );
    } finally {
      if (mounted) {
        setState(() {
          _isNavigating = false;
        });
      }
    }
  }

  Widget _buildNavigateButton(ThemeData theme, Incident incident) {
    return OutlinedButton.icon(
      key: const Key('navigate_incident_button'),
      onPressed: _isProcessingAction ? null : () => _handleNavigate(incident),
      icon: _isNavigating
          ? SizedBox(
              width: 18,
              height: 18,
              child: CircularProgressIndicator(
                strokeWidth: 2,
                valueColor: AlwaysStoppedAnimation<Color>(
                  theme.colorScheme.primary,
                ),
              ),
            )
          : Icon(Icons.navigation_outlined, color: theme.colorScheme.primary),
      label: Text(
        _isNavigating ? 'Opening Maps...' : 'Navigate',
        style: TextStyle(
          fontSize: 16,
          fontWeight: FontWeight.bold,
          letterSpacing: 0.5,
          color: theme.colorScheme.primary,
        ),
      ),
      style: OutlinedButton.styleFrom(
        foregroundColor: theme.colorScheme.primary,
        side: BorderSide(color: theme.colorScheme.primary, width: 1.5),
        padding: const EdgeInsets.symmetric(vertical: 14),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
      ),
    );
  }

  Widget? _buildLifecycleAction(ThemeData theme, Incident? incident) {
    if (incident == null) return null;

    switch (incident.statusEnum) {
      case IncidentStatus.pending:
        return _buildAcceptButton(theme);
      case IncidentStatus.assigned:
        return Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            _buildNavigateButton(theme, incident),
            const SizedBox(height: 10),
            _buildStartResponseButton(theme),
          ],
        );
      case IncidentStatus.inProgress:
        return Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            _buildNavigateButton(theme, incident),
            const SizedBox(height: 10),
            _buildResolveButton(theme),
          ],
        );
      case IncidentStatus.resolved:
      case IncidentStatus.cancelled:
        return null;
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final incident = _incident;
    final actionButton = _buildLifecycleAction(theme, incident);

    return Scaffold(
      appBar: AppBar(
        title: const Text('Incident Details'),
        leading: BackButton(
          onPressed: () =>
              Navigator.pop(context, _hasAccepted || _hasModifiedLifecycle),
        ),
      ),
      body: SafeArea(child: _buildBody(theme)),
      bottomNavigationBar: actionButton != null
          ? SafeArea(
              child: Padding(
                padding: const EdgeInsets.fromLTRB(16, 8, 16, 16),
                child: actionButton,
              ),
            )
          : null,
    );
  }

  Widget _buildBody(ThemeData theme) {
    if (_isLoading) {
      return const Center(child: CircularProgressIndicator());
    }

    if (_errorMessage != null) {
      return Padding(
        padding: const EdgeInsets.all(24.0),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Icon(
              Icons.error_outline_rounded,
              size: 64,
              color: Colors.red.shade700,
            ),
            const SizedBox(height: 16),
            Text(
              'Unable to Load Incident',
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
                key: const Key('retry_details_button'),
                onPressed: _loadDetails,
                icon: const Icon(Icons.refresh),
                label: const Text('Retry'),
              ),
            ),
          ],
        ),
      );
    }

    final incident = _incident;
    if (incident == null) {
      return const Center(child: Text('Incident data unavailable'));
    }

    return SingleChildScrollView(
      padding: const EdgeInsets.all(16.0),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          // 1. Header Card (Title, ID, Badges)
          Card(
            elevation: 0,
            shape: RoundedRectangleBorder(
              borderRadius: BorderRadius.circular(12),
              side: BorderSide(color: theme.colorScheme.outlineVariant),
            ),
            child: Padding(
              padding: const EdgeInsets.all(16.0),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    incident.displayTitle,
                    style: const TextStyle(
                      fontSize: 20,
                      fontWeight: FontWeight.bold,
                    ),
                  ),
                  const SizedBox(height: 6),
                  Text(
                    'Incident ID: ${incident.id}',
                    style: TextStyle(fontSize: 12, color: Colors.grey.shade600),
                  ),
                  const SizedBox(height: 12),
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
                        backgroundColor: _statusBackground(incident.status),
                        textColor: _statusColor(incident.status),
                      ),
                    ],
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 16),

          // 2. Overview / Details Card
          Card(
            elevation: 0,
            shape: RoundedRectangleBorder(
              borderRadius: BorderRadius.circular(12),
              side: BorderSide(color: theme.colorScheme.outlineVariant),
            ),
            child: Padding(
              padding: const EdgeInsets.all(16.0),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    'Incident Information',
                    style: theme.textTheme.titleSmall?.copyWith(
                      fontWeight: FontWeight.bold,
                    ),
                  ),
                  const Divider(height: 20),
                  _detailRow('Incident Type', incident.incidentTypeLabel),
                  _detailRow('Severity', incident.severityLabel),
                  _detailRow('Status', incident.statusLabel),
                  _detailRow('Reported', _formatDateTime(incident.createdAt)),
                  if (incident.updatedAt != null)
                    _detailRow(
                      'Last Updated',
                      _formatDateTime(incident.updatedAt!),
                    ),
                  _detailRow(
                    'Coordinates',
                    '${incident.latitude.toStringAsFixed(4)}, ${incident.longitude.toStringAsFixed(4)}',
                  ),
                  if (incident.address != null &&
                      incident.address!.trim().isNotEmpty)
                    _detailRow('Address', incident.address!),
                  if (incident.description != null &&
                      incident.description!.trim().isNotEmpty)
                    _detailRow('Description', incident.description!),
                  if (incident.reporterId != null &&
                      incident.reporterId!.trim().isNotEmpty)
                    _detailRow('Reporter ID', incident.reporterId!),
                ],
              ),
            ),
          ),
          const SizedBox(height: 16),

          // 3. Incident Location Map Card
          _buildMapSection(theme, incident),
          const SizedBox(height: 16),

          // 4. Media & Attachments Section
          _buildMediaSection(theme),
        ],
      ),
    );
  }

  Widget _buildMapSection(ThemeData theme, Incident incident) {
    final isValidCoordinates = _mapNavigationService.isValidCoordinates(
      incident.latitude,
      incident.longitude,
    );

    return Card(
      key: const Key('incident_location_card'),
      elevation: 0,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(12),
        side: BorderSide(color: theme.colorScheme.outlineVariant),
      ),
      child: Padding(
        padding: const EdgeInsets.all(16.0),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Icon(
                  Icons.map_outlined,
                  size: 20,
                  color: theme.colorScheme.primary,
                ),
                const SizedBox(width: 8),
                Text(
                  'Incident Location',
                  style: theme.textTheme.titleSmall?.copyWith(
                    fontWeight: FontWeight.bold,
                  ),
                ),
              ],
            ),
            const Divider(height: 20),
            if (!isValidCoordinates)
              Container(
                key: const Key('incident_map_unavailable'),
                padding: const EdgeInsets.all(16),
                decoration: BoxDecoration(
                  color: Colors.grey.shade50,
                  borderRadius: BorderRadius.circular(8),
                  border: Border.all(color: Colors.grey.shade300),
                ),
                child: Row(
                  children: [
                    Icon(
                      Icons.location_off_outlined,
                      color: Colors.grey.shade600,
                      size: 24,
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: Text(
                        'Incident location unavailable.',
                        style: TextStyle(
                          fontSize: 14,
                          color: Colors.grey.shade700,
                        ),
                      ),
                    ),
                  ],
                ),
              )
            else
              ClipRRect(
                borderRadius: BorderRadius.circular(8),
                child: SizedBox(
                  key: const Key('incident_map_container'),
                  height: 280,
                  child: widget.mapWidgetBuilder != null
                      ? widget.mapWidgetBuilder!(
                          context,
                          incident.latitude,
                          incident.longitude,
                        )
                      : FlutterMap(
                          options: MapOptions(
                            initialCenter: LatLng(
                              incident.latitude,
                              incident.longitude,
                            ),
                            initialZoom: 15.0,
                          ),
                          children: [
                            TileLayer(
                              urlTemplate: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
                              userAgentPackageName: 'com.swayam.mobile',
                              tileProvider: _effectiveTileProvider,
                            ),
                            MarkerLayer(
                              markers: [
                                Marker(
                                  point: LatLng(
                                    incident.latitude,
                                    incident.longitude,
                                  ),
                                  width: 40,
                                  height: 40,
                                  alignment: Alignment.center,
                                  child: const Icon(
                                    Icons.location_on,
                                    key: Key('incident_map_marker'),
                                    color: Color(0xFFD32F2F),
                                    size: 40,
                                  ),
                                ),
                              ],
                            ),
                            const SimpleAttributionWidget(
                              source: Text('OpenStreetMap contributors'),
                            ),
                          ],
                        ),
                ),
              ),
          ],
        ),
      ),
    );
  }

  TileProvider? get _effectiveTileProvider {
    if (widget.tileProvider != null) return widget.tileProvider;
    if (!kIsWeb && Platform.environment.containsKey('FLUTTER_TEST')) {
      return _DefaultTestTileProvider();
    }
    return null;
  }

  Widget _buildMediaSection(ThemeData theme) {
    return Card(
      elevation: 0,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(12),
        side: BorderSide(color: theme.colorScheme.outlineVariant),
      ),
      child: Padding(
        padding: const EdgeInsets.all(16.0),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                const Icon(Icons.perm_media_outlined, size: 20),
                const SizedBox(width: 8),
                Text(
                  'Media Attachments',
                  style: theme.textTheme.titleSmall?.copyWith(
                    fontWeight: FontWeight.bold,
                  ),
                ),
              ],
            ),
            const Divider(height: 20),

            if (_isLoadingMedia) ...[
              const Padding(
                padding: EdgeInsets.symmetric(vertical: 20.0),
                child: Center(
                  child: SizedBox(
                    height: 24,
                    width: 24,
                    child: CircularProgressIndicator(strokeWidth: 2),
                  ),
                ),
              ),
            ] else if (_mediaErrorMessage != null) ...[
              Container(
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  color: Colors.orange.shade50,
                  borderRadius: BorderRadius.circular(8),
                  border: Border.all(color: Colors.orange.shade200),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        Icon(
                          Icons.warning_amber_rounded,
                          color: Colors.orange.shade800,
                          size: 20,
                        ),
                        const SizedBox(width: 8),
                        Expanded(
                          child: Text(
                            'Unable to Load Media',
                            style: TextStyle(
                              fontWeight: FontWeight.bold,
                              color: Colors.orange.shade900,
                              fontSize: 13,
                            ),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 6),
                    Text(
                      _mediaErrorMessage!,
                      style: TextStyle(
                        fontSize: 12,
                        color: Colors.orange.shade900,
                      ),
                    ),
                    const SizedBox(height: 10),
                    ElevatedButton.icon(
                      key: const Key('retry_media_button'),
                      onPressed: () {
                        if (_incidentId != null) {
                          _loadMedia(_incidentId!);
                        }
                      },
                      icon: const Icon(Icons.refresh, size: 16),
                      label: const Text('Retry Media'),
                      style: ElevatedButton.styleFrom(
                        padding: const EdgeInsets.symmetric(
                          horizontal: 12,
                          vertical: 6,
                        ),
                        textStyle: const TextStyle(fontSize: 12),
                      ),
                    ),
                  ],
                ),
              ),
            ] else if (_mediaList.isEmpty) ...[
              Padding(
                padding: const EdgeInsets.symmetric(vertical: 12.0),
                child: Center(
                  child: Text(
                    'No media attachments uploaded for this incident.',
                    style: TextStyle(fontSize: 13, color: Colors.grey.shade600),
                  ),
                ),
              ),
            ] else ...[
              ListView.separated(
                shrinkWrap: true,
                physics: const NeverScrollableScrollPhysics(),
                itemCount: _mediaList.length,
                separatorBuilder: (_, _) => const SizedBox(height: 16),
                itemBuilder: (context, index) {
                  return _buildMediaItemCard(_mediaList[index], theme);
                },
              ),
            ],
          ],
        ),
      ),
    );
  }

  Widget _buildMediaItemCard(IncidentMedia media, ThemeData theme) {
    final fullUrl = ApiConfig.resolveStaticUrl(media.fileUrl);
    final isSuccess = media.isAiSuccess;
    final isFailed = media.isAiFailed;

    return Container(
      decoration: BoxDecoration(
        color: Colors.grey.shade50,
        borderRadius: BorderRadius.circular(10),
        border: Border.all(color: Colors.grey.shade300),
      ),
      padding: const EdgeInsets.all(12),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // Image Preview with error fallback
          if (fullUrl.isNotEmpty) ...[
            ClipRRect(
              borderRadius: BorderRadius.circular(8),
              child: Image.network(
                fullUrl,
                height: 200,
                width: double.infinity,
                fit: BoxFit.cover,
                errorBuilder: (context, error, stackTrace) => Container(
                  height: 100,
                  color: Colors.grey.shade200,
                  alignment: Alignment.center,
                  child: Column(
                    mainAxisAlignment: MainAxisAlignment.center,
                    children: [
                      Icon(
                        Icons.broken_image_outlined,
                        size: 32,
                        color: Colors.grey.shade500,
                      ),
                      const SizedBox(height: 4),
                      Text(
                        'Image attached to report',
                        style: TextStyle(
                          fontSize: 12,
                          color: Colors.grey.shade600,
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            ),
            const SizedBox(height: 12),
          ],

          if (media.fileName != null)
            Padding(
              padding: const EdgeInsets.only(bottom: 6.0),
              child: Text(
                media.fileName!,
                style: const TextStyle(
                  fontWeight: FontWeight.bold,
                  fontSize: 13,
                ),
              ),
            ),

          // AI Classification Details
          Container(
            padding: const EdgeInsets.all(10),
            decoration: BoxDecoration(
              color: isSuccess
                  ? Colors.blue.shade50
                  : (isFailed ? Colors.orange.shade50 : Colors.grey.shade100),
              borderRadius: BorderRadius.circular(8),
              border: Border.all(
                color: isSuccess
                    ? Colors.blue.shade200
                    : (isFailed
                          ? Colors.orange.shade200
                          : Colors.grey.shade300),
              ),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Icon(
                      Icons.psychology_outlined,
                      size: 20,
                      color: isSuccess
                          ? Colors.blue.shade800
                          : (isFailed
                                ? Colors.orange.shade800
                                : Colors.grey.shade700),
                    ),
                    const SizedBox(width: 8),
                    Text(
                      'AI Classification Result',
                      style: TextStyle(
                        fontWeight: FontWeight.bold,
                        fontSize: 13,
                        color: isSuccess
                            ? Colors.blue.shade900
                            : (isFailed
                                  ? Colors.orange.shade900
                                  : Colors.grey.shade800),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 8),
                _aiDetailRow('AI Status', media.aiStatus ?? 'UNAVAILABLE'),
                if (isSuccess) ...[
                  if (media.aiPredictedCategory != null)
                    _aiDetailRow(
                      'Predicted Category',
                      media.aiPredictedCategory!,
                    ),
                  if (media.formattedConfidence != null)
                    _aiDetailRow('Confidence', media.formattedConfidence!),
                ] else if (isFailed) ...[
                  const SizedBox(height: 4),
                  Text(
                    'Image uploaded successfully, but AI classification encountered an error: ${media.aiError ?? "Unknown error"}.',
                    style: TextStyle(
                      fontSize: 12,
                      color: Colors.orange.shade900,
                    ),
                  ),
                ],
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _detailRow(String label, String value) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 4.0),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          SizedBox(
            width: 120,
            child: Text(
              label,
              style: const TextStyle(
                fontWeight: FontWeight.w600,
                fontSize: 13,
                color: Colors.black54,
              ),
            ),
          ),
          Expanded(
            child: Text(
              value,
              style: const TextStyle(fontWeight: FontWeight.w500, fontSize: 13),
            ),
          ),
        ],
      ),
    );
  }

  Widget _aiDetailRow(String label, String value) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 2.0),
      child: Row(
        children: [
          SizedBox(
            width: 130,
            child: Text(
              label,
              style: const TextStyle(
                fontWeight: FontWeight.w600,
                fontSize: 12,
                color: Colors.black54,
              ),
            ),
          ),
          Expanded(
            child: Text(
              value,
              style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 12),
            ),
          ),
        ],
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

class _DefaultTestTileProvider extends TileProvider {
  @override
  ImageProvider getImage(TileCoordinates coordinates, TileLayer options) {
    return MemoryImage(TileProvider.transparentImage);
  }
}
