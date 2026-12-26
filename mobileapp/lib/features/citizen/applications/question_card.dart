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

/// A question of the office: an answer in words, with files when needed.
class QuestionCard extends ConsumerStatefulWidget {
  const QuestionCard({
    super.key,
    required this.applicationId,
    required this.question,
    required this.rules,
  });

  final String applicationId;
  final OpenQuestion question;
  final UploadRules rules;

  @override
  ConsumerState<QuestionCard> createState() => _QuestionCardState();
}

class _QuestionCardState extends ConsumerState<QuestionCard> {
  final _answer = TextEditingController();
  final _files = <String>[];
  bool _missing = false;

  late final _provider = applicationActionsProvider(widget.applicationId);
  late final _action = ApplicationActions.answering(widget.question.id);

  @override
  void dispose() {
    _answer.dispose();
    super.dispose();
  }

  Future<void> _attach(PickedDocument document) async {
    final id = await ref
        .read(_provider.notifier)
        .attach(widget.question.id, document);
    if (id != null && mounted) setState(() => _files.add(id));
  }

  Future<void> _send() async {
    final l = AppLocalizations.of(context);
    final messenger = ScaffoldMessenger.of(context);
    setState(() => _missing = _answer.text.trim().isEmpty);
    if (_missing) return;
    FocusScope.of(context).unfocus();
    final sent = await ref
        .read(_provider.notifier)
        .answer(widget.question.id, _answer.text, _files);
    if (sent) messenger.showSnackBar(SnackBar(content: Text(l.answerSent)));
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    final state = ref.watch(_provider);
    final error = state.errorOf(_action);
    return SectionCard(
      title: l.questionTitle,
      children: [
        Text(widget.question.question),
        FieldNode(
          child: TextField(
            controller: _answer,
            minLines: 2,
            maxLines: 5,
            decoration: InputDecoration(
              labelText: l.answerLabel,
              errorText: _missing ? l.answerRequired : null,
            ),
          ),
        ),
        DocumentPicker(
          rules: widget.rules,
          busy: state.busy,
          onPicked: _attach,
        ),
        if (_files.isNotEmpty)
          Text(l.filesAttached(formatNumber(_files.length, lang))),
        if (error != null)
          AlertBanner(message: error.text(l, lang), tone: AlertTone.danger),
        PrimaryButton(
          label: l.answerSend,
          loading: state.running == _action,
          onPressed: state.busy ? null : _send,
        ),
      ],
    );
  }
}
