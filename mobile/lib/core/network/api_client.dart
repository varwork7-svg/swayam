import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:http/http.dart' as http;

import '../config/api_config.dart';
import '../storage/storage_service.dart';

/// Exception thrown for any API-related failures, including HTTP error status codes
/// and client-side network failures.
class ApiException implements Exception {
  /// HTTP status code if the server responded (e.g. 400, 401, 404, 409, 413, 422, 500),
  /// or null if connection failed prior to receiving a response.
  final int? statusCode;

  /// Human-readable error message explaining the failure.
  final String message;

  /// Raw response data (parsed JSON map/list or raw string) if available.
  final dynamic data;

  /// Original underlying exception (e.g., [SocketException], [TimeoutException]) if any.
  final Object? originalException;

  const ApiException({
    this.statusCode,
    required this.message,
    this.data,
    this.originalException,
  });

  bool get isUnauthorized => statusCode == 401;
  bool get isForbidden => statusCode == 403;
  bool get isNotFound => statusCode == 404;
  bool get isConflict => statusCode == 409;
  bool get isPayloadTooLarge => statusCode == 413;
  bool get isValidationError => statusCode == 422;
  bool get isServerError => statusCode != null && statusCode! >= 500 && statusCode! < 600;
  bool get isConnectionError => statusCode == null || statusCode == 0;

  @override
  String toString() {
    if (statusCode != null) {
      return 'ApiException [$statusCode]: $message';
    }
    return 'ApiException: $message';
  }
}

/// Core HTTP client for interacting with the SWAYAM backend API.
///
/// Handles URL path resolution via [ApiConfig], automatic JWT Bearer token
/// attachment via [StorageService], JSON serialization/deserialization,
/// empty response handling (204 No Content), multipart uploads, and error parsing.
class ApiClient {
  final http.Client _client;
  final StorageService _storageService;
  final Duration defaultTimeout;

  ApiClient({
    http.Client? client,
    StorageService? storageService,
    this.defaultTimeout = const Duration(seconds: 15),
  })  : _client = client ?? http.Client(),
        _storageService = storageService ?? const StorageService();

  /// Performs an HTTP GET request.
  Future<dynamic> get(
    String path, {
    Map<String, dynamic>? queryParameters,
    Map<String, String>? headers,
    bool requiresAuth = true,
    Duration? timeout,
  }) async {
    return _executeRequest(() async {
      final uri = _buildUri(path, queryParameters);
      final requestHeaders = await _buildHeaders(
        requiresAuth: requiresAuth,
        extraHeaders: headers,
        isJson: true,
      );

      final response = await _client
          .get(uri, headers: requestHeaders)
          .timeout(timeout ?? defaultTimeout);

      return _handleResponse(response);
    });
  }

  /// Performs an HTTP POST request with an optional JSON-serializable [body].
  Future<dynamic> post(
    String path, {
    dynamic body,
    Map<String, dynamic>? queryParameters,
    Map<String, String>? headers,
    bool requiresAuth = true,
    Duration? timeout,
  }) async {
    return _executeRequest(() async {
      final uri = _buildUri(path, queryParameters);
      final requestHeaders = await _buildHeaders(
        requiresAuth: requiresAuth,
        extraHeaders: headers,
        isJson: true,
      );

      final encodedBody = body != null ? jsonEncode(body) : null;

      final response = await _client
          .post(uri, headers: requestHeaders, body: encodedBody)
          .timeout(timeout ?? defaultTimeout);

      return _handleResponse(response);
    });
  }

  /// Performs an HTTP PUT request with an optional JSON-serializable [body].
  Future<dynamic> put(
    String path, {
    dynamic body,
    Map<String, dynamic>? queryParameters,
    Map<String, String>? headers,
    bool requiresAuth = true,
    Duration? timeout,
  }) async {
    return _executeRequest(() async {
      final uri = _buildUri(path, queryParameters);
      final requestHeaders = await _buildHeaders(
        requiresAuth: requiresAuth,
        extraHeaders: headers,
        isJson: true,
      );

      final encodedBody = body != null ? jsonEncode(body) : null;

      final response = await _client
          .put(uri, headers: requestHeaders, body: encodedBody)
          .timeout(timeout ?? defaultTimeout);

      return _handleResponse(response);
    });
  }

