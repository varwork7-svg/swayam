/// Data model representing a SWAYAM citizen or user account.
///
/// Matches the backend `UserResponse` schema:
/// ```json
/// {
///   "id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
///   "full_name": "Jane Citizen",
///   "phone_number": "+919876543210",
///   "email": "jane@example.com",
///   "role": "CITIZEN",
///   "is_active": true,
///   "created_at": "2026-09-26T16:20:00.000Z",
///   "updated_at": "2026-09-26T16:20:00.000Z"
/// }
/// ```
class User {
  final String id;
  final String fullName;
  final String phoneNumber;
  final String? email;
  final String role;
  final bool isActive;
  final DateTime createdAt;
  final DateTime updatedAt;

  const User({
    required this.id,
    required this.fullName,
    required this.phoneNumber,
    this.email,
    required this.role,
    required this.isActive,
    required this.createdAt,
    required this.updatedAt,
  });

  /// Deserializes a [User] instance from backend JSON map.
  factory User.fromJson(Map<String, dynamic> json) {
    return User(
      id: json['id'] as String? ?? '',
      fullName: json['full_name'] as String? ?? '',
      phoneNumber: json['phone_number'] as String? ?? '',
      email: json['email'] as String?,
      role: json['role'] as String? ?? 'CITIZEN',
      isActive: json['is_active'] as bool? ?? true,
      createdAt: json['created_at'] != null
          ? DateTime.tryParse(json['created_at'].toString()) ?? DateTime.now()
          : DateTime.now(),
      updatedAt: json['updated_at'] != null
          ? DateTime.tryParse(json['updated_at'].toString()) ?? DateTime.now()
          : DateTime.now(),
    );
  }

  /// Serializes this [User] into JSON map format.
  Map<String, dynamic> toJson() {
    return {
      'id': id,
      'full_name': fullName,
      'phone_number': phoneNumber,
      'email': email,
      'role': role,
      'is_active': isActive,
      'created_at': createdAt.toIso8601String(),
      'updated_at': updatedAt.toIso8601String(),
    };
  }

  /// True if this user has the VOLUNTEER role.
  bool get isVolunteer => role.toUpperCase() == 'VOLUNTEER';

  /// True if this user has the CITIZEN role.
  bool get isCitizen => role.toUpperCase() == 'CITIZEN';

  /// True if this user has the ADMIN role.
  bool get isAdmin => role.toUpperCase() == 'ADMIN';

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is User &&
          runtimeType == other.runtimeType &&
          id == other.id &&
          phoneNumber == other.phoneNumber;

  @override
  int get hashCode => Object.hash(id, phoneNumber);

  @override
  String toString() =>
      'User(id: $id, fullName: $fullName, phoneNumber: $phoneNumber, role: $role)';
}
