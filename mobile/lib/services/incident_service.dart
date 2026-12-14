import '../core/network/api_client.dart';
import '../models/incident.dart';
import '../models/incident_media.dart';

/// Service managing emergency incident reporting, SOS broadcasts, and media attachments.
class IncidentService {
  final ApiClient _apiClient;

  IncidentService({ApiClient? apiClient})
      : _apiClient = apiClient ?? ApiClient();

  /// Triggers an emergency SOS broadcast with current GPS coordinates.
  ///
  /// Calls `POST /incidents/sos` with Bearer token authentication.
  /// Backend automatically populates severity (CRITICAL), status (PENDING),
  /// and title/description.
  Future<Incident> triggerSos({
    required double latitude,
    required double longitude,
  }) async {
    final response = await _apiClient.post(
      '/incidents/sos',
      body: {
        'latitude': latitude,
        'longitude': longitude,
      },
      requiresAuth: true,
    );

    return Incident.fromJson(response as Map<String, dynamic>);
  }

  /// Reports and creates a new citizen incident report.
  ///
  /// Calls `POST /incidents` with Bearer authentication.
  /// Backend creates the incident with initial status PENDING.
  Future<Incident> createIncident({
    String? title,
    String? description,
    String? incidentType,
    String severity = 'MEDIUM',
    required double latitude,
    required double longitude,
    String? address,
  }) async {
    final body = <String, dynamic>{
      if (title != null && title.trim().isNotEmpty)
        'title': title.trim(),
      if (description != null && description.trim().isNotEmpty)
        'description': description.trim(),
      if (incidentType != null && incidentType.trim().isNotEmpty)
        'incident_type': incidentType.trim(),
      'severity': severity.trim(),
      'latitude': latitude,
      'longitude': longitude,
      if (address != null && address.trim().isNotEmpty)
        'address': address.trim(),
    };

    final response = await _apiClient.post(
      '/incidents',
      body: body,
      requiresAuth: true,
    );

    return Incident.fromJson(response as Map<String, dynamic>);
  }

  /// Evaluates an advisory preview of AI incident severity triage.
  ///
  /// Calls `POST /incidents/analyze-severity`.
  /// Never throws fatal exceptions to UI callers (non-blocking fallback).
  Future<SeverityPreviewResult?> analyzeSeverityPreview({
    String? title,
    String? description,
    String? incidentType,
    String? imageCategory,
    double? imageConfidence,
  }) async {
    try {
      final response = await _apiClient.post(
        '/incidents/analyze-severity',
        body: {
          if (title != null && title.trim().isNotEmpty) 'title': title.trim(),
          if (description != null && description.trim().isNotEmpty)
            'description': description.trim(),
          if (incidentType != null && incidentType.trim().isNotEmpty)
            'incident_type': incidentType.trim(),
          if (imageCategory != null && imageCategory.trim().isNotEmpty)
            'image_category': imageCategory.trim(),
          if (imageConfidence != null) 'image_confidence': imageConfidence,
        },
        requiresAuth: true,
      );

      if (response is Map<String, dynamic>) {
        return SeverityPreviewResult.fromJson(response);
      }
    } catch (_) {
      // Non-blocking advisory fallback
      return null;
    }
    return null;
  }

  /// Uploads an image attachment to an existing incident report.
  ///
  /// Calls `POST /incidents/{incident_id}/media` using multipart/form-data.
  /// Returns [IncidentMedia] containing upload metadata and backend AI classification results.
  Future<IncidentMedia> uploadIncidentMedia({
    required String incidentId,
    required String filePath,
  }) async {
    final response = await _apiClient.postMultipart(
      '/incidents/$incidentId/media',
      fileFieldName: 'file',
      filePath: filePath,
      requiresAuth: true,
    );

    return IncidentMedia.fromJson(response as Map<String, dynamic>);
  }

  /// Retrieves all media attachments associated with an incident report.
  ///
  /// Calls `GET /incidents/{incident_id}/media`.
  Future<List<IncidentMedia>> getIncidentMedia(String incidentId) async {
    final response = await _apiClient.get(
      '/incidents/$incidentId/media',
      requiresAuth: true,
    );

    if (response is List) {
      return response
          .map((item) => IncidentMedia.fromJson(item as Map<String, dynamic>))
          .toList();
    }
    return [];
  }

  /// Retrieves all incidents reported by the currently authenticated user.
  ///
  /// Calls `GET /incidents/my` with Bearer authentication.
  Future<List<Incident>> getMyIncidents() async {
    final response = await _apiClient.get(
      '/incidents/my',
      requiresAuth: true,
    );

    if (response is List) {
      return response
          .map((item) => Incident.fromJson(item as Map<String, dynamic>))
          .toList();
    }
    return [];
  }

  /// Retrieves details of a specific emergency incident by its unique ID.
  ///
  /// Calls `GET /incidents/{incident_id}` with Bearer authentication.
  Future<Incident> getIncident(String incidentId) async {
    final response = await _apiClient.get(
      '/incidents/$incidentId',
      requiresAuth: true,
    );

    return Incident.fromJson(response as Map<String, dynamic>);
  }

  /// Retrieves all emergency incidents waiting for volunteer response with PENDING status.
  ///
  /// Calls `GET /incidents?status=PENDING` with Bearer authentication.
  Future<List<Incident>> getPendingIncidents() async {
    final response = await _apiClient.get(
      '/incidents',
      queryParameters: {'status': 'PENDING'},
      requiresAuth: true,
    );

    if (response is List) {
      return response
          .map((item) => Incident.fromJson(item as Map<String, dynamic>))
          .toList();
    }
    return [];
  }

  /// Accepts a pending emergency incident for volunteer response.
  ///
  /// Calls `POST /incidents/{incident_id}/accept` with Bearer authentication.
  /// Backend transitions incident status to ASSIGNED and records volunteer assignment.
  Future<Incident> acceptIncident(String incidentId) async {
    final response = await _apiClient.post(
      '/incidents/$incidentId/accept',
      requiresAuth: true,
    );

    return Incident.fromJson(response as Map<String, dynamic>);
  }

  /// Updates the lifecycle status of an emergency incident.
  ///
  /// Calls `PATCH /incidents/{incident_id}/status` with Bearer authentication.
  /// Request body matches backend `IncidentStatusUpdate` schema: `{'status': '...'}`.
  Future<Incident> updateIncidentStatus(
    String incidentId,
    IncidentStatus status,
  ) async {
    final response = await _apiClient.patch(
      '/incidents/$incidentId/status',
      body: {
        'status': status.value,
      },
      requiresAuth: true,
    );

    return Incident.fromJson(response as Map<String, dynamic>);
  }

  /// Retrieves all incidents assigned to the currently authenticated volunteer.
  ///
  /// Calls `GET /incidents/assigned/me` with Bearer authentication.
  Future<List<Incident>> getMyAssignedIncidents() async {
    final response = await _apiClient.get(
      '/incidents/assigned/me',
      requiresAuth: true,
    );

    if (response is List) {
      return response
          .map((item) => Incident.fromJson(item as Map<String, dynamic>))
          .toList();
    }
    return [];
  }
}

