import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/models/emergency_contact.dart';

void main() {
  group('EmergencyContact Model Tests', () {
    test('EmergencyContact.fromJson parses backend contact object', () {
      final json = {
        'id': 'a1b2c3d4-0000-0000-0000-000000000001',
        'user_id': '3fa85f64-5717-4562-b3fc-2c963f66afa6',
        'name': 'Jane Doe',
        'phone_number': '+919876543210',
        'relationship': 'Mother',
        'created_at': '2026-09-26T16:21:00.000Z',
        'updated_at': '2026-09-26T16:21:00.000Z',
      };

      final contact = EmergencyContact.fromJson(json);

      expect(contact.id, 'a1b2c3d4-0000-0000-0000-000000000001');
      expect(contact.userId, '3fa85f64-5717-4562-b3fc-2c963f66afa6');
      expect(contact.name, 'Jane Doe');
      expect(contact.phoneNumber, '+919876543210');
      expect(contact.relationship, 'Mother');
      expect(contact.createdAt, DateTime.parse('2026-09-26T16:21:00.000Z'));
      expect(contact.updatedAt, DateTime.parse('2026-09-26T16:21:00.000Z'));
    });

    test('EmergencyContact.fromJson tolerates null or omitted relationship', () {
      final json = {
        'id': 'a1b2c3d4-0000-0000-0000-000000000002',
        'user_id': '3fa85f64-5717-4562-b3fc-2c963f66afa6',
        'name': 'Dr. Sharma',
        'phone_number': '+919876543299',
        'relationship': null,
        'created_at': '2026-09-26T16:21:00.000Z',
        'updated_at': '2026-09-26T16:21:00.000Z',
      };

      final contact = EmergencyContact.fromJson(json);

      expect(contact.id, 'a1b2c3d4-0000-0000-0000-000000000002');
      expect(contact.name, 'Dr. Sharma');
      expect(contact.phoneNumber, '+919876543299');
      expect(contact.relationship, isNull);
    });

    test('EmergencyContact.toJson serializes to expected map structure', () {
      final now = DateTime.parse('2026-09-26T16:21:00.000Z');
      final contact = EmergencyContact(
        id: 'contact_123',
        userId: 'user_456',
        name: 'Brother',
        phoneNumber: '+919876543211',
        relationship: 'Sibling',
        createdAt: now,
        updatedAt: now,
      );

      final map = contact.toJson();

      expect(map['id'], 'contact_123');
      expect(map['user_id'], 'user_456');
      expect(map['name'], 'Brother');
      expect(map['phone_number'], '+919876543211');
      expect(map['relationship'], 'Sibling');
      expect(map['created_at'], '2026-09-26T16:21:00.000Z');
      expect(map['updated_at'], '2026-09-26T16:21:00.000Z');
    });

    test('EmergencyContact equality and toString operate correctly', () {
      final now = DateTime.parse('2026-09-26T16:21:00.000Z');
      final contactA = EmergencyContact(
        id: 'c_1',
        userId: 'u_1',
        name: 'Friend',
        phoneNumber: '+919876543210',
        relationship: 'Friend',
        createdAt: now,
        updatedAt: now,
      );
      final contactB = EmergencyContact(
        id: 'c_1',
        userId: 'u_1',
        name: 'Friend',
        phoneNumber: '+919876543210',
        relationship: 'Friend',
        createdAt: now,
        updatedAt: now,
      );
      final contactC = EmergencyContact(
        id: 'c_2',
        userId: 'u_1',
        name: 'Other',
        phoneNumber: '+919876543299',
        relationship: 'Colleague',
        createdAt: now,
        updatedAt: now,
      );

      expect(contactA, equals(contactB));
      expect(contactA.hashCode, equals(contactB.hashCode));
      expect(contactA == contactC, isFalse);
      expect(contactA.toString(), contains('Friend'));
    });
  });
}
