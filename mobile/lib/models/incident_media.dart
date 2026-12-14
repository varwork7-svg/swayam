/// Data model representing a media attachment for an emergency incident.
///
/// Matches the backend `IncidentMediaResponse` schema:
/// ```json
/// {
///   "id": "uuid",
///   "incident_id": "uuid",
///   "uploader_id": "uuid",
///   "media_type": "IMAGE",
///   "file_url": "/uploads/incidents/xyz.jpg",
///   "file_name": "photo.jpg",
///   "file_size": 102400,
///   "content_type": "image/jpeg",
///   "ai_predicted_category": "ROAD_ACCIDENT",
///   "ai_confidence": 0.92,
///   "ai_status": "SUCCESS",
///   "ai_processed_at": "2026-09-27T10:00:00.000Z",
///   "ai_error": null,
///   "created_at": "2026-09-27T10:00:00.000Z"
/// }
/// ```
class IncidentMedia {
  final String id;
  final String incidentId;
  final String? uploaderId;
  final String mediaType;
  final String fileUrl;
  final String? fileName;
  final int? fileSize;
  final String? contentType;
  final String? aiPredictedCategory;
  final double? aiConfidence;
  final String? aiStatus;
  final DateTime? aiProcessedAt;
  final String? aiError;
  final DateTime createdAt;

  const IncidentMedia({
    required this.id,
    required this.incidentId,
    this.uploaderId,
    required this.mediaType,
    required this.fileUrl,
    this.fileName,
    this.fileSize,
    this.contentType,
    this.aiPredictedCategory,
    this.aiConfidence,
    this.aiStatus,
    this.aiProcessedAt,
    this.aiError,
    required this.createdAt,
  });

  /// Deserializes [IncidentMedia] from backend JSON map.
  factory IncidentMedia.fromJson(Map<String, dynamic> json) {
    return IncidentMedia(
      id: json['id'] as String? ?? '',
      incidentId: json['incident_id'] as String? ?? '',
      uploaderId: json['uploader_id'] as String?,
      mediaType: json['media_type'] as String? ?? 'IMAGE',
      fileUrl: json['file_url'] as String? ?? '',
      fileName: json['file_name'] as String?,
      fileSize: json['file_size'] is int
          ? json['file_size'] as int
          : (json['file_size'] is num
              ? (json['file_size'] as num).toInt()
              : int.tryParse(json['file_size']?.toString() ?? '')),
      contentType: json['content_type'] as String?,
      aiPredictedCategory: json['ai_predicted_category'] as String?,
      aiConfidence: json['ai_confidence'] is num
          ? (json['ai_confidence'] as num).toDouble()
          : double.tryParse(json['ai_confidence']?.toString() ?? ''),
      aiStatus: json['ai_status'] as String?,
      aiProcessedAt: json['ai_processed_at'] != null
          ? DateTime.tryParse(json['ai_processed_at'].toString())
          : null,
      aiError: json['ai_error'] as String?,
      createdAt: json['created_at'] != null
          ? DateTime.tryParse(json['created_at'].toString()) ?? DateTime.now()
          : DateTime.now(),
    );
  }

  /// Serializes this [IncidentMedia] into a JSON map matching backend schema.
  Map<String, dynamic> toJson() {
    return {
      'id': id,
      'incident_id': incidentId,
      'uploader_id': uploaderId,
      'media_type': mediaType,
      'file_url': fileUrl,
      'file_name': fileName,
      'file_size': fileSize,
      'content_type': contentType,
      'ai_predicted_category': aiPredictedCategory,
      'ai_confidence': aiConfidence,
      'ai_status': aiStatus,
      'ai_processed_at': aiProcessedAt?.toIso8601String(),
      'ai_error': aiError,
      'created_at': createdAt.toIso8601String(),
    };
  }

  /// Whether AI classification succeeded with a valid prediction.
  bool get isAiSuccess => aiStatus == 'SUCCESS';

  /// Whether AI classification failed (upload itself remains valid).
  bool get isAiFailed => aiStatus == 'FAILED';

  /// Human-readable percentage string formatted from decimal confidence (e.g. 0.87 -> 87%).
  String? get formattedConfidence {
    if (aiConfidence == null) return null;
    final percent = (aiConfidence! * 100).round();
    return '$percent%';
  }

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is IncidentMedia &&
          runtimeType == other.runtimeType &&
          id == other.id;

  @override
  int get hashCode => id.hashCode;

  @override
  String toString() =>
      'IncidentMedia(id: $id, incidentId: $incidentId, fileUrl: $fileUrl, aiStatus: $aiStatus, aiCategory: $aiPredictedCategory, aiConfidence: $aiConfidence)';
}
