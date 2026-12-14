import 'dart:io';

import 'package:flutter/material.dart';

import '../../core/config/api_config.dart';
import '../../models/incident.dart';
import '../../models/incident_media.dart';

/// Screen displaying the submitted incident details and backend AI classification result.
class IncidentResultScreen extends StatelessWidget {
  final Incident incident;
  final IncidentMedia? media;
  final String? localImagePath;
  final String? mediaUploadError;

  const IncidentResultScreen({
    super.key,
    required this.incident,
    this.media,
    this.localImagePath,
    this.mediaUploadError,
  });

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return Scaffold(
      appBar: AppBar(
        title: const Text('Incident Report Result'),
        automaticallyImplyLeading: false,
      ),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(20.0),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              // 1. Success confirmation card
              Card(
                elevation: 0,
                color: Colors.green.shade50,
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(12),
                  side: BorderSide(color: Colors.green.shade300),
                ),
                child: Padding(
                  padding: const EdgeInsets.all(16.0),
                  child: Row(
                    children: [
                      Icon(
                        Icons.check_circle_rounded,
                        color: Colors.green.shade800,
                        size: 40,
                      ),
                      const SizedBox(width: 14),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              'Incident Logged Successfully',
                              style: theme.textTheme.titleMedium?.copyWith(
                                fontWeight: FontWeight.bold,
                                color: Colors.green.shade900,
                              ),
                            ),
                            const SizedBox(height: 4),
                            Text(
                              'Your emergency incident has been recorded in the system.',
                              style: theme.textTheme.bodySmall?.copyWith(
                                color: Colors.green.shade800,
                              ),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                ),
              ),
              const SizedBox(height: 16),

              // 2. Incident Summary Details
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
                        'Incident Details',
                        style: theme.textTheme.titleSmall?.copyWith(
                          fontWeight: FontWeight.bold,
                        ),
                      ),
                      const Divider(height: 20),
                      _detailRow('Title', incident.displayTitle),
                      _detailRow('Incident ID', incident.id),
                      _detailRow('Status', incident.status),
                      _detailRow('Reported Severity', incident.severity),
                      if (incident.aiSuggestedSeverity != null)
                        _detailRow(
                          'AI Advisory Severity',
                          '${incident.aiSuggestedSeverity} (${((incident.aiSeverityConfidence ?? 0) * 100).round()}%)',
                        ),
                      _detailRow('Operational Priority', incident.operationalPriority),
                      _detailRow('Type', incident.incidentType ?? 'Type not specified'),
                      _detailRow(
                        'Coordinates',
                        '${incident.latitude.toStringAsFixed(4)}, ${incident.longitude.toStringAsFixed(4)}',
                      ),
                      if (incident.address != null &&
                          incident.address!.isNotEmpty)
                        _detailRow('Address', incident.address!),
                      if (incident.description != null &&
                          incident.description!.isNotEmpty)
                        _detailRow('Description', incident.description!),
                    ],
                  ),
                ),
              ),
              const SizedBox(height: 16),

              // 2.5 AI Severity Triage Advisory Card
              if (incident.aiSuggestedSeverity != null ||
                  incident.aiSeverityReasoning != null) ...[
                Card(
                  elevation: 0,
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(12),
                    side: BorderSide(
                      color: incident.isSeverityDiscrepancy
                          ? Colors.red.shade300
                          : Colors.blue.shade300,
                    ),
                  ),
                  color: incident.isSeverityDiscrepancy
                      ? Colors.red.shade50
                      : Colors.blue.shade50,
                  child: Padding(
                    padding: const EdgeInsets.all(16.0),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          children: [
                            Icon(
                              incident.isSeverityDiscrepancy
                                  ? Icons.warning_amber_rounded
                                  : Icons.auto_awesome,
                              color: incident.isSeverityDiscrepancy
                                  ? Colors.red.shade800
                                  : Colors.indigo.shade800,
                              size: 20,
                            ),
                            const SizedBox(width: 8),
                            Expanded(
                              child: Text(
                                incident.isSeverityDiscrepancy
                                    ? 'AI Triage: Elevated Priority Discrepancy'
                                    : 'AI Advisory Severity Assessment',
                                style: theme.textTheme.titleSmall?.copyWith(
                                  fontWeight: FontWeight.bold,
                                  color: incident.isSeverityDiscrepancy
                                      ? Colors.red.shade900
                                      : Colors.indigo.shade900,
                                ),
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 8),
                        Text(
                          incident.isSeverityDiscrepancy
                              ? 'You reported this incident as ${incident.severity}. However, automated AI safety analysis computed an advisory severity of ${incident.aiSuggestedSeverity}. Emergency dispatchers have been alerted to the operational discrepancy.'
                              : 'AI severity triage analyzed your report as ${incident.aiSuggestedSeverity} (Confidence: ${((incident.aiSeverityConfidence ?? 0) * 100).round()}%). Your reported severity (${incident.severity}) is preserved in the system record.',
                          style: theme.textTheme.bodySmall?.copyWith(
                            color: incident.isSeverityDiscrepancy
                                ? Colors.red.shade800
                                : Colors.indigo.shade800,
                          ),
                        ),
                        if (incident.aiSeverityReasoning != null &&
                            incident.aiSeverityReasoning!.isNotEmpty) ...[
                          const SizedBox(height: 6),
                          Text(
                            'Reasoning: "${incident.aiSeverityReasoning}"',
                            style: theme.textTheme.bodySmall?.copyWith(
                              fontStyle: FontStyle.italic,
                              color: Colors.grey.shade700,
                            ),
                          ),
                        ],
                      ],
                    ),
                  ),
                ),
                const SizedBox(height: 16),
              ],

              // 3. Media & AI Classification Result Section
              if (media != null) ...[
                _buildAiResultCard(context),
              ] else if (mediaUploadError != null) ...[
                _buildMediaUploadErrorCard(context),
              ],

              const SizedBox(height: 24),

              // 4. Return to Home Button
              ElevatedButton.icon(
                key: const Key('return_home_button'),
                onPressed: () {
                  Navigator.popUntil(context, (route) => route.isFirst);
                },
                icon: const Icon(Icons.home_outlined),
                label: const Text(
                  'Back to Dashboard',
                  style: TextStyle(fontWeight: FontWeight.bold),
                ),
                style: ElevatedButton.styleFrom(
                  padding: const EdgeInsets.symmetric(vertical: 14),
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(8),
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildAiResultCard(BuildContext context) {
    final theme = Theme.of(context);
    final isSuccess = media!.isAiSuccess;
    final isFailed = media!.isAiFailed;

    return Card(
      elevation: 0,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(12),
        side: BorderSide(
          color: isSuccess
              ? Colors.blue.shade300
              : (isFailed ? Colors.orange.shade300 : theme.colorScheme.outlineVariant),
        ),
      ),
      child: Padding(
        padding: const EdgeInsets.all(16.0),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Icon(
                  Icons.psychology_outlined,
                  color: isSuccess
                      ? Colors.blue.shade700
                      : (isFailed ? Colors.orange.shade800 : Colors.grey.shade700),
                  size: 24,
                ),
                const SizedBox(width: 8),
                Text(
                  'AI Image Classification Result',
                  style: theme.textTheme.titleSmall?.copyWith(
                    fontWeight: FontWeight.bold,
                  ),
                ),
              ],
            ),
            const Divider(height: 20),

            // Image Thumbnail / Preview
            if (localImagePath != null && File(localImagePath!).existsSync()) ...[
              ClipRRect(
                borderRadius: BorderRadius.circular(8),
                child: Image.file(
                  File(localImagePath!),
                  height: 180,
                  width: double.infinity,
                  fit: BoxFit.cover,
                ),
              ),
              const SizedBox(height: 12),
            ] else if (media!.fileUrl.isNotEmpty) ...[
              ClipRRect(
                borderRadius: BorderRadius.circular(8),
                child: Image.network(
                  ApiConfig.resolveStaticUrl(media!.fileUrl),
                  height: 180,
                  width: double.infinity,
                  fit: BoxFit.cover,
                  errorBuilder: (context, error, stackTrace) => Container(
                    height: 80,
                    color: Colors.grey.shade200,
                    alignment: Alignment.center,
                    child: const Text('Image attached to report'),
                  ),
                ),
              ),
              const SizedBox(height: 12),
            ],

            _detailRow('AI Status', media!.aiStatus ?? 'UNAVAILABLE'),

            if (isSuccess) ...[
              if (media!.aiPredictedCategory != null)
                _detailRow('Predicted Category', media!.aiPredictedCategory!),
              if (media!.formattedConfidence != null)
                _detailRow('Confidence', media!.formattedConfidence!),
            ] else if (isFailed) ...[
              Container(
                margin: const EdgeInsets.only(top: 8),
                padding: const EdgeInsets.all(10),
                decoration: BoxDecoration(
                  color: Colors.orange.shade50,
                  borderRadius: BorderRadius.circular(8),
                  border: Border.all(color: Colors.orange.shade200),
                ),
                child: Row(
                  children: [
                    Icon(Icons.info_outline, color: Colors.orange.shade800, size: 20),
                    const SizedBox(width: 10),
                    Expanded(
                      child: Text(
                        'Image uploaded successfully, but AI classification encountered an error: ${media!.aiError ?? "Unknown error"}.',
                        style: TextStyle(
                          fontSize: 12,
                          color: Colors.orange.shade900,
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }

  Widget _buildMediaUploadErrorCard(BuildContext context) {
    return Card(
      elevation: 0,
      color: Colors.orange.shade50,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(12),
        side: BorderSide(color: Colors.orange.shade300),
      ),
      child: Padding(
        padding: const EdgeInsets.all(16.0),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Icon(Icons.warning_amber_rounded, color: Colors.orange.shade800),
                const SizedBox(width: 8),
                Text(
                  'Photo Upload Incomplete',
                  style: TextStyle(
                    fontWeight: FontWeight.bold,
                    color: Colors.orange.shade900,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 6),
            Text(
              'The incident was logged successfully, but the selected image could not be uploaded: $mediaUploadError',
              style: TextStyle(fontSize: 12, color: Colors.orange.shade900),
            ),
          ],
        ),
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
              style: const TextStyle(
                fontWeight: FontWeight.w500,
                fontSize: 13,
              ),
            ),
          ),
        ],
      ),
    );
  }
}
