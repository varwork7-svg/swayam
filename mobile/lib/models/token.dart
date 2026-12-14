/// Data model representing a JWT authentication token returned by the backend.
///
/// Matches the backend schema:
/// ```json
/// {
///   "access_token": "...",
///   "token_type": "bearer"
/// }
/// ```
class Token {
  final String accessToken;
  final String tokenType;

  const Token({
    required this.accessToken,
    this.tokenType = 'bearer',
  });

  /// Creates a [Token] instance from deserialized JSON.
  factory Token.fromJson(Map<String, dynamic> json) {
    return Token(
      accessToken: json['access_token'] as String? ?? '',
      tokenType: json['token_type'] as String? ?? 'bearer',
    );
  }

  /// Serializes this [Token] into JSON map format matching backend expectations.
  Map<String, dynamic> toJson() {
    return {
      'access_token': accessToken,
      'token_type': tokenType,
    };
  }

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is Token &&
          runtimeType == other.runtimeType &&
          accessToken == other.accessToken &&
          tokenType == other.tokenType;

  @override
  int get hashCode => Object.hash(accessToken, tokenType);

  @override
  String toString() =>
      'Token(tokenType: $tokenType, accessToken: ${accessToken.isEmpty ? "empty" : "***"})';
}
