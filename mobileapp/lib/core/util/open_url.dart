import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:url_launcher/url_launcher.dart';

/// Opens a web page in a browser tab inside the app; false when it cannot.
final openUrlProvider = Provider<Future<bool> Function(String)>(
  (ref) => (url) async {
    final uri = Uri.tryParse(url);
    if (uri == null || !(uri.isScheme('https') || uri.isScheme('http'))) {
      return false;
    }
    try {
      return await launchUrl(uri, mode: LaunchMode.inAppBrowserView);
    } on PlatformException {
      return false;
    }
  },
);
