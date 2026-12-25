import '../../l10n/app_localizations.dart';
import 'auth_controller.dart';

/// Why the user is not signed in, in words; null when there is nothing to say.
String? authNotice(AuthState auth, AppLocalizations l, String lang) =>
    switch (auth) {
      AuthSignedOut(reason: SignedOutReason.sessionEnded) => l.sessionEnded,
      AuthSignedOut(reason: SignedOutReason.signInFailed) => l.signInFailed,
      AuthSignedOut(reason: SignedOutReason.refused, :final error?) =>
        error.text(l, lang),
      _ => null,
    };
