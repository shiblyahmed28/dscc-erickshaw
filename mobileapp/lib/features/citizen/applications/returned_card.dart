import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/widgets/field_node.dart';
import '../../../core/models/application.dart';
import '../../../core/util/bn_digits.dart';
import '../../../core/widgets/alert_banner.dart';
import '../../../core/widgets/buttons.dart';
import '../../../core/widgets/document_picker.dart';
import '../../../l10n/app_localizations.dart';
import 'application_actions.dart';
import 'section_card.dart';

/// Sent back for correction: why, new documents, a note and "send again".
class ReturnedCard extends ConsumerStatefulWidget {
  const ReturnedCard({super.key, required this.detail});

  final ApplicationDetail detail;

  @override
  ConsumerState<ReturnedCard> createState() => _ReturnedCardState();
}

class _ReturnedCardState extends ConsumerState<ReturnedCard> {
  final _note = TextEditingController();
  late String _type = widget.detail.documentTypes.first.code;
  int _added = 0;

  late final _provider = applicationActionsProvider(widget.detail.row.id);

  @override
  void dispose() {
    _note.dispose();
    super.dispose();
  }

  Future<void> _add(PickedDocument document) async {
    final added = await ref
        .read(_provider.notifier)
        .addDocument(_type, document);
    if (added && mounted) setState(() => _added++);
  }

  Future<void> _resubmit() async {
    final l = AppLocalizations.of(context);
    final messenger = ScaffoldMessenger.of(context);
    FocusScope.of(context).unfocus();
    final sent = await ref.read(_provider.notifier).resubmit(_note.text);
    if (sent) messenger.showSnackBar(SnackBar(content: Text(l.resubmitDone)));
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    final state = ref.watch(_provider);
    final reason = widget.detail.returnReason;
    final error =
        state.errorOf(ApplicationActions.document) ??
        state.errorOf(ApplicationActions.resubmitting);
    return SectionCard(
      title: l.returnedTitle,
      children: [
        if (reason.isNotEmpty) AlertBanner(message: reason),
        Text(l.returnedHelp),
        DropdownButtonFormField<String>(
          initialValue: _type,
          isExpanded: true,
          decoration: InputDecoration(labelText: l.documentKind),
          items: [
            for (final type in widget.detail.documentTypes)
              DropdownMenuItem(
                value: type.code,
                child: Text(type.label.of(lang)),
              ),
          ],
          onChanged: state.busy
              ? null
              : (value) => setState(() => _type = value!),
        ),
        DocumentPicker(
          rules: widget.detail.upload,
          busy: state.busy,
          onPicked: _add,
        ),
        if (_added > 0) Text(l.documentsAdded(formatNumber(_added, lang))),
        FieldNode(
          child: TextField(
            controller: _note,
            minLines: 1,
            maxLines: 4,
            decoration: InputDecoration(labelText: l.resubmitNote),
          ),
        ),
        if (error != null)
          AlertBanner(message: error.text(l, lang), tone: AlertTone.danger),
        PrimaryButton(
          label: l.resubmit,
          loading: state.running == ApplicationActions.resubmitting,
          onPressed: state.busy ? null : _resubmit,
        ),
      ],
    );
  }
}
