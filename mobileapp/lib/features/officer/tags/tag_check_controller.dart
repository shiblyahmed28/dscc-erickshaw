import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/api/api_client.dart';
import '../../../core/api/api_error.dart';
import '../../../core/api/signed_in_client.dart';
import '../../../core/config/app_config.dart';
import '../../../core/models/tag_check.dart';
import '../../../core/nfc/tag_reader.dart';

class TagCheckRepository {
  const TagCheckRepository(this._client);

  final ApiClient _client;

  static TagCheck _read(Object? body) =>
      TagCheck.fromJson((body as Map).cast<String, dynamic>());

  Future<TagCheck> fetch(String vehicle) async =>
      _read(await _client.get('mobile/vehicles/$vehicle/tags/'));

  /// The address goes in the body: it carries the chip's one-time message.
  Future<TagCheck> send(String vehicle, String step, String url) async => _read(
    await _client.post(
      'mobile/vehicles/$vehicle/tags/',
      body: {'step': step, 'url': url},
    ),
  );

  Future<String> simulate(String vehicle, String step, String tap) async {
    final body = await _client.post(
      'mobile/vehicles/$vehicle/tags/simulate/',
      body: {'step': step, 'tap': tap},
    );
    return (body as Map)['url'] as String;
  }
}

final tagCheckRepositoryProvider = Provider<TagCheckRepository>(
  (ref) => TagCheckRepository(ref.watch(apiClientProvider)),
);

/// The simulator belongs to the `local` app, whatever a server answers.
final simulatorAllowedProvider = Provider<bool>(
  (ref) => ref.watch(flavorProvider) == 'local',
);

enum TapProblem { nfcOff, nfcNone, notOurs }

class TagCheckState {
  const TagCheckState({
    required this.check,
    this.waitingFor,
    this.sending = false,
    this.problem,
    this.error,
  });

  final TagCheck check;

  /// The step whose tap the phone is waiting for.
  final String? waitingFor;
  final bool sending;
  final TapProblem? problem;
  final ApiError? error;
}

class TagCheckController extends AsyncNotifier<TagCheckState> {
  TagCheckController(this.vehicle);

  final String vehicle;

  TagCheckRepository get _repository => ref.read(tagCheckRepositoryProvider);

  @override
  Future<TagCheckState> build() async {
    final reader = ref.watch(tagReaderProvider);
    ref.onDispose(reader.stop);
    final check = await ref.watch(tagCheckRepositoryProvider).fetch(vehicle);
    return TagCheckState(check: check);
  }

  Future<void> tap(String step) async {
    final check = state.requireValue.check;
    final reader = ref.read(tagReaderProvider);
    final nfc = await reader.state();
    if (!ref.mounted) return;
    if (nfc != NfcState.ready) {
      state = AsyncData(
        TagCheckState(
          check: check,
          problem: nfc == NfcState.off ? TapProblem.nfcOff : TapProblem.nfcNone,
        ),
      );
      return;
    }
    state = AsyncData(TagCheckState(check: check, waitingFor: step));
    final url = await reader.next();
    if (url == null || !ref.mounted) return;
    await reader.stop();
    if (!ref.mounted) return;
    if (url.isEmpty) {
      state = AsyncData(
        TagCheckState(check: check, problem: TapProblem.notOurs),
      );
      return;
    }
    await _judge(step, () async => url);
  }

  Future<void> cancel() async {
    await ref.read(tagReaderProvider).stop();
    if (!ref.mounted) return;
    state = AsyncData(TagCheckState(check: state.requireValue.check));
  }

  Future<void> simulate(String step, String tap) async {
    if (!ref.read(simulatorAllowedProvider)) return;
    await _judge(step, () => _repository.simulate(vehicle, step, tap));
  }

  Future<void> _judge(String step, Future<String> Function() url) async {
    final check = state.requireValue.check;
    state = AsyncData(TagCheckState(check: check, sending: true));
    try {
      final answer = await _repository.send(vehicle, step, await url());
      if (ref.mounted) state = AsyncData(TagCheckState(check: answer));
    } on ApiError catch (e) {
      if (ref.mounted) {
        state = AsyncData(TagCheckState(check: check, error: e));
      }
    }
  }
}

final tagCheckProvider = AsyncNotifierProvider.autoDispose
    .family<TagCheckController, TagCheckState, String>(TagCheckController.new);
