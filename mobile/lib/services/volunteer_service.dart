import '../core/config/api_config.dart';
import '../core/network/api_client.dart';
import '../models/volunteer_profile.dart';

/// Service for managing volunteer self-service operations:
/// fetching profile, updating GPS coordinates, and toggling availability status.
class VolunteerService {
  final ApiClient _client;

  VolunteerService({ApiClient? client}) : _client = client ?? ApiClient();

  /// Fetches the authenticated volunteer's profile and current availability status.
  Future<VolunteerProfile> getProfile() async {
    final response = await _client.get('${ApiConfig.volunteersEndpoint}/me');
    return VolunteerProfile.fromJson(response as Map<String, dynamic>);
  }

  /// Updates the volunteer's current GPS coordinates for geospatial matching.
  Future<VolunteerProfile> updateLocation({
    required double latitude,
    required double longitude,
  }) async {
    final response = await _client.patch(
      '${ApiConfig.volunteersEndpoint}/me/location',
      body: {
        'latitude': latitude,
        'longitude': longitude,
      },
    );
    return VolunteerProfile.fromJson(response as Map<String, dynamic>);
  }

  /// Toggles the volunteer's on-duty availability status.
  Future<VolunteerProfile> updateAvailability({
    required bool isAvailable,
  }) async {
    final response = await _client.patch(
      '${ApiConfig.volunteersEndpoint}/me/availability',
      body: {
        'is_available': isAvailable,
      },
    );
    return VolunteerProfile.fromJson(response as Map<String, dynamic>);
  }
}
