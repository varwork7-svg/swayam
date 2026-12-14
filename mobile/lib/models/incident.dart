/// Data model representing an emergency incident.
///
/// Matches the backend `IncidentResponse` schema from `/incidents` endpoints.
class Incident {
  final String id;
  final String? title;
  final String? description;
  final String? incidentType;
  final String severity;
  final String status;
  final double latitude;
  final double longitude;
  final String? address;
  final String? reporterId;
  final DateTime createdAt;
  final DateTime? updatedAt;
  final String operationalPriority;
  final String? aiSuggestedSeverity;
  final double? aiSeverityConfidence;
  final String? aiSeverityReasoning;
  final Map<String, dynamic>? aiSeverityFactors;
  final String? aiSeverityStatus;
  final bool isSeverityDiscrepancy;

  const Incident({
    required this.id,
    this.title,
    this.description,
    this.incidentType,
    required this.severity,
    required this.status,
    required this.latitude,
    required this.longitude,
    this.address,
    this.reporterId,
    required this.createdAt,
    this.updatedAt,
    this.operationalPriority = 'MEDIUM',
    this.aiSuggestedSeverity,
    this.aiSeverityConfidence,
    this.aiSeverityReasoning,
    this.aiSeverityFactors,
    this.aiSeverityStatus,
    this.isSeverityDiscrepancy = false,
  });

  /// Deserializes an [Incident] from backend JSON map.
  factory Incident.fromJson(Map<String, dynamic> json) {
    return Incident(
      id: json['id'] as String? ?? '',
      title: json['title'] as String?,
      description: json['description'] as String?,
      incidentType: json['incident_type'] as String?,
      severity: json['severity'] as String? ?? 'MEDIUM',
      status: json['status'] as String? ?? 'PENDING',
      latitude: json['latitude'] is num
          ? (json['latitude'] as num).toDouble()
          : (double.tryParse(json['latitude']?.toString() ?? '') ?? 0.0),
      longitude: json['longitude'] is num
          ? (json['longitude'] as num).toDouble()
          : (double.tryParse(json['longitude']?.toString() ?? '') ?? 0.0),
      address: json['address'] as String?,
      reporterId: json['reporter_id'] as String?,
      createdAt: json['created_at'] != null
          ? DateTime.tryParse(json['created_at'].toString()) ?? DateTime.now()
          : DateTime.now(),
      updatedAt: json['updated_at'] != null
          ? DateTime.tryParse(json['updated_at'].toString())
          : null,
      operationalPriority: json['operational_priority'] as String? ??
          (json['severity'] as String? ?? 'MEDIUM'),
      aiSuggestedSeverity: json['ai_suggested_severity'] as String?,
      aiSeverityConfidence: json['ai_severity_confidence'] is num
          ? (json['ai_severity_confidence'] as num).toDouble()
          : double.tryParse(json['ai_severity_confidence']?.toString() ?? ''),
      aiSeverityReasoning: json['ai_severity_reasoning'] as String?,
      aiSeverityFactors: json['ai_severity_factors'] is Map<String, dynamic>
          ? json['ai_severity_factors'] as Map<String, dynamic>
          : null,
      aiSeverityStatus: json['ai_severity_status'] as String?,
      isSeverityDiscrepancy: json['is_severity_discrepancy'] as bool? ?? false,
    );
  }

  /// Serializes this [Incident] into a JSON map.
  Map<String, dynamic> toJson() {
    return {
      'id': id,
      'title': title,
      'description': description,
      'incident_type': incidentType,
      'severity': severity,
      'status': status,
      'latitude': latitude,
      'longitude': longitude,
      'address': address,
      'reporter_id': reporterId,
      'created_at': createdAt.toIso8601String(),
      'updated_at': updatedAt?.toIso8601String(),
      'operational_priority': operationalPriority,
      if (aiSuggestedSeverity != null) 'ai_suggested_severity': aiSuggestedSeverity,
      if (aiSeverityConfidence != null) 'ai_severity_confidence': aiSeverityConfidence,
      if (aiSeverityReasoning != null) 'ai_severity_reasoning': aiSeverityReasoning,
      if (aiSeverityFactors != null) 'ai_severity_factors': aiSeverityFactors,
      if (aiSeverityStatus != null) 'ai_severity_status': aiSeverityStatus,
      'is_severity_discrepancy': isSeverityDiscrepancy,
    };
  }

