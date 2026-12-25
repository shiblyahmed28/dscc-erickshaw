import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/api/api_error.dart';
import '../../../core/models/case_preview.dart';
import '../../../core/models/offence.dart';
import '../../../core/models/scan_result.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/theme/spacing.dart';
import '../../../core/util/bn_digits.dart';
import '../../../core/widgets/alert_banner.dart';
import '../../../core/widgets/buttons.dart';
import '../../../core/widgets/error_state.dart';
import '../../../core/widgets/loading_view.dart';
import '../../../l10n/app_localizations.dart';
import '../profile/profile_repository.dart';
import 'cases_repository.dart';
import 'file_case_controller.dart';

/// Offences, place, note and photos; then who pays and how much (mockup 15).
class FileCaseScreen extends ConsumerWidget {
  const FileCaseScreen({super.key, required this.type, required this.id});

  final ProfileType type;
  final String id;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    final options = ref.watch(caseOptionsProvider);
    return Scaffold(
      appBar: AppBar(title: Text(l.fileCase)),
      body: SafeArea(
        child: options.when(
          loading: () => const LoadingView(),
          error: (e, _) => ErrorState(
            message: e is ApiError ? e.text(l, lang) : l.errorServer,
            onRetry: () => ref.invalidate(caseOptionsProvider),
          ),
          data: (value) => _Form(target: (type, id), options: value),
        ),
      ),
    );
  }
}

class _Form extends ConsumerStatefulWidget {
  const _Form({required this.target, required this.options});

  final CaseTarget target;
  final CaseOptions options;

  @override
  ConsumerState<_Form> createState() => _FormState();
}

class _FormState extends ConsumerState<_Form> {
  late final FileCaseController _controller = ref.read(
    fileCaseProvider(widget.target).notifier,
  );

  @override
  void initState() {
    super.initState();
    // one possible division needs no choosing
    if (widget.options.divisions.length == 1) {
      Future.microtask(
        () => _controller.setDivision(widget.options.divisions.single.id),
      );
    }
  }

  Future<void> _next() async {
    FocusScope.of(context).unfocus();
    final preview = await _controller.preview();
    if (preview == null || !mounted) return;
    final confirmed = await showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      builder: (_) => ConfirmCaseSheet(preview: preview),
    );
    if (confirmed != true || !mounted) return;
    final result = await _controller.submit();
    if (result == null || !mounted) return;
    ref.invalidate(profileProvider(widget.target));
    context.pushReplacement(
      '/o/profile/${widget.target.$1.name}/${widget.target.$2}/case/done',
      extra: result,
    );
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    final state = ref.watch(fileCaseProvider(widget.target));
    final divisions = widget.options.divisions;
    // what the case is about, when we came from its profile
    final about = ref.watch(profileProvider(widget.target)).value?.title(lang);
    // the whole form is built at once, so nothing typed is lost by scrolling
    return SingleChildScrollView(
      padding: const EdgeInsets.all(Space.m),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          if (about != null)
            Text(
              about,
              style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w700),
            ),
          _Title(l.caseOffences),
          if (state.missing.contains('offence'))
            AlertBanner(message: l.caseChooseOffence, tone: AlertTone.danger),
          Card(
            child: Column(
              children: [
                for (final offence in widget.options.offences)
                  CheckboxListTile(
                    value: state.codes.contains(offence.code),
                    onChanged: state.busy
                        ? null
                        : (_) => _controller.toggle(offence.code),
                    controlAffinity: ListTileControlAffinity.leading,
                    title: Text(offence.title(lang)),
                    subtitle: Text(formatMoney(offence.fineAmount, lang)),
                  ),
              ],
            ),
          ),
          if (divisions.length != 1) ...[
            const SizedBox(height: Space.m),
            DropdownButtonFormField<String>(
              initialValue: state.divisionId,
              isExpanded: true,
              decoration: InputDecoration(
                labelText: l.caseDivision,
                errorText: state.missing.contains('division')
                    ? l.caseChooseDivision
                    : null,
              ),
              items: [
                for (final d in divisions)
                  DropdownMenuItem(value: d.id, child: Text(d.name(lang))),
              ],
              onChanged: state.busy
                  ? null
                  : (value) => _controller.setDivision(value!),
            ),
          ],
          const SizedBox(height: Space.m),
          TextFormField(
            initialValue: _controller.place,
            maxLength: 200,
            buildCounter: _counter,
            onChanged: (v) => _controller.place = v,
            decoration: InputDecoration(
              labelText: l.casePlace,
              errorText: state.missing.contains('place')
                  ? l.casePlaceRequired
                  : null,
            ),
          ),
          const SizedBox(height: Space.s),
          TextFormField(
            initialValue: _controller.note,
            maxLength: 500,
            buildCounter: _counter,
            maxLines: 3,
            onChanged: (v) => _controller.note = v,
            decoration: InputDecoration(labelText: l.caseNote),
          ),
          _Title(l.casePhotos),
          Wrap(
            spacing: Space.s,
            runSpacing: Space.s,
            children: [
              for (final (i, photo) in state.photos.indexed)
                Stack(
                  alignment: Alignment.topRight,
                  children: [
                    ClipRRect(
                      borderRadius: BorderRadius.circular(Radii.button),
                      child: Image.memory(
                        photo.bytes,
                        width: 88,
                        height: 88,
                        fit: BoxFit.cover,
                        errorBuilder: (_, _, _) => const SizedBox(
                          width: 88,
                          height: 88,
                          child: Icon(Icons.image_outlined),
                        ),
                      ),
                    ),
                    IconButton.filledTonal(
                      tooltip: l.removePhoto,
                      onPressed: state.busy
                          ? null
                          : () => _controller.removePhoto(i),
                      icon: const Icon(Icons.close),
                    ),
                  ],
                ),
              if (state.photos.length < maxCasePhotos)
                OutlinedButton.icon(
                  onPressed: state.busy ? null : _controller.addPhoto,
                  icon: const Icon(Icons.photo_camera_outlined),
                  label: Text(l.addPhoto),
                ),
            ],
          ),
          if (state.cameraFailure != null) ...[
            const SizedBox(height: Space.m),
            AlertBanner(
              message: state.cameraFailure == 'camera_access_denied'
                  ? l.caseCameraDenied
                  : l.cameraError,
              tone: AlertTone.danger,
            ),
          ],
          if (state.error != null) ...[
            const SizedBox(height: Space.m),
            AlertBanner(
              message: state.error!.text(l, lang),
              tone: AlertTone.danger,
            ),
          ],
          const SizedBox(height: Space.l),
          PrimaryButton(label: l.next, loading: state.busy, onPressed: _next),
        ],
      ),
    );
  }
}

