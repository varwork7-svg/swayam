import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/models/user.dart';

void main() {
  group('User Model Tests', () {
    test('User.fromJson correctly parses full backend response', () {
      final json = {
        'id': '3fa85f64-5717-4562-b3fc-2c963f66afa6',
        'full_name': 'Jane Citizen',
        'phone_number': '+919876543210',
        'email': 'jane@example.com',
        'role': 'CITIZEN',
        'is_active': true,
        'created_at': '2026-09-26T16:20:00.000Z',
        'updated_at': '2026-09-26T16:20:00.000Z',
      };

      final user = User.fromJson(json);

      expect(user.id, '3fa85f64-5717-4562-b3fc-2c963f66afa6');
      expect(user.fullName, 'Jane Citizen');
      expect(user.phoneNumber, '+919876543210');
      expect(user.email, 'jane@example.com');
      expect(user.role, 'CITIZEN');
      expect(user.isActive, isTrue);
      expect(user.createdAt, DateTime.parse('2026-09-26T16:20:00.000Z'));
      expect(user.updatedAt, DateTime.parse('2026-09-26T16:20:00.000Z'));
    });

    test('User.fromJson tolerates null or omitted optional email', () {
      final json = {
        'id': 'user_id_123',
        'full_name': 'John Doe',
        'phone_number': '+919876543211',
        'email': null,
        'role': 'CITIZEN',
        'is_active': true,
        'created_at': '2026-09-26T16:20:00.000Z',
        'updated_at': '2026-09-26T16:20:00.000Z',
      };

      final user = User.fromJson(json);

      expect(user.id, 'user_id_123');
      expect(user.fullName, 'John Doe');
      expect(user.phoneNumber, '+919876543211');
      expect(user.email, isNull);
    });

    test('User.toJson serializes to expected map structure', () {
      final now = DateTime.parse('2026-09-26T16:20:00.000Z');
      final user = User(
        id: 'user_456',
        fullName: 'Alice Smith',
        phoneNumber: '+919876543212',
        email: 'alice@example.com',
        role: 'CITIZEN',
        isActive: true,
        createdAt: now,
        updatedAt: now,
      );

      final map = user.toJson();

      expect(map['id'], 'user_456');
      expect(map['full_name'], 'Alice Smith');
      expect(map['phone_number'], '+919876543212');
      expect(map['email'], 'alice@example.com');
      expect(map['role'], 'CITIZEN');
      expect(map['is_active'], isTrue);
      expect(map['created_at'], '2026-09-26T16:20:00.000Z');
    });

    test('User equality and toString operate correctly', () {
      final now = DateTime.parse('2026-09-26T16:20:00.000Z');
      final userA = User(
        id: 'user_1',
        fullName: 'User One',
        phoneNumber: '+9111111111',
        role: 'CITIZEN',
        isActive: true,
        createdAt: now,
        updatedAt: now,
      );
      final userB = User(
        id: 'user_1',
        fullName: 'User One',
        phoneNumber: '+9111111111',
        role: 'CITIZEN',
        isActive: true,
        createdAt: now,
        updatedAt: now,
      );
      final userC = User(
        id: 'user_2',
        fullName: 'User Two',
        phoneNumber: '+9122222222',
        role: 'CITIZEN',
        isActive: true,
        createdAt: now,
        updatedAt: now,
      );

      expect(userA, equals(userB));
      expect(userA.hashCode, equals(userB.hashCode));
      expect(userA == userC, isFalse);
      expect(userA.toString(), contains('User One'));
    });

    test('User role helper getters report correct boolean status', () {
      final now = DateTime.parse('2026-09-26T16:20:00.000Z');
      final volunteer = User(
        id: 'v1',
        fullName: 'Volunteer Jane',
        phoneNumber: '+919999999999',
        role: 'VOLUNTEER',
        isActive: true,
        createdAt: now,
        updatedAt: now,
      );
      final citizen = User(
        id: 'c1',
        fullName: 'Citizen John',
        phoneNumber: '+918888888888',
        role: 'CITIZEN',
        isActive: true,
        createdAt: now,
        updatedAt: now,
      );
      final admin = User(
        id: 'a1',
        fullName: 'Admin User',
        phoneNumber: '+917777777777',
        role: 'ADMIN',
        isActive: true,
        createdAt: now,
        updatedAt: now,
      );

      expect(volunteer.isVolunteer, isTrue);
      expect(volunteer.isCitizen, isFalse);
      expect(volunteer.isAdmin, isFalse);

      expect(citizen.isCitizen, isTrue);
      expect(citizen.isVolunteer, isFalse);
      expect(citizen.isAdmin, isFalse);

      expect(admin.isAdmin, isTrue);
      expect(admin.isVolunteer, isFalse);
      expect(admin.isCitizen, isFalse);
    });
  });
}