  /// Human-readable title or neutral fallback when omitted.
  String get displayTitle =>
      (title != null && title!.trim().isNotEmpty) ? title! : 'Untitled Incident';

  /// Human-readable label for the incident category.
  String get incidentTypeLabel {
    if (incidentType == null || incidentType!.trim().isEmpty) {
      return 'Type not specified';
    }
    switch (incidentType!.toUpperCase()) {
      case 'FIRE':
        return 'Fire';
      case 'ROAD_ACCIDENT':
        return 'Road Accident';
      case 'FLOOD':
        return 'Flood';
      case 'MEDICAL_EMERGENCY':
        return 'Medical Emergency';
      case 'CRIME':
        return 'Crime';
      case 'BUILDING_COLLAPSE':
        return 'Building Collapse';
      case 'OTHER':
        return 'Other';
      default:
        return incidentType!;
    }
  }

  /// Human-readable label for the urgency / severity level.
  String get severityLabel {
    switch (severity.toUpperCase()) {
      case 'LOW':
        return 'Low';
      case 'MEDIUM':
        return 'Medium';
      case 'HIGH':
        return 'High';
      case 'CRITICAL':
        return 'Critical';
      default:
        return severity;
    }
  }

  /// Human-readable label for the current status.
  String get statusLabel {
    switch (status.toUpperCase()) {
      case 'PENDING':
        return 'Pending';
      case 'ASSIGNED':
        return 'Assigned';
      case 'IN_PROGRESS':
        return 'In Progress';
      case 'RESOLVED':
        return 'Resolved';
      case 'CANCELLED':
        return 'Cancelled';
      default:
        return status;
    }
  }

  /// Typed [IncidentStatus] enum representation of [status].
  IncidentStatus get statusEnum => IncidentStatus.fromString(status);

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is Incident &&
          runtimeType == other.runtimeType &&
          id == other.id;

  @override
  int get hashCode => id.hashCode;

  @override
  String toString() =>
      'Incident(id: $id, title: $title, severity: $severity, status: $status, lat: $latitude, lng: $longitude)';
}

/// Lifecycle status of an emergency incident report matching backend IncidentStatus enum.
enum IncidentStatus {
  pending('PENDING'),
  assigned('ASSIGNED'),
  inProgress('IN_PROGRESS'),
  resolved('RESOLVED'),
  cancelled('CANCELLED');

  final String value;
  const IncidentStatus(this.value);

  /// Converts a raw string representation to an [IncidentStatus].
  static IncidentStatus fromString(String val) {
    switch (val.toUpperCase().trim()) {
      case 'PENDING':
        return IncidentStatus.pending;
      case 'ASSIGNED':
        return IncidentStatus.assigned;
      case 'IN_PROGRESS':
        return IncidentStatus.inProgress;
      case 'RESOLVED':
        return IncidentStatus.resolved;
      case 'CANCELLED':
        return IncidentStatus.cancelled;
      default:
        return IncidentStatus.pending;
    }
  }
}

/// Data model representing a stateless preview analysis of incident severity.
class SeverityPreviewResult {
  final String suggestedSeverity;
  final double confidence;
  final String reasoning;
  final List<String> factors;
  final String source;

  const SeverityPreviewResult({
    required this.suggestedSeverity,
    required this.confidence,
    required this.reasoning,
    required this.factors,
    required this.source,
  });

  factory SeverityPreviewResult.fromJson(Map<String, dynamic> json) {
    return SeverityPreviewResult(
      suggestedSeverity: json['suggested_severity'] as String? ?? 'MEDIUM',
      confidence: (json['confidence'] as num?)?.toDouble() ?? 0.0,
      reasoning: json['reasoning'] as String? ?? '',
      factors: (json['factors'] as List<dynamic>?)
              ?.map((e) => e.toString())
              .toList() ??
          [],
      source: json['source'] as String? ?? 'RULE_BASED',
    );
  }
}

