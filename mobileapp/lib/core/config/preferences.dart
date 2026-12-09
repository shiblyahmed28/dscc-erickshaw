import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import 'app_config.dart';

/// Bangla is the default; the choice is remembered.
class LocaleController extends Notifier<Locale> {
  static const _key = 'locale';

  @override
  Locale build() =>
      Locale(ref.watch(sharedPreferencesProvider).getString(_key) ?? 'bn');

  Future<void> set(String code) async {
    await ref.read(sharedPreferencesProvider).setString(_key, code);
    state = Locale(code);
  }
}

final localeProvider = NotifierProvider<LocaleController, Locale>(
  LocaleController.new,
);

/// Which kind of user chose the app: it picks the Keycloak client.
enum AppRole { citizen, officer }

class RoleController extends Notifier<AppRole?> {
  static const _key = 'role';

  @override
  AppRole? build() {
    final saved = ref.watch(sharedPreferencesProvider).getString(_key);
    return AppRole.values.where((r) => r.name == saved).firstOrNull;
  }

  Future<void> set(AppRole role) async {
    await ref.read(sharedPreferencesProvider).setString(_key, role.name);
    state = role;
  }
}

final roleProvider = NotifierProvider<RoleController, AppRole?>(
  RoleController.new,
);
