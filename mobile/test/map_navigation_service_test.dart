import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/services/map_navigation_service.dart';
import 'package:url_launcher/url_launcher.dart';

/// Test double simulating URL launching with configurable responses and invocation logs.
class FakeUrlLauncherAdapter implements UrlLauncherAdapter {
  final List<Uri> launchedUris = [];
  final List<LaunchMode> launchedModes = [];

  bool Function(Uri uri, LaunchMode mode)? onLaunch;

  FakeUrlLauncherAdapter({this.onLaunch});

  @override
  Future<bool> launch(
    Uri uri, {
    LaunchMode mode = LaunchMode.externalApplication,
  }) async {
    launchedUris.add(uri);
    launchedModes.add(mode);

    if (onLaunch != null) {
      return onLaunch!(uri, mode);
    }
    return true;
  }
}

void main() {
  group('MapNavigationService - Coordinate Validation', () {
    late MapNavigationService service;

    setUp(() {
      service = MapNavigationService(launcher: FakeUrlLauncherAdapter());
    });

    test('validates correct coordinates within normal range', () {
      expect(service.isValidCoordinates(12.9716, 77.5946), isTrue);
      expect(service.isValidCoordinates(0.0, 0.0), isTrue);
      expect(service.isValidCoordinates(-33.8688, 151.2093), isTrue);
    });

    test('validates boundary coordinates', () {
      expect(service.isValidCoordinates(90.0, 180.0), isTrue);
      expect(service.isValidCoordinates(-90.0, -180.0), isTrue);
      expect(service.isValidCoordinates(90.0, -180.0), isTrue);
      expect(service.isValidCoordinates(-90.0, 180.0), isTrue);
    });

    test('rejects latitude greater than 90.0', () {
      expect(service.isValidCoordinates(91.0, 77.0), isFalse);
      expect(service.isValidCoordinates(100.0, 77.0), isFalse);
      expect(service.isValidCoordinates(90.0001, 77.0), isFalse);
    });

    test('rejects latitude less than -90.0', () {
      expect(service.isValidCoordinates(-91.0, 77.0), isFalse);
      expect(service.isValidCoordinates(-100.0, 77.0), isFalse);
      expect(service.isValidCoordinates(-90.0001, 77.0), isFalse);
    });

    test('rejects longitude greater than 180.0', () {
      expect(service.isValidCoordinates(12.0, 181.0), isFalse);
      expect(service.isValidCoordinates(12.0, 200.0), isFalse);
      expect(service.isValidCoordinates(12.0, 180.0001), isFalse);
    });

    test('rejects longitude less than -180.0', () {
      expect(service.isValidCoordinates(12.0, -181.0), isFalse);
      expect(service.isValidCoordinates(12.0, -200.0), isFalse);
      expect(service.isValidCoordinates(12.0, -180.0001), isFalse);
    });

    test('rejects NaN and infinite coordinates', () {
      expect(service.isValidCoordinates(double.nan, 77.0), isFalse);
      expect(service.isValidCoordinates(12.0, double.nan), isFalse);
      expect(service.isValidCoordinates(double.infinity, 77.0), isFalse);
      expect(
        service.isValidCoordinates(12.0, double.negativeInfinity),
        isFalse,
      );
    });
  });

  group('MapNavigationService - URI Construction', () {
    late MapNavigationService service;

    setUp(() {
      service = MapNavigationService(launcher: FakeUrlLauncherAdapter());
    });

    test(
      'buildPrimaryMapUri generates expected Google Maps directions HTTPS URI',
      () {
        final uri = service.buildPrimaryMapUri(21.1950, 72.8250);

        expect(uri.scheme, 'https');
        expect(uri.host, 'www.google.com');
        expect(uri.path, '/maps/dir/');
        expect(uri.queryParameters['api'], '1');
        expect(uri.queryParameters['destination'], '21.195,72.825');
        expect(
          uri.toString(),
          'https://www.google.com/maps/dir/?api=1&destination=21.195%2C72.825',
        );
      },
    );

    test('buildDirectionsUri aliases buildPrimaryMapUri and formats destination directly', () {
      final uri = service.buildDirectionsUri(12.9716, 77.5946);

      expect(uri.scheme, 'https');
      expect(uri.host, 'www.google.com');
      expect(uri.path, '/maps/dir/');
      expect(uri.queryParameters['api'], '1');
      expect(uri.queryParameters['destination'], '12.9716,77.5946');
    });

    test('buildGeoUri generates expected platform-independent geo: URI', () {
      final uri = service.buildGeoUri(12.9716, 77.5946);

      expect(uri.scheme, 'geo');
      expect(uri.path, '12.9716,77.5946');
      expect(uri.toString(), 'geo:12.9716,77.5946');
    });

    test('buildFallbackMapUri generates valid OpenStreetMap destination URL with coordinates', () {
      final uri = service.buildFallbackMapUri(12.9716, 77.5946);

      expect(uri.scheme, 'https');
      expect(uri.host, 'www.openstreetmap.org');
      expect(uri.queryParameters['mlat'], '12.9716');
      expect(uri.queryParameters['mlon'], '77.5946');
      expect(uri.fragment, 'map=18/12.9716/77.5946');
      expect(
        uri.toString(),
        'https://www.openstreetmap.org/?mlat=12.9716&mlon=77.5946#map=18/12.9716/77.5946',
      );
    });
  });

  group('MapNavigationService - Navigation Execution & Fallback Logic', () {
    test('rejects invalid coordinates without attempting any launch', () async {
      final fakeLauncher = FakeUrlLauncherAdapter();
      final service = MapNavigationService(launcher: fakeLauncher);

      final resultLat = await service.navigateToCoordinates(95.0, 77.0);
      expect(resultLat, isFalse);
      expect(fakeLauncher.launchedUris, isEmpty);

      final resultLon = await service.navigateToCoordinates(12.0, 190.0);
      expect(resultLon, isFalse);
      expect(fakeLauncher.launchedUris, isEmpty);

      final resultNegativeLat = await service.navigateToCoordinates(
        -91.0,
        77.0,
      );
      expect(resultNegativeLat, isFalse);
      expect(fakeLauncher.launchedUris, isEmpty);

      final resultNegativeLon = await service.navigateToCoordinates(
        12.0,
        -181.0,
      );
      expect(resultNegativeLon, isFalse);
      expect(fakeLauncher.launchedUris, isEmpty);
    });

    test('when primary Google Maps directions URI launches successfully, returns success and does not launch fallback', () async {
      final fakeLauncher = FakeUrlLauncherAdapter(
        onLaunch: (uri, mode) => true,
      );
      final service = MapNavigationService(launcher: fakeLauncher);

      final result = await service.navigateToCoordinates(21.1950, 72.8250);

      expect(result, isTrue);
      expect(fakeLauncher.launchedUris.length, 1);
      final launchedUri = fakeLauncher.launchedUris.first;
      expect(launchedUri.scheme, 'https');
      expect(launchedUri.host, 'www.google.com');
      expect(launchedUri.path, '/maps/dir/');
      expect(launchedUri.queryParameters['api'], '1');
      expect(launchedUri.queryParameters['destination'], '21.195,72.825');
      expect(fakeLauncher.launchedModes.first, LaunchMode.externalApplication);
    });

    test('when primary Google Maps URI fails but HTTPS fallback succeeds, returns success and tries both in order', () async {
      final fakeLauncher = FakeUrlLauncherAdapter(
        onLaunch: (uri, mode) {
          if (uri.host == 'www.google.com') {
            return false;
          }
          if (uri.host == 'www.openstreetmap.org') {
            return true;
          }
          return false;
        },
      );
      final service = MapNavigationService(launcher: fakeLauncher);

      final result = await service.navigateToCoordinates(12.9716, 77.5946);

      expect(result, isTrue);
      expect(fakeLauncher.launchedUris.length, 2);

      // 1st attempt: primary Google Maps directions URI
      expect(fakeLauncher.launchedUris[0].scheme, 'https');
      expect(fakeLauncher.launchedUris[0].host, 'www.google.com');
      expect(fakeLauncher.launchedUris[0].path, '/maps/dir/');
      expect(fakeLauncher.launchedUris[0].queryParameters['api'], '1');
      expect(
        fakeLauncher.launchedUris[0].queryParameters['destination'],
        '12.9716,77.5946',
      );
      expect(fakeLauncher.launchedModes[0], LaunchMode.externalApplication);

      // 2nd attempt: OpenStreetMap HTTPS fallback
      expect(fakeLauncher.launchedUris[1].scheme, 'https');
      expect(fakeLauncher.launchedUris[1].host, 'www.openstreetmap.org');
      expect(fakeLauncher.launchedUris[1].queryParameters['mlat'], '12.9716');
      expect(fakeLauncher.launchedUris[1].queryParameters['mlon'], '77.5946');
      expect(fakeLauncher.launchedUris[1].fragment, 'map=18/12.9716/77.5946');
      expect(fakeLauncher.launchedModes[1], LaunchMode.externalApplication);
    });

    test(
      'when both primary and HTTPS fallback fail, returns failure',
      () async {
        final fakeLauncher = FakeUrlLauncherAdapter(
          onLaunch: (uri, mode) => false,
        );
        final service = MapNavigationService(launcher: fakeLauncher);

        final result = await service.navigateToCoordinates(12.9716, 77.5946);

        expect(result, isFalse);
        expect(fakeLauncher.launchedUris.length, 2);
        expect(fakeLauncher.launchedUris[0].host, 'www.google.com');
        expect(fakeLauncher.launchedUris[1].host, 'www.openstreetmap.org');
      },
    );

    test('when primary launcher throws an exception, safely catches it and proceeds to fallback', () async {
      final fakeLauncher = FakeUrlLauncherAdapter(
        onLaunch: (uri, mode) {
          if (uri.host == 'www.google.com') {
            throw Exception('Platform failure launching Google Maps URL');
          }
          return true;
        },
      );
      final service = MapNavigationService(launcher: fakeLauncher);

      final result = await service.navigateToCoordinates(12.9716, 77.5946);

      expect(result, isTrue);
      expect(fakeLauncher.launchedUris.length, 2);
      expect(fakeLauncher.launchedUris[0].host, 'www.google.com');
      expect(fakeLauncher.launchedUris[1].host, 'www.openstreetmap.org');
    });

    test('when both launcher attempts throw exceptions, safely returns failure without throwing', () async {
      final fakeLauncher = FakeUrlLauncherAdapter(
        onLaunch: (uri, mode) {
          throw Exception('Fatal platform channel error for ${uri.host}');
        },
      );
      final service = MapNavigationService(launcher: fakeLauncher);

      final result = await service.navigateToCoordinates(12.9716, 77.5946);

      expect(result, isFalse);
      expect(fakeLauncher.launchedUris.length, 2);
    });
  });
}
