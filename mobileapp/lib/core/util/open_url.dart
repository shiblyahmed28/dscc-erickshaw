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

/// Opens the phone's dialler with a number; the person presses "call".
final dialProvider = Provider<Future<bool> Function(String)>(
  (ref) => (number) async {
    try {
      return await launchUrl(Uri(scheme: 'tel', path: number));
    } on PlatformException {
      return false;
    }
  },
);
