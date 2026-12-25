import 'package:material_ui/material_ui.dart';

import '../../../core/models/mine.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/theme/spacing.dart';
import '../../../l10n/app_localizations.dart';

/// The QR as large as the screen allows, to show to an officer.
class QrScreen extends StatelessWidget {
  const QrScreen({super.key, required this.card});

  final MineCard card;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    return Scaffold(
      backgroundColor: Colors.white,
      appBar: AppBar(title: Text(card.title.of(lang))),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(Space.m),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            spacing: Space.m,
            children: [
              Semantics(
                image: true,
                label: l.qrPicture,
                child: ConstrainedBox(
                  constraints: BoxConstraints(
                    maxHeight: MediaQuery.sizeOf(context).height * 0.6,
                  ),
                  child: Image.memory(
                    card.qr!,
                    fit: BoxFit.contain,
                    // sharp squares, also when enlarged
                    filterQuality: FilterQuality.none,
                    excludeFromSemantics: true,
                  ),
                ),
              ),
              if (card.number.of(lang).isNotEmpty)
                Text(
                  card.number.of(lang),
                  textAlign: TextAlign.center,
                  style: const TextStyle(
                    fontSize: 18,
                    fontWeight: FontWeight.w700,
                  ),
                ),
              Text(l.qrShowOfficer, textAlign: TextAlign.center),
              Text(
                l.qrBrightness,
                textAlign: TextAlign.center,
                style: const TextStyle(color: AppColors.ink2),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