/// "14/200" in the language's digits; Flutter's own counter knows only 0-9.
Widget _counter(
  BuildContext context, {
  required int currentLength,
  required bool isFocused,
  required int? maxLength,
}) {
  final lang = Localizations.localeOf(context).languageCode;
  return Text(
    '${formatNumber(currentLength, lang)}/${formatNumber(maxLength!, lang)}',
  );
}

class _Title extends StatelessWidget {
  const _Title(this.text);

  final String text;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.only(top: Space.m, bottom: Space.s),
    child: Text(
      text,
      style: const TextStyle(fontSize: 15, fontWeight: FontWeight.w700),
    ),
  );
}

/// Who pays and how much, as the server worked it out.
class ConfirmCaseSheet extends StatelessWidget {
  const ConfirmCaseSheet({super.key, required this.preview});

  final CasePreview preview;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    return SafeArea(
      child: SingleChildScrollView(
        padding: const EdgeInsets.all(Space.l),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(
              l.caseConfirmTitle,
              style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w700),
            ),
            const SizedBox(height: Space.m),
            Text(
              l.casePayer(
                preview.payerRole == 'DRIVER' ? l.caseDriver : l.caseOwner,
                preview.payerName(lang),
              ),
            ),
            if (preview.informedOwnerName(lang).isNotEmpty)
              Text(l.caseInformedOwner(preview.informedOwnerName(lang))),
            const SizedBox(height: Space.s),
            for (final line in preview.lines)
              Padding(
                padding: const EdgeInsets.symmetric(vertical: Space.xs),
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Expanded(
                      child: Text(
                        line.isRepeat
                            ? '${line.title(lang)} (${l.caseRepeat})'
                            : line.title(lang),
                      ),
                    ),
                    const SizedBox(width: Space.s),
                    Text(formatMoney(line.amount, lang)),
                  ],
                ),
              ),
            const Divider(),
            Text(
              l.caseTotal(formatMoney(preview.total, lang)),
              textAlign: TextAlign.end,
              style: const TextStyle(
                fontSize: 17,
                fontWeight: FontWeight.w700,
                color: AppColors.red,
              ),
            ),
            const SizedBox(height: Space.l),
            PrimaryButton(
              label: l.caseConfirm,
              onPressed: () => Navigator.of(context).pop(true),
            ),
            const SizedBox(height: Space.s),
            OutlineButton(
              label: l.goBack,
              onPressed: () => Navigator.of(context).pop(false),
            ),
          ],
        ),
      ),
    );
  }
}
