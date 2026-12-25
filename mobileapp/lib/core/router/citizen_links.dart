import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../l10n/app_localizations.dart';
import '../config/app_config.dart';
import '../util/open_url.dart';

/// The portal pages the app has a screen for. The server names a page by its
/// path in the citizen portal; every other page opens in the browser tab.
const _screens = {
  '/home': '/c/home',
  '/profile': '/c/profile',
  '/apply': '/c/apply',
  '/apply/erickshaw': '/c/apply/new',
  '/applications': '/c/apps',
  '/notifications': '/c/notifications',
  '/dues': '/c/pay',
  '/payments': '/c/pay',
  '/cases': '/c/pay',
  '/vehicles': '/c/mine',
  '/licences': '/c/mine',
};

// a licence application has the same page; its form is opened from there
final _application = RegExp(r'^/(?:licence-)?applications/([0-9a-zA-Z-]+)$');
final _form = RegExp(r'^/apply/([0-9a-fA-F-]{36})$');
final _bill = RegExp(r'^/dues/([0-9a-zA-Z-]+)/pay$');

/// The app's own screen for a portal page, or null.
String? citizenRoute(String target) {
  final application = _application.firstMatch(target);
  if (application != null) return '/c/applications/${application.group(1)}';
  final form = _form.firstMatch(target);
  if (form != null) return '/c/apply/${form.group(1)}';
  final bill = _bill.firstMatch(target);
  if (bill != null) return '/c/bills/${bill.group(1)}';
  return _screens[target];
}

/// The five tabs are switched to; every other screen opens on top.
const _tabs = {'/c/home', '/c/apps', '/c/pay', '/c/mine', '/c/profile'};

/// The web address of a portal page: the portal is beside the API.
String portalUrl(String apiBaseUrl, String target) =>
    '${apiBaseUrl.replaceFirst(RegExp(r'/api/v1/?$'), '')}/citizen$target';

/// The portal page a message links to; null when it is not a citizen page.
String? portalPath(String link) {
  final uri = Uri.tryParse(link);
  if (uri == null) return null;
  const mark = '/citizen/';
  final at = uri.path.indexOf(mark);
  return at < 0 ? null : uri.path.substring(at + mark.length - 1);
}

/// Opens a page of the citizen portal in the browser tab.
Future<void> openPortalPage(
  BuildContext context,
  WidgetRef ref,
  String target,
) async {
  final url = portalUrl(ref.read(configProvider).apiBaseUrl, target);
  if (await ref.read(openUrlProvider)(url) || !context.mounted) return;
  ScaffoldMessenger.of(context).showSnackBar(
    SnackBar(content: Text(AppLocalizations.of(context).cannotOpenPage)),
  );
}

/// Follows a button of the server: the app's screen, else the portal page.
Future<void> openCitizenTarget(
  BuildContext context,
  WidgetRef ref,
  String target,
) async {
  final route = citizenRoute(target);
  if (route == null) return openPortalPage(context, ref, target);
  if (_tabs.contains(route)) {
    context.go(route);
  } else {
    await context.push(route);
  }
}
