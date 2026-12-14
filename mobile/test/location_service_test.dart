import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/services/location_service.dart';

class FakeLocationProvider implements LocationProvider {
  bool serviceEnabled;
  LocationPermission permission;
  LocationPermission? permissionOnRequest;
  Position? positionToReturn;
  bool appSettingsOpened = false;
  bool locationSettingsOpened = false;
  int requestPermissionCallCount = 0;

  FakeLocationProvider({
    this.serviceEnabled = true,
    this.permission = LocationPermission.whileInUse,
    this.permissionOnRequest,
    this.positionToReturn,
  });

  @override
  Future<bool> isLocationServiceEnabled() async => serviceEnabled;

  @override
  Future<LocationPermission> checkPermission() async => permission;

  @override
  Future<LocationPermission> requestPermission() async {
    requestPermissionCallCount++;
    if (permissionOnRequest != null) {
      permission = permissionOnRequest!;
    }
    return permission;
  }

  @override
  Future<Position> getCurrentPosition() async {
    return positionToReturn ??
        Position(
          longitude: 72.8311,
          latitude: 21.1702,
          timestamp: DateTime.now(),
          accuracy: 5.0,
          altitude: 0.0,
          altitudeAccuracy: 0.0,
          heading: 0.0,
          headingAccuracy: 0.0,
          speed: 0.0,
          speedAccuracy: 0.0,
        );
  }

  @override
  Future<bool> openAppSettings() async {
    appSettingsOpened = true;
    return true;
  }

  @override
  Future<bool> openLocationSettings() async {
    locationSettingsOpened = true;
    return true;
  }
}

void main() {
  group('LocationService Tests', () {
    test('throws LocationServiceDisabledException when device GPS is disabled', () async {
      final fakeProvider = FakeLocationProvider(serviceEnabled: false);
      final locationService = LocationService(locationProvider: fakeProvider);

      await expectLater(
        () => locationService.getCurrentLocation(),
        throwsA(isA<LocationServiceDisabledException>()),
      );
    });

    test('requests permission when initially denied, and succeeds when granted', () async {
      final fakeProvider = FakeLocationProvider(
        serviceEnabled: true,
        permission: LocationPermission.denied,
        permissionOnRequest: LocationPermission.whileInUse,
        positionToReturn: Position(
          longitude: 72.8311,
          latitude: 21.1702,
          timestamp: DateTime.now(),
          accuracy: 10.0,
          altitude: 0.0,
          altitudeAccuracy: 0.0,
          heading: 0.0,
          headingAccuracy: 0.0,
          speed: 0.0,
          speedAccuracy: 0.0,
        ),
      );
      final locationService = LocationService(locationProvider: fakeProvider);

      final position = await locationService.getCurrentLocation();

      expect(position.latitude, 21.1702);
      expect(position.longitude, 72.8311);
      expect(fakeProvider.requestPermissionCallCount, 1);
    });

    test('throws LocationPermissionDeniedException when user denies permission request', () async {
      final fakeProvider = FakeLocationProvider(
        serviceEnabled: true,
        permission: LocationPermission.denied,
        permissionOnRequest: LocationPermission.denied,
      );
      final locationService = LocationService(locationProvider: fakeProvider);

      await expectLater(
        () => locationService.getCurrentLocation(),
        throwsA(isA<LocationPermissionDeniedException>()),
      );
      expect(fakeProvider.requestPermissionCallCount, 1);
    });

    test('throws LocationPermissionPermanentlyDeniedException without requesting permission', () async {
      final fakeProvider = FakeLocationProvider(
        serviceEnabled: true,
        permission: LocationPermission.deniedForever,
      );
      final locationService = LocationService(locationProvider: fakeProvider);

      await expectLater(
        () => locationService.getCurrentLocation(),
        throwsA(isA<LocationPermissionPermanentlyDeniedException>()),
      );
      expect(fakeProvider.requestPermissionCallCount, 0);
    });

    test('returns position directly when permission already granted', () async {
      final fakeProvider = FakeLocationProvider(
        serviceEnabled: true,
        permission: LocationPermission.whileInUse,
      );
      final locationService = LocationService(locationProvider: fakeProvider);

      final position = await locationService.getCurrentLocation();

      expect(position.latitude, 21.1702);
      expect(position.longitude, 72.8311);
      expect(fakeProvider.requestPermissionCallCount, 0);
    });

    test('openAppSettings and openLocationSettings delegate properly', () async {
      final fakeProvider = FakeLocationProvider();
      final locationService = LocationService(locationProvider: fakeProvider);

      expect(await locationService.openAppSettings(), isTrue);
      expect(fakeProvider.appSettingsOpened, isTrue);

      expect(await locationService.openLocationSettings(), isTrue);
      expect(fakeProvider.locationSettingsOpened, isTrue);
    });
  });
}
