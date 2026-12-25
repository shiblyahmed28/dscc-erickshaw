import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/api/api_client.dart';
import '../../../core/api/signed_in_client.dart';
import '../../../core/models/payments.dart';

class PaymentsRepository {
  const PaymentsRepository(this._client);

  final ApiClient _client;

  Future<MyPayments> all() async =>
      MyPayments.fromJson(await _read('citizen/my-payments/'));

  Future<BillDetail> bill(String id) async =>
      BillDetail.fromJson(await _read('citizen/my-payments/bills/$id/'));

  Future<Payment> payment(String no) async =>
      Payment.fromJson(await _read('citizen/my-payments/$no/'));

  Future<StartedPayment> start(String billId, String way, String key) async =>
      StartedPayment.fromJson(
        (await _client.post(
          'citizen/invoices/$billId/pay/',
          body: {'channel': way, 'from_app': true},
          options: Options(headers: {'Idempotency-Key': key}),
        ) as Map).cast(),
      );

  Future<Map<String, dynamic>> _read(String path) async =>
      (await _client.get(path) as Map).cast();
}

final paymentsRepositoryProvider = Provider<PaymentsRepository>(
  (ref) => PaymentsRepository(ref.watch(apiClientProvider)),
);

final myPaymentsProvider = FutureProvider.autoDispose<MyPayments>(
  (ref) => ref.watch(paymentsRepositoryProvider).all(),
);

final billProvider = FutureProvider.autoDispose.family<BillDetail, String>(
  (ref, id) => ref.watch(paymentsRepositoryProvider).bill(id),
);
