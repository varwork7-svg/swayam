import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/core/storage/storage_service.dart';

/// In-memory fake of [FlutterSecureStorage] for unit testing.
class FakeFlutterSecureStorage extends FlutterSecureStorage {
  final Map<String, String> _map = {};

  FakeFlutterSecureStorage() : super();

  @override
  Future<void> write({
    required String key,
    required String? value,
    AppleOptions? iOptions,
    AndroidOptions? aOptions,
    LinuxOptions? lOptions,
    WebOptions? webOptions,
    MacOsOptions? mOptions,
    WindowsOptions? wOptions,
  }) async {
    if (value != null) {
      _map[key] = value;
    } else {
      _map.remove(key);
    }
  }

  @override
  Future<String?> read({
    required String key,
    AppleOptions? iOptions,
    AndroidOptions? aOptions,
    LinuxOptions? lOptions,
    WebOptions? webOptions,
    MacOsOptions? mOptions,
    WindowsOptions? wOptions,
  }) async {
    return _map[key];
  }

  @override
  Future<void> delete({
    required String key,
    AppleOptions? iOptions,
    AndroidOptions? aOptions,
    LinuxOptions? lOptions,
    WebOptions? webOptions,
    MacOsOptions? mOptions,
    WindowsOptions? wOptions,
  }) async {
    _map.remove(key);
  }
}

void main() {
  group('StorageService Tests', () {
    late FakeFlutterSecureStorage fakeStorage;
    late StorageService service;

    setUp(() {
      fakeStorage = FakeFlutterSecureStorage();
      service = StorageService(fakeStorage);
    });

    test('Initial token state is null and hasAccessToken is false', () async {
      expect(await service.getAccessToken(), isNull);
      expect(await service.hasAccessToken(), isFalse);
    });

    test('saveAccessToken saves token under centralized key', () async {
      await service.saveAccessToken('sample_jwt_123');

      expect(await service.getAccessToken(), 'sample_jwt_123');
      expect(await service.hasAccessToken(), isTrue);
      expect(await fakeStorage.read(key: StorageService.accessTokenKey), 'sample_jwt_123');
    });

    test('deleteAccessToken removes token from secure storage', () async {
      await service.saveAccessToken('sample_jwt_123');
      expect(await service.hasAccessToken(), isTrue);

      await service.deleteAccessToken();

      expect(await service.getAccessToken(), isNull);
      expect(await service.hasAccessToken(), isFalse);
      expect(await fakeStorage.read(key: StorageService.accessTokenKey), isNull);
    });
  });
}
