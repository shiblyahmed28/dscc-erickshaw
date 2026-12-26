import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../core/widgets/field_node.dart';
import '../../../../core/models/registration_form.dart';
import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/spacing.dart';
import '../../../../core/util/bn_digits.dart';
import '../../../../core/widgets/buttons.dart';
import '../../../../core/widgets/field_error.dart';
import '../../../../core/widgets/load_error.dart';
import '../../../../core/widgets/loading_view.dart';
import '../../../../l10n/app_localizations.dart';
import '../../applications/section_card.dart';
import 'registration_controller.dart';
import 'registration_repository.dart';
import 'step_frame.dart';

/// The garage, from the server's list of licensed garages with a free place,
/// and the zone when the server does not derive it.
class GarageStep extends ConsumerWidget {
  const GarageStep({super.key, required this.form, required this.onGo});

  final RegistrationForm form;
  final ValueChanged<String> onGo;

  static const code = 'zone_garage';

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    final step = form.stepOf(code);
    final busy = ref.watch(registrationControllerProvider(form.id)).busy;

    void save({String? zone, String? garage}) =>
        ref.read(registrationControllerProvider(form.id).notifier).save(code, {
          'op_zone_id': ?zone,
          'garage': garage == null
              ? const <String, dynamic>{}
              : {'mode': 'existing', 'garage_id': garage},
        });

    final garage = form.garage;
    // what is still to be chosen is seen on the screen itself
    final unchosen = {
      if (garage == null) 'garage.mode',
      if (form.zoneId == null) 'op_zone_id',
    };
    return StepFrame(
      form: form,
      code: code,
      onGo: onGo,
      onNext: step.done ? () => onGo(StepFrame.after(form, code)) : null,
      children: [
        SectionCard(
          title: l.garageLabel,
          children: garage == null
              ? [
                  _Garages(
                    busy: busy,
                    onChosen: (id) => save(zone: form.zoneId, garage: id),
                  ),
                ]
              : [
                  Row(
                    spacing: Space.s,
                    children: [
                      const Icon(Icons.check_circle, color: AppColors.green),
                      Expanded(
                        child: Text(
                          garage.of(lang),
                          style: const TextStyle(fontWeight: FontWeight.w700),
                        ),
                      ),
                    ],
                  ),
                  OutlineButton(
                    label: l.change,
                    onPressed: busy ? null : () => save(zone: form.zoneId),
                  ),
                ],
        ),
        if (form.zoneFixed)
          SectionCard(
            title: l.zoneLabel,
            children: [Text(form.zoneName.of(lang))],
          )
        else if (garage != null)
          SectionCard(
            title: l.zoneLabel,
            children: [
              _Zones(
                chosen: form.zoneId,
                onChosen: busy
                    ? null
                    : (id) => save(zone: id, garage: form.garageId),
              ),
            ],
          ),
        StepMessages(
          errors: [
            for (final e in step.errors)
              if (!unchosen.contains(e.field)) e,
          ],
          warnings: step.warnings,
        ),
      ],
    );
  }
}

class _Garages extends ConsumerStatefulWidget {
  const _Garages({required this.busy, required this.onChosen});

  final bool busy;
  final ValueChanged<String> onChosen;

  @override
  ConsumerState<_Garages> createState() => _GaragesState();
}

class _GaragesState extends ConsumerState<_Garages> {
  String _search = '';

  /// The whole list may be long; the search finds the rest.
  static const _shown = 20;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    final found = ref.watch(garagesProvider);
    final all = found.value;
    if (all == null) {
      return found.hasError && !found.isLoading
          ? LoadError(
              error: found.error,
              onRetry: () => ref.invalidate(garagesProvider),
            )
          : const LoadingView();
    }
    if (all.isEmpty) return Text(l.garageNone);
    final search = toAsciiDigits(_search.trim()).toLowerCase();
    final rows = [
      for (final g in all)
        if (toAsciiDigits('${g.garageNo} ${g.name.bn} ${g.name.en}')
            .toLowerCase()
            .contains(search))
          g,
    ];
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        FieldNode(
          child: TextField(
            decoration: InputDecoration(
              labelText: l.garageSearch,
              prefixIcon: const Icon(Icons.search),
            ),
            onChanged: (value) => setState(() => _search = value),
          ),
        ),
        if (rows.isEmpty)
          Padding(
            padding: const EdgeInsets.only(top: Space.m),
            child: Text(l.garageNoMatch),
          ),
        for (final g in rows.take(_shown))
          ListTile(
            contentPadding: EdgeInsets.zero,
            enabled: !widget.busy,
            title: Text(g.name.of(lang)),
            subtitle: Text(
              [
                g.garageNo,
                l.garageWard(localDigits('${g.ward}', lang)),
                if (g.freePlaces != null)
                  l.garageFree(formatNumber(g.freePlaces!, lang)),
              ].join(' · '),
            ),
            trailing: const Icon(Icons.chevron_right),
            onTap: () => widget.onChosen(g.id),
          ),
      ],
    );
  }
}

class _Zones extends ConsumerWidget {
  const _Zones({required this.chosen, required this.onChosen});

  final String? chosen;
  final ValueChanged<String>? onChosen;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final lang = Localizations.localeOf(context).languageCode;
    final found = ref.watch(zonesProvider);
    final zones = found.value;
    if (zones == null) {
      return found.hasError && !found.isLoading
          ? LoadError(
              error: found.error,
              onRetry: () => ref.invalidate(zonesProvider),
            )
          : const LoadingView();
    }
    return Wrap(
      spacing: Space.s,
      children: [
        for (final zone in zones)
          ChoiceChip(
            label: Text(zone.name.of(lang)),
            selected: zone.id == chosen,
            onSelected: onChosen == null ? null : (_) => onChosen!(zone.id),
          ),
      ],
    );
  }
}
