import 'package:flutter/services.dart' show appFlavor;
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// Where the app finds the server: the API base and the Keycloak issuer.
class AppConfig {
  const AppConfig({required this.apiBaseUrl, required this.keycloakIssuer});

  final String apiBaseUrl;
  final String keycloakIssuer;

  /// The laptop over a USB cable (`make mobile-reverse`).
  static const usb = AppConfig(
    apiBaseUrl: 'http://localhost:8080/api/v1',
    keycloakIssuer: 'http://localhost:8081/realms/dscc',
  );

  /// The server given to real users (`mobileapp/API.md`).
  static const live = AppConfig(
    apiBaseUrl: 'https://spectrumbd.net/erickshaw/api/v1',
    keycloakIssuer: 'https://spectrumbd.net/erickshaw/auth/realms/dscc',
  );

  /// The laptop over Wi-Fi.
  factory AppConfig.wifi(String ip) => AppConfig(
    apiBaseUrl: 'http://$ip:8080/api/v1',
    keycloakIssuer: 'http://$ip:8081/realms/dscc',
  );

  /// The first run: `--dart-define` values, else the flavor's server.
  factory AppConfig.defaults(String? flavor) {
    final base = flavor == 'live' ? live : usb;
    const api = String.fromEnvironment('API_BASE_URL');
    const issuer = String.fromEnvironment('KC_ISSUER');
    return AppConfig(
      apiBaseUrl: api.isEmpty ? base.apiBaseUrl : api,
      keycloakIssuer: issuer.isEmpty ? base.keycloakIssuer : issuer,
    );
  }

  bool get isSecure =>
      apiBaseUrl.startsWith('https://') &&
      keycloakIssuer.startsWith('https://');

  @override
  bool operator ==(Object other) =>
      other is AppConfig &&
      other.apiBaseUrl == apiBaseUrl &&
      other.keycloakIssuer == keycloakIssuer;

  @override
  int get hashCode => Object.hash(apiBaseUrl, keycloakIssuer);
}

/// An address as typed, tidied; null when it is not an http(s) address.
String? cleanAddress(String text) {
  var value = text.trim();
  while (value.endsWith('/')) {
    value = value.substring(0, value.length - 1);
  }
  final uri = Uri.tryParse(value);
  if (uri == null || uri.host.isEmpty) return null;
  if (uri.scheme != 'http' && uri.scheme != 'https') return null;
  return value;
}

bool isIpAddress(String text) {
  final parts = text.trim().split('.');
  return parts.length == 4 &&
      parts.every((p) {
        final n = int.tryParse(p);
        return n != null && n >= 0 && n <= 255;
      });
}

final sharedPreferencesProvider = Provider<SharedPreferences>(
  (ref) => throw UnimplementedError('overridden in main()'),
);

/// `local` or `live` (Android product flavor).
final flavorProvider = Provider<String?>((ref) => appFlavor);

class ConfigController extends Notifier<AppConfig> {
  static const _api = 'api_base_url';
  static const _issuer = 'keycloak_issuer';

  @override
  AppConfig build() {
    final prefs = ref.watch(sharedPreferencesProvider);
    final defaults = AppConfig.defaults(ref.watch(flavorProvider));
    return AppConfig(
      apiBaseUrl: prefs.getString(_api) ?? defaults.apiBaseUrl,
      keycloakIssuer: prefs.getString(_issuer) ?? defaults.keycloakIssuer,
    );
  }

  Future<void> save(AppConfig config) async {
    final prefs = ref.read(sharedPreferencesProvider);
    await prefs.setString(_api, config.apiBaseUrl);
    await prefs.setString(_issuer, config.keycloakIssuer);
    state = config;
  }
}

final configProvider = NotifierProvider<ConfigController, AppConfig>(
  ConfigController.new,
);
