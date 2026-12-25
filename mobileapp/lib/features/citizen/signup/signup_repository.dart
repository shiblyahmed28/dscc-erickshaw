import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/api/api_client.dart';
import '../../../core/api/signed_in_client.dart';
import '../../../core/models/code_rules.dart';

/// Where the code goes; the names are the server's.
enum CodeChannel {
  sms('SMS'),
  email('EMAIL');

  const CodeChannel(this.code);

  final String code;
}

/// The public sign-up, the same one the web portal uses.
class SignUpRepository {
  const SignUpRepository(this._client);

  final ApiClient _client;

  static const _code = 'public/citizen/code/';

  Future<CodeRules> rules() async =>
      CodeRules.fromJson((await _client.get(_code) as Map).cast());

  /// The address the code went to, as the server names it. The answer is the
  /// same whether or not the contact has an account.
  Future<String> sendCode({
    required String contact,
    required CodeChannel channel,
    required String lang,
  }) async {
    final body = await _client.post(
      _code,
      body: {
        'contact': contact,
        'purpose': 'SIGNUP',
        'channel': channel.code,
        'lang': lang,
      },
    );
    return (body as Map)['contact_hint'] as String;
  }

  Future<void> signUp({
    required String contact,
    required CodeChannel channel,
    required String code,
    required String password,
    required String nameBn,
    required String nameEn,
  }) => _client.post(
    'public/citizen/signup/',
    body: {
      'contact': contact,
      'channel': channel.code,
      'code': code,
      'password': password,
      'full_name_bn': nameBn,
      'full_name_en': nameEn,
    },
  );
}

final signUpRepositoryProvider = Provider<SignUpRepository>(
  (ref) => SignUpRepository(ref.watch(apiClientProvider)),
);

final codeRulesProvider = FutureProvider.autoDispose<CodeRules>(
  (ref) => ref.watch(signUpRepositoryProvider).rules(),
);
