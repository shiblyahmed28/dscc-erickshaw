import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/files/pdf_download.dart';
import '../../../core/models/payments.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/theme/spacing.dart';
import '../../../core/util/bn_digits.dart';
import '../../../core/widgets/buttons.dart';
import '../../../core/widgets/empty_state.dart';
import '../../../core/widgets/load_error.dart';
import '../../../core/widgets/loading_view.dart';
import '../../../core/widgets/status_chip.dart';
import '../../../l10n/app_localizations.dart';
import '../applications/section_card.dart';
import 'payments_repository.dart';

/// What the citizen owes, what they paid, and their fines.
class PaymentsScreen extends ConsumerWidget {
  const PaymentsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final found = ref.watch(myPaymentsProvider);
    final all = found.value;
    return DefaultTabController(
      length: 3,
      child: Scaffold(
        appBar: AppBar(
          title: Text(l.navPayments),
          bottom: TabBar(
            tabs: [
              Tab(text: l.paymentsDue),
              Tab(text: l.paymentsPaid),
              Tab(text: l.paymentsFines),
            ],
          ),
        ),
        body: TabBarView(
          children: [
            _TabList(
              found: found,
              empty: l.nothingDue,
              children: [
                if (all != null && all.due.isNotEmpty) _Total(all.totalDue),
                for (final bill in all?.due ?? const <Bill>[]) _BillCard(bill),
              ],
            ),
            _TabList(
              found: found,
              empty: l.nothingPaid,
              children: [
                for (final payment in all?.paid ?? const <Payment>[])
                  _PaymentCard(payment),
              ],
            ),
            _TabList(
              found: found,
              empty: l.noFines,
              children: [
                for (final fine in all?.fines ?? const <Fine>[])
                  _FineCard(fine),
              ],
            ),
          ],
        ),
      ),
    );
  }
}

class _TabList extends ConsumerWidget {
  const _TabList({
    required this.found,
    required this.empty,
    required this.children,
  });

  final AsyncValue<MyPayments> found;
  final String empty;
  final List<Widget> children;

  @override
  Widget build(BuildContext context, WidgetRef ref) => RefreshIndicator(
    onRefresh: () =>
        refreshOrSay(context, ref.refresh(myPaymentsProvider.future)),
    child: ListView(
      padding: const EdgeInsets.all(Space.m),
      physics: const AlwaysScrollableScrollPhysics(),
      children: [
        if (found.hasValue)
          if (children.isEmpty)
            EmptyState(message: empty, icon: Icons.payments_outlined)
          else
            ...children
        else if (found.hasError && !found.isLoading)
          LoadError(
            error: found.error,
            onRetry: () => ref.invalidate(myPaymentsProvider),
          )
        else
          const LoadingView(),
      ],
    ),
  );
}

class _Total extends StatelessWidget {
  const _Total(this.amount);

  final String amount;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    return Padding(
      padding: const EdgeInsets.only(bottom: Space.s),
      child: Text(
        l.totalDue(formatMoney(amount, lang)),
        style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w700),
      ),
    );
  }
}

/// The amount of a card, large, at its foot.
class _Amount extends StatelessWidget {
  const _Amount(this.amount);

  final String amount;

  @override
  Widget build(BuildContext context) => Text(
    formatMoney(amount, Localizations.localeOf(context).languageCode),
    style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w700),
  );
}

class _Small extends StatelessWidget {
  const _Small(this.parts);

  final List<String> parts;

  @override
  Widget build(BuildContext context) => Text(
    parts.where((part) => part.isNotEmpty).join(' · '),
    style: const TextStyle(fontSize: 12, color: AppColors.ink2),
  );
}

/// When to pay by, why not now, and the button.
class _PayPart extends StatelessWidget {
  const _PayPart(this.bill);

  final Bill bill;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    final date = formatDate(bill.dueDate, lang);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      spacing: Space.s,
      children: [
        if (bill.canPay)
          Text(
            bill.isOverdue ? l.wasDue(date) : l.payBy(date),
            style: TextStyle(
              color: bill.isOverdue ? AppColors.red : AppColors.ink2,
            ),
          ),
        if (bill.note.of(lang).isNotEmpty) Text(bill.note.of(lang)),
        if (bill.canPay)
          PrimaryButton(
            label: l.pay,
            onPressed: () => context.push('/c/bills/${bill.id}'),
          ),
      ],
    );
  }
}

class _BillCard extends StatelessWidget {
  const _BillCard(this.bill);

  final Bill bill;

  @override
  Widget build(BuildContext context) => SectionCard(
    title: bill.title.of(Localizations.localeOf(context).languageCode),
    children: [
      _Small([bill.reference, bill.invoiceNo]),
      _Amount(bill.amount),
      _PayPart(bill),
    ],
  );
}

class _PaymentCard extends ConsumerWidget {
  const _PaymentCard(this.payment);

  final Payment payment;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final lang = Localizations.localeOf(context).languageCode;
    return SectionCard(
      title: payment.title.of(lang),
      children: [
        _Small([payment.paymentNo, payment.invoiceNo]),
        _Amount(payment.amount),
        _Small([formatDateTime(payment.at, lang), payment.channel.of(lang)]),
        Align(
          alignment: Alignment.centerLeft,
          child: StatusChip(
            label: payment.status.of(lang),
            colour: payment.colour,
          ),
        ),
        if (payment.hasReceipt) ReceiptButton(paymentNo: payment.paymentNo),
      ],
    );
  }
}

class _FineCard extends StatelessWidget {
  const _FineCard(this.fine);

  final Fine fine;

  @override
  Widget build(BuildContext context) {
    final lang = Localizations.localeOf(context).languageCode;
    final bill = fine.bill;
    return SectionCard(
      title: fine.offence.of(lang),
      children: [
        _Small([fine.caseNo, fine.about.of(lang)]),
        _Small([fine.place, formatDateTime(fine.at, lang)]),
        _Amount(fine.amount),
        Align(
          alignment: Alignment.centerLeft,
          child: StatusChip(label: fine.status.of(lang), colour: fine.colour),
        ),
        if (fine.note.of(lang).isNotEmpty) Text(fine.note.of(lang)),
        if (bill != null) _PayPart(bill),
        if (fine.receiptOf.isNotEmpty) ReceiptButton(paymentNo: fine.receiptOf),
      ],
    );
  }
}

/// Downloads the receipt and opens it.
class ReceiptButton extends ConsumerStatefulWidget {
  const ReceiptButton({super.key, required this.paymentNo});

  final String paymentNo;

  @override
  ConsumerState<ReceiptButton> createState() => _ReceiptButtonState();
}

class _ReceiptButtonState extends ConsumerState<ReceiptButton> {
  bool _loading = false;

  Future<void> _open() async {
    final no = widget.paymentNo;
    setState(() => _loading = true);
    await downloadAndOpen(
      context,
      ref,
      'citizen/my-payments/$no/receipt/',
      'receipt-$no',
    );
    if (mounted) setState(() => _loading = false);
  }

  @override
  Widget build(BuildContext context) => OutlineButton(
    label: AppLocalizations.of(context).receipt,
    icon: Icons.receipt_long_outlined,
    loading: _loading,
    onPressed: _open,
  );
}
