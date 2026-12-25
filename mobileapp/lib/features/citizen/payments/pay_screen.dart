import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/files/pdf_download.dart';
import '../../../core/models/payments.dart';
import '../../../core/router/citizen_links.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/theme/spacing.dart';
import '../../../core/util/bn_digits.dart';
import '../../../core/widgets/alert_banner.dart';
import '../../../core/widgets/buttons.dart';
import '../../../core/widgets/load_error.dart';
import '../../../core/widgets/loading_view.dart';
import '../../../l10n/app_localizations.dart';
import '../applications/section_card.dart';
import 'pay_controller.dart';
import 'payments_repository.dart';
import 'payments_screen.dart';

/// Mockup 6: the amount, how it is made up, and the ways to pay.
class PayScreen extends ConsumerStatefulWidget {
  const PayScreen({super.key, required this.billId});

  final String billId;

  @override
  ConsumerState<PayScreen> createState() => _PayScreenState();
}

class _PayScreenState extends ConsumerState<PayScreen> {
  late final _provider = payControllerProvider(widget.billId);

  /// Back from the provider's page: ask at once.
  late final _lifecycle = AppLifecycleListener(
    onResume: () => ref.read(_provider.notifier).ask(),
  );

  @override
  void initState() {
    super.initState();
    _lifecycle; // starts listening
  }

  @override
  void dispose() {
    _lifecycle.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final provider = billProvider(widget.billId);
    final found = ref.watch(provider);
    final detail = found.value;
    final state = ref.watch(_provider);
    return Scaffold(
      appBar: AppBar(title: Text(l.payTitle)),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.all(Space.m),
          children: [
            if (state is PayDone)
              _Result(
                payment: state.payment,
                onAgain: ref.read(_provider.notifier).again,
              )
            else if (state is PayWaiting)
              _Waiting(
                paymentNo: state.paymentNo,
                onAgain: ref.read(_provider.notifier).again,
              )
            else if (detail != null)
              _Choose(detail: detail, state: state)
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
}

class _Choose extends ConsumerStatefulWidget {
  const _Choose({required this.detail, required this.state});

  final BillDetail detail;
  final PayState state;

  @override
  ConsumerState<_Choose> createState() => _ChooseState();
}

class _ChooseState extends ConsumerState<_Choose> {
  PayWay? _way;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    final BillDetail(:bill, :payee, :lines, :ways, :bankSlip) = widget.detail;
    final state = widget.state;
    final way = _way;
    final note = bill.note.of(lang);
    final amount = formatMoney(bill.amount, lang);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      spacing: Space.m,
      children: [
        SectionCard(
          title: bill.title.of(lang),
          children: [
            Text(
              amount,
              style: const TextStyle(fontSize: 28, fontWeight: FontWeight.w700),
            ),
            for (final line in lines)
              Row(
                spacing: Space.m,
                children: [
                  Expanded(child: Text(line.label.of(lang))),
                  Text(formatMoney(line.amount, lang)),
                ],
              ),
            Text(
              [
                if (bill.reference.isNotEmpty) bill.reference,
                bill.invoiceNo,
                l.paidTo(payee.of(lang)),
              ].join(' · '),
              style: const TextStyle(fontSize: 12, color: AppColors.ink2),
            ),
            OutlineButton(
              label: l.invoicePdf,
              icon: Icons.picture_as_pdf_outlined,
              onPressed: () => downloadAndOpen(
                context,
                ref,
                'citizen/my-payments/bills/${bill.id}/pdf/',
                bill.invoiceNo,
              ),
            ),
          ],
        ),
        if (note.isNotEmpty) AlertBanner(message: note),
        if (ways.isNotEmpty) ...[
          Text(l.howToPay, style: const TextStyle(fontWeight: FontWeight.w700)),
          Wrap(
            spacing: Space.s,
            children: [
              for (final option in ways)
                ChoiceChip(
                  label: Text(option.name.of(lang)),
                  selected: option.code == way?.code,
                  onSelected: state is PayStarting
                      ? null
                      : (_) => setState(() => _way = option),
                ),
            ],
          ),
          if (way != null && !way.online) Text(way.how.of(lang)),
          if (state is PayIdle && state.error != null)
            AlertBanner(
              message: state.error!.text(l, lang),
              tone: AlertTone.danger,
            ),
          if (state is PayIdle && state.pageFailed)
            AlertBanner(message: l.cannotOpenPage, tone: AlertTone.danger),
          if (way == null || way.online)
            PrimaryButton(
              label: l.payAmount(amount),
              loading: state is PayStarting,
              onPressed: way == null
                  ? null
                  : () => ref
                        .read(payControllerProvider(bill.id).notifier)
                        .pay(way.code),
            ),
        ],
        if (bankSlip.isNotEmpty)
          OutlineButton(
            label: l.bankSlip,
            icon: Icons.account_balance_outlined,
            onPressed: () => openPortalPage(context, ref, bankSlip),
          ),
      ],
    );
  }
}

class _Waiting extends StatelessWidget {
  const _Waiting({required this.paymentNo, required this.onAgain});

  final String paymentNo;
  final VoidCallback onAgain;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      spacing: Space.m,
      children: [
        const LoadingView(),
        Text(
          l.payWaiting,
          textAlign: TextAlign.center,
          style: const TextStyle(fontWeight: FontWeight.w700),
        ),
        Text(l.payWaitingHelp, textAlign: TextAlign.center),
        Text(paymentNo, textAlign: TextAlign.center),
        OutlineButton(label: l.payOtherWay, onPressed: onAgain),
      ],
    );
  }
}

class _Result extends StatelessWidget {
  const _Result({required this.payment, required this.onAgain});

  final Payment payment;
  final VoidCallback onAgain;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      spacing: Space.m,
      children: [
        Icon(
          payment.isPaid ? Icons.check_circle : Icons.cancel,
          size: 64,
          color: payment.isPaid ? AppColors.green : AppColors.red,
        ),
        Text(
          payment.outcome.of(lang),
          textAlign: TextAlign.center,
          style: const TextStyle(fontSize: 20, fontWeight: FontWeight.w700),
        ),
        Text(payment.text.of(lang), textAlign: TextAlign.center),
        Text(
          '${payment.paymentNo} · ${formatMoney(payment.amount, lang)}',
          textAlign: TextAlign.center,
        ),
        if (payment.hasReceipt) ReceiptButton(paymentNo: payment.paymentNo),
        if (payment.isPaid)
          PrimaryButton(
            label: l.seeNextStep,
            onPressed: () => context.go('/c/home'),
          )
        else
          PrimaryButton(label: l.payAgain, onPressed: onAgain),
      ],
    );
  }
}
