import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/models/incident.dart';

void main() {
  group('Incident Model Tests', () {
    test('Incident.fromJson correctly deserializes full backend response', () {
      final json = {
        'id': 'incident-uuid-001',
        'title': 'SOS Alert',
        'description': 'Emergency SOS triggered',
        'incident_type': 'OTHER',
        'severity': 'CRITICAL',
        'status': 'PENDING',
        'latitude': 21.1702,
        'longitude': 72.8311,
        'address': 'Surat, Gujarat',
        'reporter_id': 'user-uuid-123',
        'created_at': '2026-09-27T10:00:00.000Z',
        'updated_at': '2026-09-27T10:00:00.000Z',
      };

      final incident = Incident.fromJson(json);

      expect(incident.id, 'incident-uuid-001');
      expect(incident.title, 'SOS Alert');
      expect(incident.description, 'Emergency SOS triggered');
      expect(incident.incidentType, 'OTHER');
      expect(incident.severity, 'CRITICAL');
      expect(incident.status, 'PENDING');
      expect(incident.latitude, 21.1702);
      expect(incident.longitude, 72.8311);
      expect(incident.address, 'Surat, Gujarat');
      expect(incident.reporterId, 'user-uuid-123');
      expect(incident.createdAt, DateTime.parse('2026-09-27T10:00:00.000Z'));
      expect(incident.updatedAt, DateTime.parse('2026-09-27T10:00:00.000Z'));
    });

    test('Incident.fromJson tolerates optional and nullable fields', () {
      final json = {
        'id': 'incident-uuid-002',
        'title': 'SOS Alert',
        'description': null,
        'incident_type': 'OTHER',
        'severity': 'CRITICAL',
        'status': 'PENDING',
        'latitude': 19.0760,
        'longitude': 72.8777,
        'address': null,
        'reporter_id': null,
        'created_at': '2026-09-27T10:05:00.000Z',
        'updated_at': '2026-09-27T10:05:00.000Z',
      };

      final incident = Incident.fromJson(json);

      expect(incident.id, 'incident-uuid-002');
      expect(incident.description, isNull);
      expect(incident.address, isNull);
      expect(incident.reporterId, isNull);
      expect(incident.latitude, 19.0760);
      expect(incident.longitude, 72.8777);
    });

    test('Incident.toJson serializes to expected map structure', () {
      final now = DateTime.parse('2026-09-27T10:00:00.000Z');
      final incident = Incident(
        id: 'inc-123',
        title: 'SOS Alert',
        description: 'Need immediate help',
        incidentType: 'OTHER',
        severity: 'CRITICAL',
        status: 'PENDING',
        latitude: 28.6139,
        longitude: 77.2090,
        address: 'New Delhi',
        reporterId: 'rep-456',
        createdAt: now,
        updatedAt: now,
      );

      final map = incident.toJson();

      expect(map['id'], 'inc-123');
      expect(map['title'], 'SOS Alert');
      expect(map['description'], 'Need immediate help');
      expect(map['incident_type'], 'OTHER');
      expect(map['severity'], 'CRITICAL');
      expect(map['status'], 'PENDING');
      expect(map['latitude'], 28.6139);
      expect(map['longitude'], 77.2090);
      expect(map['address'], 'New Delhi');
      expect(map['reporter_id'], 'rep-456');
      expect(map['created_at'], '2026-09-27T10:00:00.000Z');
      expect(map['updated_at'], '2026-09-27T10:00:00.000Z');
    });

    test('Incident equality and toString operate correctly', () {
      final date = DateTime.parse('2026-09-27T10:00:00.000Z');
      final incA = Incident(
        id: 'inc-1',
        title: 'SOS Alert',
        incidentType: 'OTHER',
        severity: 'CRITICAL',
        status: 'PENDING',
        latitude: 21.17,
        longitude: 72.83,
        createdAt: date,
        updatedAt: date,
      );
      final incB = Incident(
        id: 'inc-1',
        title: 'Different Title Same ID',
        incidentType: 'OTHER',
        severity: 'CRITICAL',
        status: 'PENDING',
        latitude: 21.17,
        longitude: 72.83,
        createdAt: date,
        updatedAt: date,
      );
      final incC = Incident(
        id: 'inc-2',
        title: 'SOS Alert',
        incidentType: 'OTHER',
        severity: 'CRITICAL',
        status: 'PENDING',
        latitude: 21.17,
        longitude: 72.83,
        createdAt: date,
        updatedAt: date,
      );

      expect(incA, equals(incB));
      expect(incA.hashCode, equals(incB.hashCode));
      expect(incA == incC, isFalse);
      expect(incA.toString(), contains('SOS Alert'));
      expect(incA.toString(), contains('CRITICAL'));
    });

    test('Incident label helpers return human-readable strings', () {
      final incident = Incident(
        id: 'inc-labels',
        title: 'Accident',
        incidentType: 'ROAD_ACCIDENT',
        severity: 'HIGH',
        status: 'IN_PROGRESS',
        latitude: 21.0,
        longitude: 72.0,
        createdAt: DateTime.now(),
      );

      expect(incident.incidentTypeLabel, 'Road Accident');
      expect(incident.severityLabel, 'High');
      expect(incident.statusLabel, 'In Progress');
      expect(incident.updatedAt, isNull);
    });

    test('Incident.fromJson handles null updated_at as null', () {
      final json = {
        'id': 'inc-brief',
        'title': 'Brief Report',
        'incident_type': 'FIRE',
        'severity': 'CRITICAL',
        'status': 'PENDING',
        'latitude': 21.17,
        'longitude': 72.83,
        'created_at': '2026-09-27T10:00:00.000Z',
      };

      final incident = Incident.fromJson(json);

      expect(incident.id, 'inc-brief');
      expect(incident.incidentTypeLabel, 'Fire');
      expect(incident.severityLabel, 'Critical');
      expect(incident.statusLabel, 'Pending');
      expect(incident.updatedAt, isNull);
    });

    test('Incident.fromJson correctly handles null title and null incident_type', () {
      final json = {
        'id': 'incident-null-001',
        'title': null,
        'description': null,
        'incident_type': null,
        'severity': 'MEDIUM',
        'status': 'PENDING',
        'latitude': 23.0225,
        'longitude': 72.5714,
        'created_at': '2026-09-28T10:00:00.000Z',
      };

      final incident = Incident.fromJson(json);

      expect(incident.id, 'incident-null-001');
      expect(incident.title, isNull);
      expect(incident.incidentType, isNull);
      expect(incident.displayTitle, 'Untitled Incident');
      expect(incident.incidentTypeLabel, 'Type not specified');
      expect(incident.severity, 'MEDIUM');
      expect(incident.status, 'PENDING');
      expect(incident.latitude, 23.0225);
      expect(incident.longitude, 72.5714);

      final map = incident.toJson();
      expect(map['title'], isNull);
      expect(map['incident_type'], isNull);
    });

    test('Incident.displayTitle treats whitespace-only title as Untitled Incident', () {
      final incident = Incident(
        id: 'inc-ws',
        title: '   ',
        severity: 'MEDIUM',
        status: 'PENDING',
        latitude: 23.0,
        longitude: 72.0,
        createdAt: DateTime.parse('2026-09-28T10:00:00.000Z'),
      );
      expect(incident.displayTitle, 'Untitled Incident');
    });

    test('Incident.fromJson deserializes operational_priority and advisory AI severity triage', () {
      final json = {
        'id': 'inc-ai-001',
        'title': 'Chemical fire near factory',
        'description': 'Heavy smoke and victims unconscious inside',
        'incident_type': 'FIRE',
        'severity': 'LOW',
        'status': 'PENDING',
        'operational_priority': 'CRITICAL',
        'ai_suggested_severity': 'CRITICAL',
        'ai_severity_confidence': 0.95,
        'ai_severity_reasoning': 'Triggered critical safeguards: entrapment, casualties',
        'ai_severity_factors': {
          'critical_safeguards_triggered': ['entrapment', 'casualties'],
          'raw_score': 12.0,
        },
        'ai_severity_status': 'COMPLETED',
        'is_severity_discrepancy': true,
        'latitude': 23.0,
        'longitude': 72.0,
        'created_at': '2026-09-28T10:00:00.000Z',
      };

      final incident = Incident.fromJson(json);

      expect(incident.id, 'inc-ai-001');
      expect(incident.severity, 'LOW'); // Citizen reported is untouched
      expect(incident.operationalPriority, 'CRITICAL');
      expect(incident.aiSuggestedSeverity, 'CRITICAL');
      expect(incident.aiSeverityConfidence, 0.95);
      expect(incident.aiSeverityReasoning, contains('entrapment'));
      expect(incident.aiSeverityFactors?['critical_safeguards_triggered'], ['entrapment', 'casualties']);
      expect(incident.aiSeverityStatus, 'COMPLETED');
      expect(incident.isSeverityDiscrepancy, isTrue);

      final map = incident.toJson();
      expect(map['operational_priority'], 'CRITICAL');
      expect(map['ai_suggested_severity'], 'CRITICAL');
      expect(map['is_severity_discrepancy'], isTrue);
    });

    test('SeverityPreviewResult deserializes correctly from json', () {
      final json = {
        'suggested_severity': 'HIGH',
        'confidence': 0.88,
        'reasoning': 'Rapid water surge observed',
        'factors': ['water_surge', 'road_submerged'],
        'source': 'RULE_BASED',
      };

      final result = SeverityPreviewResult.fromJson(json);

      expect(result.suggestedSeverity, 'HIGH');
      expect(result.confidence, 0.88);
      expect(result.reasoning, 'Rapid water surge observed');
      expect(result.factors, ['water_surge', 'road_submerged']);
      expect(result.source, 'RULE_BASED');
    });
  });
}
