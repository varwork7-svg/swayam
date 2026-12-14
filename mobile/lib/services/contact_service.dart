import '../core/network/api_client.dart';
import '../models/emergency_contact.dart';

/// Service managing emergency contacts for the authenticated citizen.
///
/// Communicates with backend `/contacts` endpoints requiring Bearer token authentication.
class ContactService {
  final ApiClient _apiClient;

  ContactService({ApiClient? apiClient})
      : _apiClient = apiClient ?? ApiClient();

  /// Retrieves all emergency contacts belonging to the currently authenticated user.
  ///
  /// Calls `GET /contacts`.
  Future<List<EmergencyContact>> getContacts() async {
    final response = await _apiClient.get(
      '/contacts',
      requiresAuth: true,
    );

    if (response is List) {
      return response
          .map((item) => EmergencyContact.fromJson(item as Map<String, dynamic>))
          .toList();
    }
    return [];
  }

  /// Creates a new emergency contact for the authenticated user.
  ///
  /// Calls `POST /contacts`.
  Future<EmergencyContact> createContact({
    required String name,
    required String phoneNumber,
    String? relationship,
  }) async {
    final trimmedRel = relationship?.trim();
    final body = {
      'name': name.trim(),
      'phone_number': phoneNumber.trim(),
      if (trimmedRel != null && trimmedRel.isNotEmpty)
        'relationship': trimmedRel,
    };

    final response = await _apiClient.post(
      '/contacts',
      body: body,
      requiresAuth: true,
    );

    return EmergencyContact.fromJson(response as Map<String, dynamic>);
  }

  /// Updates an existing emergency contact.
  ///
  /// Calls `PUT /contacts/{contact_id}`.
  Future<EmergencyContact> updateContact({
    required String contactId,
    String? name,
    String? phoneNumber,
    String? relationship,
  }) async {
    final body = <String, dynamic>{
      if (name != null && name.trim().isNotEmpty) 'name': name.trim(),
      if (phoneNumber != null && phoneNumber.trim().isNotEmpty)
        'phone_number': phoneNumber.trim(),
      if (relationship != null)
        'relationship': relationship.trim().isEmpty ? null : relationship.trim(),
    };

    final response = await _apiClient.put(
      '/contacts/$contactId',
      body: body,
      requiresAuth: true,
    );

    return EmergencyContact.fromJson(response as Map<String, dynamic>);
  }

  /// Deletes an emergency contact.
  ///
  /// Calls `DELETE /contacts/{contact_id}`.
  /// Backend returns HTTP 204 No Content.
  Future<void> deleteContact(String contactId) async {
    await _apiClient.delete(
      '/contacts/$contactId',
      requiresAuth: true,
    );
  }
}
