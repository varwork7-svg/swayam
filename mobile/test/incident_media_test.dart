import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/models/incident_media.dart';

void main() {
  group('IncidentMedia Model Tests', () {
    test('IncidentMedia.fromJson correctly deserializes complete backend response', () {
      final json = {
        'id': 'media-uuid-1',
        'incident_id': 'incident-uuid-1',
        'uploader_id': 'user-uuid-1',
        'media_type': 'IMAGE',
        'file_url': '/uploads/incidents/accident123.jpg',
        'file_name': 'accident123.jpg',
        'file_size': 204800,
        'content_type': 'image/jpeg',
        'ai_predicted_category': 'ROAD_ACCIDENT',
        'ai_confidence': 0.88,
        'ai_status': 'SUCCESS',
        'ai_processed_at': '2026-09-27T10:30:00.000Z',
        'ai_error': null,
        'created_at': '2026-09-27T10:30:00.000Z',
      };

      final media = IncidentMedia.fromJson(json);

      expect(media.id, 'media-uuid-1');
      expect(media.incidentId, 'incident-uuid-1');
      expect(media.uploaderId, 'user-uuid-1');
      expect(media.mediaType, 'IMAGE');
      expect(media.fileUrl, '/uploads/incidents/accident123.jpg');
      expect(media.fileName, 'accident123.jpg');
      expect(media.fileSize, 204800);
      expect(media.contentType, 'image/jpeg');
      expect(media.aiPredictedCategory, 'ROAD_ACCIDENT');
      expect(media.aiConfidence, 0.88);
      expect(media.formattedConfidence, '88%');
      expect(media.aiStatus, 'SUCCESS');
      expect(media.isAiSuccess, isTrue);
      expect(media.isAiFailed, isFalse);
      expect(media.aiError, isNull);
      expect(media.aiProcessedAt, DateTime.parse('2026-09-27T10:30:00.000Z'));
      expect(media.createdAt, DateTime.parse('2026-09-27T10:30:00.000Z'));
    });

    test('IncidentMedia.fromJson tolerates null AI fields', () {
      final json = {
        'id': 'media-uuid-2',
        'incident_id': 'incident-uuid-1',
        'uploader_id': null,
        'media_type': 'IMAGE',
        'file_url': '/uploads/incidents/photo.png',
        'file_name': null,
        'file_size': null,
        'content_type': null,
        'ai_predicted_category': null,
        'ai_confidence': null,
        'ai_status': null,
        'ai_processed_at': null,
        'ai_error': null,
        'created_at': '2026-09-27T10:35:00.000Z',
      };

      final media = IncidentMedia.fromJson(json);

      expect(media.id, 'media-uuid-2');
      expect(media.aiPredictedCategory, isNull);
      expect(media.aiConfidence, isNull);
      expect(media.formattedConfidence, isNull);
      expect(media.aiStatus, isNull);
      expect(media.isAiSuccess, isFalse);
      expect(media.isAiFailed, isFalse);
      expect(media.aiProcessedAt, isNull);
    });

    test('IncidentMedia correctly distinguishes AI failure', () {
      final json = {
        'id': 'media-uuid-3',
        'incident_id': 'incident-uuid-1',
        'media_type': 'IMAGE',
        'file_url': '/uploads/incidents/failed.jpg',
        'ai_status': 'FAILED',
        'ai_error': 'Classifier inference timeout',
        'created_at': '2026-09-27T10:40:00.000Z',
      };

      final media = IncidentMedia.fromJson(json);

      expect(media.aiStatus, 'FAILED');
      expect(media.isAiSuccess, isFalse);
      expect(media.isAiFailed, isTrue);
      expect(media.aiError, 'Classifier inference timeout');
    });

    test('IncidentMedia.toJson serializes to expected backend map format', () {
      final date = DateTime.parse('2026-09-27T10:00:00.000Z');
      final media = IncidentMedia(
        id: 'media-1',
        incidentId: 'inc-1',
        uploaderId: 'user-1',
        mediaType: 'IMAGE',
        fileUrl: '/uploads/incidents/test.jpg',
        fileName: 'test.jpg',
        fileSize: 1024,
        contentType: 'image/jpeg',
        aiPredictedCategory: 'FIRE',
        aiConfidence: 0.95,
        aiStatus: 'SUCCESS',
        aiProcessedAt: date,
        aiError: null,
        createdAt: date,
      );

      final map = media.toJson();

      expect(map['id'], 'media-1');
      expect(map['incident_id'], 'inc-1');
      expect(map['uploader_id'], 'user-1');
      expect(map['media_type'], 'IMAGE');
      expect(map['file_url'], '/uploads/incidents/test.jpg');
      expect(map['file_name'], 'test.jpg');
      expect(map['file_size'], 1024);
      expect(map['content_type'], 'image/jpeg');
      expect(map['ai_predicted_category'], 'FIRE');
      expect(map['ai_confidence'], 0.95);
      expect(map['ai_status'], 'SUCCESS');
      expect(map['ai_processed_at'], '2026-09-27T10:00:00.000Z');
      expect(map['created_at'], '2026-09-27T10:00:00.000Z');
    });

    test('IncidentMedia equality and toString work correctly', () {
      final date = DateTime.parse('2026-09-27T10:00:00.000Z');
      final mediaA = IncidentMedia(
        id: 'm-1',
        incidentId: 'inc-1',
        mediaType: 'IMAGE',
        fileUrl: '/path/a.jpg',
        createdAt: date,
      );
      final mediaB = IncidentMedia(
        id: 'm-1',
        incidentId: 'inc-1',
        mediaType: 'IMAGE',
        fileUrl: '/different/path.jpg',
        createdAt: date,
      );
      final mediaC = IncidentMedia(
        id: 'm-2',
        incidentId: 'inc-1',
        mediaType: 'IMAGE',
        fileUrl: '/path/c.jpg',
        createdAt: date,
      );

      expect(mediaA, equals(mediaB));
      expect(mediaA.hashCode, equals(mediaB.hashCode));
      expect(mediaA == mediaC, isFalse);
      expect(mediaA.toString(), contains('m-1'));
    });
  });
}
