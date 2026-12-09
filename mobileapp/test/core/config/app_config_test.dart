import 'package:dscc_erickshaw/core/config/app_config.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';

Future<ProviderContainer> _container(String flavor) async {
  final container = ProviderContainer(
    overrides: [
      sharedPreferencesProvider.overrideWithValue(
        await SharedPreferences.getInstance(),
      ),
      flavorProvider.overrideWithValue(flavor),
    ],
  );
  addTearDown(container.dispose);
  return container;
}

void main() {
  setUp(() => SharedPreferences.setMockInitialValues({}));

  test(
    'the local app starts on the laptop, the live app on the server',
    () async {
      expect((await _container('local')).read(configProvider), AppConfig.usb);
      expect((await _container('live')).read(configProvider), AppConfig.live);
    },
  );

  test('saved addresses are read back at the next start', () async {
    final wifi = AppConfig.wifi('10.0.0.7');
    await (await _container('local')).read(configProvider.notifier).save(wifi);

    expect((await _container('local')).read(configProvider), wifi);
  });

  test('the Wi-Fi preset is built from an IP', () {
    final wifi = AppConfig.wifi('192.168.1.5');

    expect(wifi.apiBaseUrl, 'http://192.168.1.5:8080/api/v1');
    expect(wifi.keycloakIssuer, 'http://192.168.1.5:8081/realms/dscc');
    expect(wifi.isSecure, isFalse);
    expect(AppConfig.live.isSecure, isTrue);
  });

  test('addresses are tidied and checked', () {
    expect(cleanAddress(' https://a.test/api/v1// '), 'https://a.test/api/v1');
    expect(cleanAddress('ftp://a.test'), isNull);
    expect(cleanAddress('a.test'), isNull);
    expect(isIpAddress('192.168.1.5'), isTrue);
    expect(isIpAddress('192.168.1'), isFalse);
  });
}