  /// Performs an HTTP PATCH request with an optional JSON-serializable [body].
  Future<dynamic> patch(
    String path, {
    dynamic body,
    Map<String, dynamic>? queryParameters,
    Map<String, String>? headers,
    bool requiresAuth = true,
    Duration? timeout,
  }) async {
    return _executeRequest(() async {
      final uri = _buildUri(path, queryParameters);
      final requestHeaders = await _buildHeaders(
        requiresAuth: requiresAuth,
        extraHeaders: headers,
        isJson: true,
      );

      final encodedBody = body != null ? jsonEncode(body) : null;

      final response = await _client
          .patch(uri, headers: requestHeaders, body: encodedBody)
          .timeout(timeout ?? defaultTimeout);

      return _handleResponse(response);
    });
  }

  /// Performs an HTTP DELETE request.
  Future<dynamic> delete(
    String path, {
    dynamic body,
    Map<String, dynamic>? queryParameters,
    Map<String, String>? headers,
    bool requiresAuth = true,
    Duration? timeout,
  }) async {
    return _executeRequest(() async {
      final uri = _buildUri(path, queryParameters);
      final requestHeaders = await _buildHeaders(
        requiresAuth: requiresAuth,
        extraHeaders: headers,
        isJson: true,
      );

      final encodedBody = body != null ? jsonEncode(body) : null;

      final response = await _client
          .delete(uri, headers: requestHeaders, body: encodedBody)
          .timeout(timeout ?? defaultTimeout);

      return _handleResponse(response);
    });
  }

  /// Performs a multipart/form-data POST request for media file uploads.
  ///
  /// Supports either [filePath] (from local device storage) or [fileBytes] (in-memory).
  Future<dynamic> postMultipart(
    String path, {
    required String fileFieldName,
    String? filePath,
    List<int>? fileBytes,
    String? fileName,
    Map<String, String>? fields,
    Map<String, String>? headers,
    bool requiresAuth = true,
    Duration? timeout,
  }) async {
    return _executeRequest(() async {
      final uri = _buildUri(path);
      final request = http.MultipartRequest('POST', uri);

      // Add auth and extra headers (MultipartRequest manages its own Content-Type boundary)
      final requestHeaders = await _buildHeaders(
        requiresAuth: requiresAuth,
        extraHeaders: headers,
        isJson: false,
      );
      request.headers.addAll(requestHeaders);

      if (fields != null && fields.isNotEmpty) {
        request.fields.addAll(fields);
      }

      if (filePath != null && filePath.isNotEmpty) {
        final mediaType = _resolveMediaType(fileName ?? filePath);
        final multipartFile = await http.MultipartFile.fromPath(
          fileFieldName,
          filePath,
          filename: fileName,
          contentType: mediaType,
        );
        request.files.add(multipartFile);
      } else if (fileBytes != null) {
        final name = fileName ?? 'upload.jpg';
        final mediaType = _resolveMediaType(name);
        final multipartFile = http.MultipartFile.fromBytes(
          fileFieldName,
          fileBytes,
          filename: name,
          contentType: mediaType,
        );
        request.files.add(multipartFile);
      } else {
        throw const ApiException(
          message: 'Multipart upload requires either filePath or fileBytes',
        );
      }

      final streamedResponse =
          await _client.send(request).timeout(timeout ?? defaultTimeout);
      final response = await http.Response.fromStream(streamedResponse);
      return _handleResponse(response);
    });
  }

  http.MediaType _resolveMediaType(String pathOrName) {
    final lower = pathOrName.toLowerCase();
    if (lower.endsWith('.png')) {
      return http.MediaType('image', 'png');
    } else if (lower.endsWith('.webp')) {
      return http.MediaType('image', 'webp');
    } else if (lower.endsWith('.jpg') || lower.endsWith('.jpeg')) {
      return http.MediaType('image', 'jpeg');
    }
    return http.MediaType('application', 'octet-stream');
  }

  /// Closes the underlying HTTP client.
  void close() {
    _client.close();
  }

  // --- Internal Helpers ---

  Uri _buildUri(String path, [Map<String, dynamic>? queryParameters]) {
    final fullUrl = ApiConfig.endpoint(path);
    final uri = Uri.parse(fullUrl);
    if (queryParameters != null && queryParameters.isNotEmpty) {
      final stringParams = queryParameters.map(
        (key, value) => MapEntry(key, value?.toString() ?? ''),
      );
      return uri.replace(queryParameters: stringParams);
    }
    return uri;
  }

