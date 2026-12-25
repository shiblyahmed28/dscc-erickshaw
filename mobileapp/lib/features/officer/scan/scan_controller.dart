import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/api/api_error.dart';
import '../../../core/models/scan_result.dart';
import '../home/dashboard_repository.dart';
import 'qr_token.dart';
import 'recent_scans.dart';
import 'scan_repository.dart';

sealed class ScanState {
  const ScanState();
}

/// The camera is looking.
class ScanReady extends ScanState {
  const ScanReady();
}

class ScanLooking extends ScanState {
  const ScanLooking();
}

class ScanFound extends ScanState {
  const ScanFound(this.result);

  final ScanResult result;
}

/// `error` is null for a code that is not one of this system's.
class ScanFailed extends ScanState {
  const ScanFailed(this.error);

  final ApiError? error;
}

class ScanController extends Notifier<ScanState> {
  @override
  ScanState build() => const ScanReady();

  /// The camera reports the same code many times: only the first one counts.
  Future<void> detect(String text) async {
    if (state is! ScanReady) return;
    final token = qrToken(text);
    if (token == null) {
      state = const ScanFailed(null);
      return;
    }
    state = const ScanLooking();
    try {
      final result = await ref.read(scanRepositoryProvider).resolve(token);
      await ref.read(recentScansProvider.notifier).add(result);
      ref.invalidate(dashboardProvider); // one scan more today
      state = ScanFound(result);
    } on ApiError catch (e) {
      state = ScanFailed(e);
    } on FormatException {
      state = const ScanFailed(ApiError(kind: ApiErrorKind.server));
    }
  }

  void reset() => state = const ScanReady();
}

final scanProvider = NotifierProvider<ScanController, ScanState>(
  ScanController.new,
);
