/// Data model representing the authenticated volunteer's profile and on-duty telemetry.
class VolunteerProfile {
  final String id;
  final String userId;
  final String fullName;
  final String phoneNumber;
  final String? email;
  final bool isAvailable;
  final double? currentLatitude;
  final double? currentLongitude;
  final DateTime? lastLocationUpdatedAt;
  final DateTime createdAt;

  const VolunteerProfile({
    required this.id,
    required this.userId,
    required this.fullName,
    required this.phoneNumber,
    this.email,
    required this.isAvailable,
    this.currentLatitude,
    this.currentLongitude,
    this.lastLocationUpdatedAt,
    required this.createdAt,
  });

  /// Deserializes a [VolunteerProfile] from backend JSON map.
  factory VolunteerProfile.fromJson(Map<String, dynamic> json) {
    return VolunteerProfile(
      id: json['id'] as String? ?? '',
      userId: json['user_id'] as String? ?? '',
      fullName: json['full_name'] as String? ?? '',
      phoneNumber: json['phone_number'] as String? ?? '',
      email: json['email'] as String?,
      isAvailable: json['is_available'] as bool? ?? false,
      currentLatitude: json['current_latitude'] != null
          ? (json['current_latitude'] is num
              ? (json['current_latitude'] as num).toDouble()
              : double.tryParse(json['current_latitude'].toString()))
          : null,
      currentLongitude: json['current_longitude'] != null
          ? (json['current_longitude'] is num
              ? (json['current_longitude'] as num).toDouble()
              : double.tryParse(json['current_longitude'].toString()))
          : null,
      lastLocationUpdatedAt: json['last_location_updated_at'] != null
          ? DateTime.tryParse(json['last_location_updated_at'].toString())
          : null,
      createdAt: json['created_at'] != null
          ? DateTime.tryParse(json['created_at'].toString()) ?? DateTime.now()
          : DateTime.now(),
    );
  }

  /// Serializes this [VolunteerProfile] into JSON map format.
  Map<String, dynamic> toJson() {
    return {
      'id': id,
      'user_id': userId,
      'full_name': fullName,
      'phone_number': phoneNumber,
      'email': email,
      'is_available': isAvailable,
      'current_latitude': currentLatitude,
      'current_longitude': currentLongitude,
      'last_location_updated_at': lastLocationUpdatedAt?.toIso8601String(),
      'created_at': createdAt.toIso8601String(),
    };
  }

  VolunteerProfile copyWith({
    String? id,
    String? userId,
    String? fullName,
    String? phoneNumber,
    String? email,
    bool? isAvailable,
    double? currentLatitude,
    double? currentLongitude,
    DateTime? lastLocationUpdatedAt,
    DateTime? createdAt,
  }) {
    return VolunteerProfile(
      id: id ?? this.id,
      userId: userId ?? this.userId,
      fullName: fullName ?? this.fullName,
      phoneNumber: phoneNumber ?? this.phoneNumber,
      email: email ?? this.email,
      isAvailable: isAvailable ?? this.isAvailable,
      currentLatitude: currentLatitude ?? this.currentLatitude,
      currentLongitude: currentLongitude ?? this.currentLongitude,
      lastLocationUpdatedAt:
          lastLocationUpdatedAt ?? this.lastLocationUpdatedAt,
      createdAt: createdAt ?? this.createdAt,
    );
  }
}