  Future<Map<String, String>> _buildHeaders({
    required bool requiresAuth,
    Map<String, String>? extraHeaders,
    required bool isJson,
  }) async {
    final headers = <String, String>{};

    if (isJson) {
      headers['Content-Type'] = 'application/json';
      headers['Accept'] = 'application/json';
    }

    if (requiresAuth) {
      final token = await _storageService.getAccessToken();
      if (token != null && token.isNotEmpty) {
        headers['Authorization'] = 'Bearer $token';
      }
    }

    if (extraHeaders != null && extraHeaders.isNotEmpty) {
      headers.addAll(extraHeaders);
    }

    return headers;
  }

  dynamic _handleResponse(http.Response response) {
    final statusCode = response.statusCode;

    // 2xx Success
    if (statusCode >= 200 && statusCode < 300) {
      // Empty response body (e.g. 204 No Content)
      if (statusCode == 204 || response.body.trim().isEmpty) {
        return null;
      }

      try {
        final decoded = jsonDecode(utf8.decode(response.bodyBytes));
        return decoded;
      } catch (_) {
        return response.body;
      }
    }

    // 4xx / 5xx Error handling
    final errorMsg = _extractErrorMessage(statusCode, response.body);
    dynamic parsedData;
    try {
      parsedData = response.body.isNotEmpty ? jsonDecode(response.body) : null;
    } catch (_) {
      parsedData = response.body;
    }

    throw ApiException(
      statusCode: statusCode,
      message: errorMsg,
      data: parsedData,
    );
  }

  String _extractErrorMessage(int statusCode, String body) {
    if (body.trim().isEmpty) {
      return _defaultMessageForStatus(statusCode);
    }

    try {
      final decoded = jsonDecode(body);
      if (decoded is Map<String, dynamic>) {
        // FastAPI HTTPException standard detail field
        final detail = decoded['detail'];
        if (detail is String && detail.trim().isNotEmpty) {
          return detail.trim();
        }

        // FastAPI/Pydantic validation errors: [{"loc": [...], "msg": "..."}]
        if (detail is List && detail.isNotEmpty) {
          final messages = detail.map((item) {
            if (item is Map<String, dynamic>) {
              final locList = item['loc'];
              final loc = locList is List ? locList.join('.') : '';
              final msg = item['msg'] as String? ?? '';
              return loc.isNotEmpty ? '$loc: $msg' : msg;
            }
            return item.toString();
          }).where((m) => m.isNotEmpty);

          if (messages.isNotEmpty) {
            return messages.join('; ');
          }
        }

        final message = decoded['message'] ?? decoded['error'];
        if (message is String && message.trim().isNotEmpty) {
          return message.trim();
        }
      }
    } catch (_) {
      // Non-JSON response text
      if (body.length < 200 && !body.contains('<html')) {
        return body.trim();
      }
    }

    return _defaultMessageForStatus(statusCode);
  }

  String _defaultMessageForStatus(int statusCode) {
    switch (statusCode) {
      case 400:
        return 'Bad request';
      case 401:
        return 'Could not validate credentials';
      case 403:
        return 'Access forbidden';
      case 404:
        return 'Resource not found';
      case 409:
        return 'Conflict: Resource already exists';
      case 413:
        return 'Payload too large. File exceeds allowed size.';
      case 422:
        return 'Validation error';
      case 500:
      case 502:
      case 503:
      case 504:
        return 'Server error. Please try again later.';
      default:
        return 'Request failed with status $statusCode';
    }
  }

  Future<T> _executeRequest<T>(Future<T> Function() action) async {
    try {
      return await action();
    } on ApiException {
      rethrow;
    } on SocketException catch (e) {
      throw ApiException(
        message: 'Network connection failed: Unable to connect to backend server',
        originalException: e,
      );
    } on http.ClientException catch (e) {
      throw ApiException(
        message: 'HTTP client error: ${e.message}',
        originalException: e,
      );
    } on TimeoutException catch (e) {
      throw ApiException(
        message: 'Request timed out: Server took too long to respond',
        originalException: e,
      );
    } catch (e) {
      throw ApiException(
        message: 'Network request error: $e',
        originalException: e,
      );
    }
  }
}
