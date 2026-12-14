/// Data model representing an emergency contact associated with a citizen.
///
/// Matches the backend `EmergencyContactResponse` schema:
/// ```json
/// {
///   "id": "a1b2c3d4-0000-0000-0000-000000000001",
///   "user_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
///   "name": "Jane Doe",
///   "phone_number": "+919876543210",
///   "relationship": "Mother",
///   "created_at": "2026-09-26T16:21:00.000Z",
///   "updated_at": "2026-09-26T16:21:00.000Z"
/// }
/// ```
class EmergencyContact {
  final String id;
  final String userId;
  final String name;
  final String phoneNumber;
  final String? relationship;
  final DateTime createdAt;
  final DateTime updatedAt;

  const EmergencyContact({
    required this.id,
    required this.userId,
    required this.name,
    required this.phoneNumber,
    this.relationship,
    required this.createdAt,
    required this.updatedAt,
  });

  /// Deserializes an [EmergencyContact] from backend JSON map.
  factory EmergencyContact.fromJson(Map<String, dynamic> json) {
    return EmergencyContact(
      id: json['id'] as String? ?? '',
      userId: json['user_id'] as String? ?? '',
      name: json['name'] as String? ?? '',
      phoneNumber: json['phone_number'] as String? ?? '',
      relationship: json['relationship'] as String?,
      createdAt: json['created_at'] != null
          ? DateTime.tryParse(json['created_at'].toString()) ?? DateTime.now()
          : DateTime.now(),
      updatedAt: json['updated_at'] != null
          ? DateTime.tryParse(json['updated_at'].toString()) ?? DateTime.now()
          : DateTime.now(),
    );
  }

  /// Serializes this [EmergencyContact] into JSON map format matching backend expectations.
  Map<String, dynamic> toJson() {
    return {
      'id': id,
      'user_id': userId,
      'name': name,
      'phone_number': phoneNumber,
      'relationship': relationship,
      'created_at': createdAt.toIso8601String(),
      'updated_at': updatedAt.toIso8601String(),
    };
  }

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is EmergencyContact &&
          runtimeType == other.runtimeType &&
          id == other.id &&
          phoneNumber == other.phoneNumber;

  @override
  int get hashCode => Object.hash(id, phoneNumber);

  @override
  String toString() =>
      'EmergencyContact(id: $id, name: $name, phone: $phoneNumber, relation: $relationship)';
}
