import 'package:flutter/material.dart';

import '../../core/network/api_client.dart';
import '../../services/incident_service.dart';
import '../../services/location_service.dart';

/// Dedicated Emergency SOS screen.
///
/// Enables authenticated citizens and volunteer responders to trigger
/// an emergency SOS broadcast with current GPS coordinates.
class SosScreen extends StatefulWidget {
  final IncidentService? incidentService;
  final LocationService? locationService;

  const SosScreen({
    super.key,
    this.incidentService,
    this.locationService,
  });

  @override
  State<SosScreen> createState() => _SosScreenState();
}

class _SosScreenState extends State<SosScreen> {
  late final IncidentService _incidentService;
  late final LocationService _locationService;

  bool _isTriggeringSos = false;

  @override
  void initState() {
    super.initState();
    _incidentService = widget.incidentService ?? IncidentService();
    _locationService = widget.locationService ?? LocationService();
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
    final theme = Theme.of(context);

    return Scaffold(
      appBar: AppBar(
        title: const Text('Emergency SOS'),
      ),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.symmetric(horizontal: 20.0, vertical: 16.0),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              // 1. Notice Card
              Card(
                elevation: 0,
                color: theme.colorScheme.surfaceContainerHighest.withValues(alpha: 0.5),
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(12),
                ),
                child: Padding(
                  padding: const EdgeInsets.all(16.0),
                  child: Row(
                    children: [
                      Icon(
                        Icons.info_outline,
                        color: theme.colorScheme.primary,
                        size: 28,
                      ),
                      const SizedBox(width: 14),
                      Expanded(
                        child: Text(
                          'Triggering SOS will broadcast your current GPS coordinates as a critical emergency incident.',
                          style: theme.textTheme.bodyMedium?.copyWith(
                            color: theme.colorScheme.onSurfaceVariant,
                          ),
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
                color: const Color(0xFFFFEBEE),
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

              // 3. Quick link to contacts
              OutlinedButton.icon(
                onPressed: () {
                  Navigator.pushNamed(context, '/contacts');
                },
                icon: const Icon(Icons.contact_phone_outlined),
                label: const Text('Manage Emergency Contacts'),
                style: OutlinedButton.styleFrom(
                  padding: const EdgeInsets.symmetric(vertical: 12),
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(10),
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
