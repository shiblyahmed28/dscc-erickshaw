import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../core/api/api_error.dart';
import '../../../../core/models/licence_form.dart';
import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/spacing.dart';
import '../../../../core/util/bn_digits.dart';
import '../../../../core/widgets/alert_banner.dart';
import '../../../../core/widgets/buttons.dart';
import '../../../../core/widgets/load_error.dart';
import '../../../../core/widgets/loading_view.dart';
import '../../../../core/widgets/wizard_scaffold.dart';
import '../../../../l10n/app_localizations.dart';
import '../../applications/document_slot_card.dart';
import '../../applications/section_card.dart';
import 'licence_controller.dart';
import 'licence_repository.dart';
import 'section_inputs.dart';

const _documents = 'documents';
const _review = 'review';

/// A driving or garage licence form: the parts the server asks for, the
/// papers, and everything once more before it is sent. It opens at the first
/// part still to do.
class LicenceFormScreen extends ConsumerStatefulWidget {
  const LicenceFormScreen({super.key, required this.id});

  final String id;

  @override
  ConsumerState<LicenceFormScreen> createState() => _LicenceFormScreenState();
}

class _LicenceFormScreenState extends ConsumerState<LicenceFormScreen> {
  String? _step;

  static List<String> _steps(LicenceForm form) => [
    for (final section in form.sections) section.code,
    _documents,
    _review,
  ];

  static String _first(LicenceForm form) {
    for (final section in form.sections) {
      if (!section.done) return section.code;
    }
    return form.documents.any((d) => d.missing) ? _documents : _review;
  }

  void _go(String step) => setState(() => _step = step);

  /// The parts may have changed with the save, so the way on is asked anew.
  void _after(String step) {
    final form = ref.read(licenceFormProvider(widget.id)).value;
    if (form == null) return;
    final steps = _steps(form);
    _go(steps[steps.indexOf(step) + 1]);
  }

  @override
  Widget build(BuildContext context) {
    final lang = Localizations.localeOf(context).languageCode;
    final provider = licenceFormProvider(widget.id);
    ref.listen(provider, (_, next) {
      final error = next.error;
      // nothing left to fill: its page shows how it stands
      if (error is ApiError && error.status == 404 && !next.isLoading) {
        context.pushReplacement('/c/applications/${widget.id}');
      }
    });
    final found = ref.watch(provider);
    final form = found.value;
    if (form == null || form.billId != null || form.problem != null) {
      return Scaffold(
        appBar: AppBar(title: Text(form?.service.of(lang) ?? '')),
        body: SafeArea(
          child: ListView(
            padding: const EdgeInsets.all(Space.m),
            children: [
              if (form?.problem != null)
                AlertBanner(
                  message: form!.problem!.of(lang),
                  tone: AlertTone.danger,
                )
              else if (form != null)
                _Fee(form: form)
              else if (found.hasError && !found.isLoading)
                LoadError(
                  error: found.error,
                  onRetry: () => ref.invalidate(provider),
                )
              else
                const LoadingView(),
            ],
          ),
        ),
      );
    }
    final steps = _steps(form);
    var step = _step ??= _first(form);
    if (!steps.contains(step)) step = _step = steps.first;
    return switch (step) {
      _documents => _DocumentsStep(form: form, onGo: _go),
      _review => _ReviewStep(form: form, onGo: _go),
      _ => _SectionStep(
        key: ValueKey(step),
        form: form,
        section: form.sections.firstWhere((s) => s.code == step),
        onGo: _go,
        onSaved: () => _after(step),
      ),
    };
  }
}

class _Fee extends ConsumerWidget {
  const _Fee({required this.form});

  final LicenceForm form;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    return SectionCard(
      title: l.formFeeTitle,
      children: [
        Text(l.formFeeHint),
        PrimaryButton(
          label: l.goToPayment,
          onPressed: () async {
            await context.push('/c/bills/${form.billId}');
            ref.invalidate(licenceFormProvider(form.id));
          },
        ),
      ],
    );
  }
}

class _Frame extends ConsumerWidget {
  const _Frame({
    required this.form,
    required this.step,
    required this.name,
    required this.onGo,
    required this.onNext,
    required this.children,
    this.nextLabel,
  });

  final LicenceForm form;
  final String step;
  final String name;
  final ValueChanged<String> onGo;
  final VoidCallback? onNext;
  final List<Widget> children;
  final String? nextLabel;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    final state = ref.watch(licenceControllerProvider(form.id));
    final steps = _LicenceFormScreenState._steps(form);
    final index = steps.indexOf(step);
    return WizardScaffold(
      title: form.service.of(lang),
      step: index + 1,
      total: steps.length,
      stepName: name,
      nextLabel: nextLabel ?? l.next,
      busy: state.busy,
      onNext: onNext,
      onBack: index == 0 ? null : () => onGo(steps[index - 1]),
      children: [
        ...children,
        if (state.error != null)
          AlertBanner(
            message: state.error!.text(l, lang),
            tone: AlertTone.danger,
          ),
      ],
    );
  }
}

class _SectionStep extends ConsumerStatefulWidget {
  const _SectionStep({
    super.key,
    required this.form,
    required this.section,
    required this.onGo,
    required this.onSaved,
  });

  final LicenceForm form;
  final FormSection section;
  final ValueChanged<String> onGo;
  final VoidCallback onSaved;

