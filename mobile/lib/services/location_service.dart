import 'package:geolocator/geolocator.dart';

export 'package:geolocator/geolocator.dart'
    show Position, LocationPermission, LocationAccuracy;

/// Exception thrown when device GPS or location services are disabled.
class LocationServiceDisabledException implements Exception {
  final String message;

  const LocationServiceDisabledException([
    this.message =
        'Device location services are disabled. Please turn on GPS in your device settings to trigger an SOS alert.',
  ]);

  @override
  String toString() => message;
}

/// Exception thrown when location permission is denied by the user.
class LocationPermissionDeniedException implements Exception {
  final String message;

  const LocationPermissionDeniedException([
    this.message =
        'Location permission was denied. SWAYAM requires location access to broadcast your coordinates in an emergency.',
  ]);

  @override
  String toString() => message;
}

/// Exception thrown when location permission is permanently denied.
class LocationPermissionPermanentlyDeniedException implements Exception {
  final String message;

  const LocationPermissionPermanentlyDeniedException([
    this.message =
        'Location permission is permanently denied. Please enable location permissions in app settings.',
  ]);

  @override
  String toString() => message;
}

/// Abstract contract for interacting with platform location services.
abstract class LocationProvider {
  Future<bool> isLocationServiceEnabled();
  Future<LocationPermission> checkPermission();
  Future<LocationPermission> requestPermission();
  Future<Position> getCurrentPosition();
  Future<bool> openAppSettings();
  Future<bool> openLocationSettings();
}

/// Default implementation delegating directly to the `geolocator` package.
class DefaultLocationProvider implements LocationProvider {
  const DefaultLocationProvider();

  @override
  Future<bool> isLocationServiceEnabled() =>
      Geolocator.isLocationServiceEnabled();

  @override
  Future<LocationPermission> checkPermission() =>
      Geolocator.checkPermission();

  @override
  Future<LocationPermission> requestPermission() =>
      Geolocator.requestPermission();

  @override
  Future<Position> getCurrentPosition() =>
      Geolocator.getCurrentPosition(
        locationSettings: const LocationSettings(
          accuracy: LocationAccuracy.high,
          timeLimit: Duration(seconds: 15),
        ),
      );

  @override
  Future<bool> openAppSettings() => Geolocator.openAppSettings();

  @override
  Future<bool> openLocationSettings() => Geolocator.openLocationSettings();
}

/// Service managing device location acquisition and permission checks for emergency SOS.
class LocationService {
  final LocationProvider _locationProvider;

  LocationService({LocationProvider? locationProvider})
      : _locationProvider = locationProvider ?? const DefaultLocationProvider();

  /// Obtains the device's current location with high accuracy for emergency dispatch.
  ///
  /// Performs sequential checks:
  /// 1. Verifies location services (GPS) are enabled.
  /// 2. Checks and requests location permission if denied.
  /// 3. Throws [LocationPermissionPermanentlyDeniedException] if permanently denied.
  /// 4. Acquires current position once (no continuous tracking).
  Future<Position> getCurrentLocation() async {
    final serviceEnabled = await _locationProvider.isLocationServiceEnabled();
    if (!serviceEnabled) {
      throw const LocationServiceDisabledException();
    }

    var permission = await _locationProvider.checkPermission();
    if (permission == LocationPermission.denied) {
      permission = await _locationProvider.requestPermission();
      if (permission == LocationPermission.denied) {
        throw const LocationPermissionDeniedException();
      }
    }

    if (permission == LocationPermission.deniedForever) {
      throw const LocationPermissionPermanentlyDeniedException();
    }

    return _locationProvider.getCurrentPosition();
  }

  /// Opens application settings screen where user can grant permissions.
  Future<bool> openAppSettings() => _locationProvider.openAppSettings();

  /// Opens system location settings screen where user can toggle GPS.
  Future<bool> openLocationSettings() =>
      _locationProvider.openLocationSettings();
}
