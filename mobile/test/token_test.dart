import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/models/token.dart';

void main() {
  group('Token Model Tests', () {
    test('Token.fromJson correctly parses backend authentication response', () {
      final jsonResponse = {
        'access_token': 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.dummy_token_payload',
        'token_type': 'bearer',
      };

      final token = Token.fromJson(jsonResponse);

      expect(token.accessToken, 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.dummy_token_payload');
      expect(token.tokenType, 'bearer');
    });

    test('Token.fromJson uses default token_type if missing in response', () {
      final jsonResponse = {
        'access_token': 'test_token_123',
      };

      final token = Token.fromJson(jsonResponse);

      expect(token.accessToken, 'test_token_123');
      expect(token.tokenType, 'bearer');
    });

    test('Token.toJson serializes to expected backend JSON structure', () {
      const token = Token(
        accessToken: 'jwt_sample_secret_token',
        tokenType: 'bearer',
      );

      final json = token.toJson();

      expect(json, {
        'access_token': 'jwt_sample_secret_token',
        'token_type': 'bearer',
      });
    });

    test('Token equality and toString work correctly', () {
      const tokenA = Token(accessToken: 'token_1', tokenType: 'bearer');
      const tokenB = Token(accessToken: 'token_1', tokenType: 'bearer');
      const tokenC = Token(accessToken: 'token_2', tokenType: 'bearer');

      expect(tokenA, equals(tokenB));
      expect(tokenA.hashCode, equals(tokenB.hashCode));
      expect(tokenA == tokenC, isFalse);
      expect(tokenA.toString(), contains('bearer'));
    });
  });
}
