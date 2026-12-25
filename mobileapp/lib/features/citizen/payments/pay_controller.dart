import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/api/api_error.dart';
import '../../../core/models/payments.dart';
import '../../../core/util/open_url.dart';
import '../../../core/util/random_key.dart';
import '../applications/applications_repository.dart';
import '../home/home_repository.dart';
import 'payments_repository.dart';

/// Where paying one bill stands.
sealed class PayState {
  const PayState();
}

/// Choosing how to pay; [error] is why the last try was refused.
class PayIdle extends PayState {
  const PayIdle({this.error, this.pageFailed = false});

  final ApiError? error;

  /// The provider's page did not open.
  final bool pageFailed;
}

class PayStarting extends PayState {
  const PayStarting();
}

/// The provider's page is open, or its answer has not come yet.
class PayWaiting extends PayState {
  const PayWaiting(this.paymentNo);

  final String paymentNo;
}

/// Paid, failed, cancelled: [payment] says which.
class PayDone extends PayState {
  const PayDone(this.payment);

  final Payment payment;
}

/// How long between two questions about an open payment.
const askEvery = Duration(seconds: 4);

/// Pays one bill: starts it, opens the provider's page and asks the server
/// until it knows the result. The app never decides that something is paid.
class PayController extends Notifier<PayState> {
  PayController(this.billId);

  final String billId;
  Timer? _timer;
  bool _asking = false;

  /// Kept until the server answers, so that a repeated tap cannot pay twice.
  String? _key;
  String? _way;

  @override
  PayState build() {
    ref.onDispose(() => _timer?.cancel());
    return const PayIdle();
  }

  Future<void> pay(String way) async {
    if (state is PayStarting || state is PayWaiting) return;
    if (_way != way) _key = null;
    _way = way;
    state = const PayStarting();
    final open = ref.read(openUrlProvider);
    final StartedPayment started;
    try {
      started = await ref
          .read(paymentsRepositoryProvider)
          .start(billId, way, _key ??= newRequestKey());
    } on ApiError catch (e) {
      if (!ref.mounted) return;
      // no answer at all: the same key asks about the same payment again
      if (e.status != null) _key = null;
      ref.invalidate(billProvider(billId)); // it may be paid already
      state = PayIdle(error: e);
      return;
    }
    if (!ref.mounted) return;
    _key = null;
    if (!await open(started.url)) {
      if (ref.mounted) state = const PayIdle(pageFailed: true);
      return;
    }
    if (!ref.mounted) return;
    state = PayWaiting(started.paymentNo);
    _timer = Timer.periodic(askEvery, (_) => ask());
  }

  /// Asks how the open payment stands.
  Future<void> ask() async {
    final waiting = state;
    if (waiting is! PayWaiting || _asking) return;
    _asking = true;
    try {
      final payment = await ref
          .read(paymentsRepositoryProvider)
          .payment(waiting.paymentNo);
      if (!ref.mounted || payment.isOpen) return;
      _timer?.cancel();
      state = PayDone(payment);
      ref.invalidate(myPaymentsProvider);
      ref.invalidate(billProvider(billId));
      ref.invalidate(citizenHomeProvider);
      ref.invalidate(myApplicationsProvider);
      ref.invalidate(applicationDetailProvider);
    } on ApiError {
      // no network for a moment: the next question may get through
    } finally {
      _asking = false;
    }
  }

  /// Back to choosing, after a failure or when the page was closed early.
  void again() {
    _timer?.cancel();
    state = const PayIdle();
  }
}

final payControllerProvider = NotifierProvider.autoDispose
    .family<PayController, PayState, String>(PayController.new);
