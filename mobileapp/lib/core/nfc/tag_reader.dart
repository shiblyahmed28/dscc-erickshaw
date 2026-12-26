import 'dart:async';

import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:nfc_manager/ndef_record.dart';
import 'package:nfc_manager/nfc_manager.dart';
import 'package:nfc_manager/nfc_manager_android.dart';

import 'ndef_uri.dart';

enum NfcState { ready, off, none }

/// Reads the address a plate or a chassis chip shows on a tap. The server
/// judges it; the app never does.
class TagReader {
  static const _settings = MethodChannel('bd.gov.dscc.erickshaw/nfc');

  Future<NfcState> state() async {
    try {
      return switch (await NfcManager.instance.checkAvailability()) {
        NfcAvailability.enabled => NfcState.ready,
        NfcAvailability.disabled => NfcState.off,
        NfcAvailability.unsupported => NfcState.none,
      };
    } on PlatformException {
      return NfcState.none;
    }
  }

  /// The next tap. Empty when the tag holds no address (a bank card, a blank
  /// tag); null when [stop] ended the wait.
  Future<String?> next() async {
    await stop();
    final wait = _wait = Completer<String?>();
    await NfcManager.instance.startSession(
      pollingOptions: {NfcPollingOption.iso14443},
      onDiscovered: (tag) {
        // read once: every reading counts as one more tap of the chip
        final records = NdefAndroid.from(tag)?.cachedNdefMessage?.records;
        if (!wait.isCompleted) {
          wait.complete(
            [
                  for (final r in records ?? const <NdefRecord>[])
                    ?ndefUri(
                      wellKnown: r.typeNameFormat == TypeNameFormat.wellKnown,
                      type: r.type,
                      payload: r.payload,
                    ),
                ].firstOrNull ??
                '',
          );
        }
      },
    );
    return wait.future;
  }

  Future<void> stop() async {
    final wait = _wait;
    if (wait == null) return;
    _wait = null;
    if (!wait.isCompleted) wait.complete(null);
    await NfcManager.instance.stopSession();
  }

  Completer<String?>? _wait;

  Future<void> openSettings() => _settings.invokeMethod<void>('openSettings');
}

final tagReaderProvider = Provider<TagReader>((ref) => TagReader());