  @override
  ConsumerState<_SectionStep> createState() => _SectionStepState();
}

class _SectionStepState extends ConsumerState<_SectionStep> {
  late final _values = SectionValues(widget.section);

  /// The fields the server named (`premises.lat`), until they are changed.
  Set<String> _refused = {};
  bool _tried = false;

  Future<void> _next() async {
    FocusScope.of(context).unfocus();
    setState(() {
      _tried = true;
      _refused = {};
    });
    final provider = licenceControllerProvider(widget.form.id);
    // what is typed is kept, also when something is still missing
    final saved = await ref
        .read(provider.notifier)
        .save(widget.section.code, _values.toJson());
    if (!mounted) return;
    if (!saved) {
      final named = ref.read(provider).error?.data['fields'];
      setState(() {
        _refused = {
          if (named is List)
            for (final path in named)
              switch ('$path'.split('.').last) {
                'lat' || 'lon' => InputKind.location.name,
                final field => field,
              },
        };
      });
      return;
    }
    final now = ref.read(licenceFormProvider(widget.form.id)).value;
    final done = now?.sections.any(
      (s) => s.code == widget.section.code && s.done,
    );
    if (done ?? false) widget.onSaved();
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    final help = widget.section.help.of(lang);
    final missing = _tried
        ? {for (final input in _values.missing) input.code}
        : const <String>{};
    return _Frame(
      form: widget.form,
      step: widget.section.code,
      name: widget.section.name.of(lang),
      onGo: widget.onGo,
      onNext: _next,
      children: [
        if (help.isNotEmpty)
          Text(help, style: const TextStyle(color: AppColors.ink2)),
        for (final input in widget.section.inputs)
          if (_values.wanted(input))
            InputField(
              key: ValueKey(input.code),
              input: input,
              value: _values[input.code],
              error: _refused.contains(input.code)
                  ? l.checkThisField
                  : missing.contains(input.code)
                  ? l.fillThisField
                  : null,
              onChanged: (value) => setState(() {
                _values[input.code] = value;
                _refused = {..._refused}..remove(input.code);
              }),
            ),
      ],
    );
  }
}

class _DocumentsStep extends ConsumerWidget {
  const _DocumentsStep({required this.form, required this.onGo});

  final LicenceForm form;
  final ValueChanged<String> onGo;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final state = ref.watch(licenceControllerProvider(form.id));
    return _Frame(
      form: form,
      step: _documents,
      name: l.documentsTitle,
      onGo: onGo,
      onNext: form.documents.any((d) => d.missing) ? null : () => onGo(_review),
      children: [
        Text(l.documentsHint, style: const TextStyle(color: AppColors.ink2)),
        for (final document in form.documents)
          DocumentSlotCard(
            slot: document.slot,
            rules: form.upload,
            note: document.remarks,
            busy: state.busy,
            sending:
                state.running == LicenceController.uploading(document.slot.key),
            onAdd: (file) => ref
                .read(licenceControllerProvider(form.id).notifier)
                .upload(document.slot.key, file),
          ),
      ],
    );
  }
}

class _ReviewStep extends ConsumerWidget {
  const _ReviewStep({required this.form, required this.onGo});

  final LicenceForm form;
  final ValueChanged<String> onGo;

  String _shown(FormInput input, AppLocalizations l, String lang) {
    final value = input.value;
    return switch (value) {
      true => l.yes,
      false => l.no,
      PlacePoint(:final ward) => ward.of(lang).isEmpty ? '✓' : ward.of(lang),
      final String code when input.kind == InputKind.choice =>
        input.options
            .where((o) => o.code == code)
            .map((o) => o.label.of(lang))
            .join(),
      final String text => switch (input.kind) {
        InputKind.number ||
        InputKind.decimal ||
        InputKind.tel => localDigits(text, lang),
        _ => text,
      },
      _ => '',
    };
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    final open = [
      for (final section in form.sections)
        if (!section.done) section.name.of(lang),
      if (form.documents.any((d) => d.missing)) l.documentsTitle,
    ];
    return _Frame(
      form: form,
      step: _review,
      name: l.reviewTitle,
      onGo: onGo,
      nextLabel: l.submitApplication,
      onNext: !form.canSubmit
          ? null
          : () async {
              final router = GoRouter.of(context);
              final sent = await ref
                  .read(licenceControllerProvider(form.id).notifier)
                  .submit();
              if (sent) router.pushReplacement('/c/apply/${form.id}/done');
            },
      children: [
        if (open.isNotEmpty)
          AlertBanner(message: l.finishStepsFirst(open.join(', '))),
        for (final section in form.sections)
          SectionCard(
            title: section.name.of(lang),
            children: [
              for (final input in section.inputs)
                if (_shown(input, l, lang) case final text when text.isNotEmpty)
                  Text('${input.label.of(lang)}: $text'),
              OutlineButton(
                label: l.change,
                onPressed: () => onGo(section.code),
              ),
            ],
          ),
        SectionCard(
          title: l.documentsTitle,
          children: [
            for (final document in form.documents)
              if (document.slot.fileIds.isNotEmpty)
                Text('✓ ${document.slot.name.of(lang)}'),
            OutlineButton(label: l.change, onPressed: () => onGo(_documents)),
          ],
        ),
      ],
    );
  }
}
