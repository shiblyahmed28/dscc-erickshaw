import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api/api_error.dart';
import '../../core/config/app_config.dart';
import '../../core/config/preferences.dart';
import '../../core/theme/spacing.dart';
import '../../core/widgets/alert_banner.dart';
import '../../core/widgets/app_scaffold.dart';
import '../../core/widgets/buttons.dart';
import '../../l10n/app_localizations.dart';
import '../auth/auth_controller.dart';
import 'server_repository.dart';

class ServerSettingsScreen extends ConsumerStatefulWidget {
  const ServerSettingsScreen({super.key});

  @override
  ConsumerState<ServerSettingsScreen> createState() => _State();
}

class _State extends ConsumerState<ServerSettingsScreen> {
  late final _api = TextEditingController(
    text: ref.read(configProvider).apiBaseUrl,
  );
  late final _issuer = TextEditingController(
    text: ref.read(configProvider).keycloakIssuer,
  );
  (String, AlertTone)? _message;
  bool _busy = false;

  @override
  void dispose() {
    _api.dispose();
    _issuer.dispose();
    super.dispose();
  }

  void _use(AppConfig config) => setState(() {
    _api.text = config.apiBaseUrl;
    _issuer.text = config.keycloakIssuer;
    _message = null;
  });

  Future<void> _wifi() async {
    final ip = await showDialog<String>(
      context: context,
      builder: (_) => const _IpDialog(),
    );
    if (ip != null) _use(AppConfig.wifi(ip));
  }

  /// The typed addresses, or null (and a message) when they will not do.
  AppConfig? _read() {
    final l = AppLocalizations.of(context);
    final api = cleanAddress(_api.text);
    final issuer = cleanAddress(_issuer.text);
    if (api == null || issuer == null) {
      setState(() => _message = (l.invalidAddress, AlertTone.danger));
      return null;
    }
    final config = AppConfig(apiBaseUrl: api, keycloakIssuer: issuer);
    if (ref.read(flavorProvider) == 'live' && !config.isSecure) {
      setState(() => _message = (l.httpsOnly, AlertTone.danger));
      return null;
    }
    return config;
  }

  Future<void> _save() async {
    final config = _read();
    if (config == null) return;
    final changed = config != ref.read(configProvider);
    await ref.read(configProvider.notifier).save(config);
    if (changed && ref.read(meProvider) != null) {
      await ref.read(authProvider.notifier).serverChanged();
    }
    if (!mounted) return;
    setState(
      () => _message = (AppLocalizations.of(context).saved, AlertTone.success),
    );
  }

  Future<void> _test() async {
    final config = _read();
    if (config == null) return;
    final l = AppLocalizations.of(context);
    final lang = ref.read(localeProvider).languageCode;
    setState(() {
      _busy = true;
      _message = null;
    });
    (String, AlertTone) result;
    try {
      final check = await ref
          .read(serverRepositoryProvider)
          .check(config.apiBaseUrl);
      result = switch (check) {
        ServerCheck.ok => (l.testOk, AlertTone.success),
        ServerCheck.noMobileApi => (l.testNotFound, AlertTone.warning),
        ServerCheck.notOurs => (l.testNotOurs, AlertTone.danger),
      };
    } on ApiError catch (e) {
      result = (e.text(l, lang), AlertTone.danger);
    }
    if (!mounted) return;
    setState(() {
      _busy = false;
      _message = result;
    });
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final live = ref.watch(flavorProvider) == 'live';
    return AppScaffold(
      title: l.serverSettings,
      bottom: PrimaryButton(label: l.save, onPressed: _save),
      children: [
        Wrap(
          spacing: Space.s,
          runSpacing: Space.s,
          children: [
            if (!live) ...[
              ActionChip(
                label: Text(l.presetUsb),
                onPressed: () => _use(AppConfig.usb),
              ),
              ActionChip(label: Text(l.presetWifi), onPressed: _wifi),
            ],
            ActionChip(
              label: Text(l.presetLive),
              onPressed: () => _use(AppConfig.live),
            ),
          ],
        ),
        TextField(
          controller: _api,
          keyboardType: TextInputType.url,
          autocorrect: false,
          decoration: InputDecoration(labelText: l.apiAddress),
        ),
        TextField(
          controller: _issuer,
          keyboardType: TextInputType.url,
          autocorrect: false,
          decoration: InputDecoration(labelText: l.loginAddress),
        ),
        OutlineButton(
          label: l.testConnection,
          icon: Icons.wifi_tethering,
          loading: _busy,
          onPressed: _test,
        ),
        if (_message case (final text, final tone))
          AlertBanner(message: text, tone: tone),
      ],
    );
  }
}

class _IpDialog extends StatefulWidget {
  const _IpDialog();

  @override
  State<_IpDialog> createState() => _IpDialogState();
}

class _IpDialogState extends State<_IpDialog> {
  final _ip = TextEditingController();
  bool _invalid = false;

  @override
  void dispose() {
    _ip.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    return AlertDialog(
      scrollable: true,
      title: Text(l.laptopIp),
      content: TextField(
        controller: _ip,
        autofocus: true,
        keyboardType: const TextInputType.numberWithOptions(decimal: true),
        decoration: InputDecoration(
          hintText: '192.168.1.5',
          errorText: _invalid ? l.invalidIp : null,
          errorMaxLines: 3,
        ),
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.of(context).pop(),
          child: Text(l.cancel),
        ),
        TextButton(
          onPressed: () {
            final value = _ip.text.trim();
            if (isIpAddress(value)) {
              Navigator.of(context).pop(value);
            } else {
              setState(() => _invalid = true);
            }
          },
          child: Text(l.ok),
        ),
      ],
    );
  }
}
