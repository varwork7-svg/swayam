import 'package:url_launcher/url_launcher.dart';

/// Abstract adapter wrapping URL launching operations for unit testability.
abstract class UrlLauncherAdapter {
  Future<bool> launch(
    Uri uri, {
    LaunchMode mode = LaunchMode.externalApplication,
  });
}

/// Default implementation delegating directly to `package:url_launcher`.
class DefaultUrlLauncherAdapter implements UrlLauncherAdapter {
  const DefaultUrlLauncherAdapter();

  @override
  Future<bool> launch(
    Uri uri, {
    LaunchMode mode = LaunchMode.externalApplication,
  }) {
    return launchUrl(uri, mode: mode);
  }
}

/// Service managing external navigation and map launches for emergency response.
///
/// Encapsulates coordinate validation, primary Google Maps directions HTTPS URI generation,
/// web map fallback (OpenStreetMap), and safe launching with error containment.
class MapNavigationService {
  final UrlLauncherAdapter _launcher;

  MapNavigationService({UrlLauncherAdapter? launcher})
    : _launcher = launcher ?? const DefaultUrlLauncherAdapter();

  /// Validates whether [latitude] and [longitude] fall within standard geographic bounds.
  ///
  /// - Latitude must be within [-90.0, 90.0]
  /// - Longitude must be within [-180.0, 180.0]
  /// - Coordinates must be finite and not NaN
  bool isValidCoordinates(double latitude, double longitude) {
    if (latitude.isNaN ||
        longitude.isNaN ||
        latitude.isInfinite ||
        longitude.isInfinite) {
      return false;
    }
    return latitude >= -90.0 &&
        latitude <= 90.0 &&
        longitude >= -180.0 &&
        longitude <= 180.0;
  }

  /// Builds the primary directions-specific Google Maps HTTPS URI.
  ///
  /// Format: `https://www.google.com/maps/dir/?api=1&destination=<latitude>,<longitude>`
  Uri buildPrimaryMapUri(double latitude, double longitude) {
    return Uri(
      scheme: 'https',
      host: 'www.google.com',
      path: '/maps/dir/',
      queryParameters: {'api': '1', 'destination': '$latitude,$longitude'},
    );
  }

  /// Alias for [buildPrimaryMapUri].
  Uri buildDirectionsUri(double latitude, double longitude) =>
      buildPrimaryMapUri(latitude, longitude);

  /// Builds a legacy platform-independent `geo:` URI.
  ///
  /// Format: `geo:<latitude>,<longitude>`
  Uri buildGeoUri(double latitude, double longitude) {
    return Uri(scheme: 'geo', path: '$latitude,$longitude');
  }

  /// Builds the web-based OpenStreetMap fallback URI.
  ///
  /// Format: `https://www.openstreetmap.org/?mlat=<latitude>&mlon=<longitude>#map=18/<latitude>/<longitude>`
  Uri buildFallbackMapUri(double latitude, double longitude) {
    return Uri(
      scheme: 'https',
      host: 'www.openstreetmap.org',
      path: '/',
      queryParameters: {
        'mlat': latitude.toString(),
        'mlon': longitude.toString(),
      },
      fragment: 'map=18/$latitude/$longitude',
    );
  }

  /// Navigates to the destination specified by [latitude] and [longitude].
  ///
  /// Execution sequence:
  /// 1. Validates coordinate bounds. Returns `false` if invalid.
  /// 2. Attempts to launch the primary directions-specific Google Maps HTTPS URI
  ///    (`https://www.google.com/maps/dir/?api=1&destination=<latitude>,<longitude>`)
  ///    via [LaunchMode.externalApplication].
  /// 3. If the primary launch fails or throws, attempts the HTTPS OpenStreetMap fallback.
  /// 4. Returns `true` if either launch succeeds; returns `false` if both fail.
  ///
  /// Never throws unhandled platform exceptions.
  Future<bool> navigateToCoordinates(double latitude, double longitude) async {
    if (!isValidCoordinates(latitude, longitude)) {
      return false;
    }

    // 1. Attempt primary directions-specific Google Maps HTTPS URI
    final primaryUri = buildPrimaryMapUri(latitude, longitude);
    try {
      final primaryLaunched = await _launcher.launch(
        primaryUri,
        mode: LaunchMode.externalApplication,
      );
      if (primaryLaunched) {
        return true;
      }
    } catch (_) {
      // Launcher exception treated as failure; proceed to fallback
    }

    // 2. Attempt web fallback (OpenStreetMap)
    final fallbackUri = buildFallbackMapUri(latitude, longitude);
    try {
      final fallbackLaunched = await _launcher.launch(
        fallbackUri,
        mode: LaunchMode.externalApplication,
      );
      return fallbackLaunched;
    } catch (_) {
      // Launcher exception treated as failure
      return false;
    }
  }
}
