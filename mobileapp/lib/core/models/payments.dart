import 'bilingual.dart';

/// Something to pay. Amounts are the server's words; the app never adds up.
class Bill {
  const Bill({
    required this.id,
    required this.invoiceNo,
    required this.title,
    required this.reference,
    required this.amount,
    required this.dueDate,
    required this.isOverdue,
    required this.canPay,
    required this.note,
  });

  final String id;
  final String invoiceNo;
  final Words title;

  /// The application or case it belongs to.
  final String reference;
  final String amount;
  final String dueDate;
  final bool isOverdue;
  final bool canPay;
  final Words note;

  factory Bill.fromJson(Map<String, dynamic> json) => Bill(
    id: json['id'] as String,
    invoiceNo: json['invoice_no'] as String,
    title: Words.fromJson(json, 'title'),
    reference: textOf(json, 'reference'),
    amount: json['amount'] as String,
    dueDate: json['due_date'] as String,
    isOverdue: json['is_overdue'] as bool,
    canPay: json['can_pay'] as bool,
    note: Words.fromJson(json, 'note'),
  );
}

/// One payment, open or settled.
class Payment {
  const Payment({
    required this.paymentNo,
    required this.invoiceNo,
    required this.title,
    required this.amount,
    required this.at,
    required this.channel,
    required this.status,
    required this.colour,
    required this.isOpen,
    required this.isPaid,
    required this.outcome,
    required this.text,
    required this.hasReceipt,
  });

  final String paymentNo;
  final String invoiceNo;
  final Words title;
  final String amount;
  final String at;
  final Words channel;
  final Words status;
  final String colour;

  /// Not decided yet: ask again.
  final bool isOpen;
  final bool isPaid;

  /// How it ended, as a heading and a sentence.
  final Words outcome;
  final Words text;
  final bool hasReceipt;

  factory Payment.fromJson(Map<String, dynamic> json) => Payment(
    paymentNo: json['payment_no'] as String,
    invoiceNo: json['invoice_no'] as String,
    title: Words.fromJson(json, 'title'),
    amount: json['amount'] as String,
    at: json['at'] as String,
    channel: Words.fromJson(json, 'channel'),
    status: Words.fromJson(json, 'status'),
    colour: textOf(json, 'colour'),
    isOpen: json['is_open'] as bool,
    isPaid: json['is_paid'] as bool,
    outcome: Words.fromJson(json, 'outcome'),
    text: Words.fromJson(json, 'text'),
    hasReceipt: json['has_receipt'] as bool,
  );
}

/// A case with its fine.
class Fine {
  const Fine({
    required this.caseNo,
    required this.offence,
    required this.about,
    required this.place,
    required this.at,
    required this.amount,
    required this.status,
    required this.colour,
    required this.note,
    required this.receiptOf,
    this.bill,
  });

  final String caseNo;
  final Words offence;

  /// The plate or the licence.
  final Words about;
  final String place;
  final String at;
  final String amount;
  final Words status;
  final String colour;

  /// Who pays, when it is somebody else.
  final Words note;

  /// The payment whose receipt can be opened, or empty.
  final String receiptOf;
  final Bill? bill;

  factory Fine.fromJson(Map<String, dynamic> json) {
    final bill = json['bill'] as Map<String, dynamic>?;
    return Fine(
      caseNo: json['case_no'] as String,
      offence: Words.fromJson(json, 'offence'),
      about: Words.fromJson(json, 'about'),
      place: textOf(json, 'place'),
      at: json['at'] as String,
      amount: json['amount'] as String,
      status: Words.fromJson(json, 'status'),
      colour: textOf(json, 'colour'),
      note: Words.fromJson(json, 'note'),
      receiptOf: textOf(json, 'payment_no'),
      bill: bill == null ? null : Bill.fromJson(bill),
    );
  }
}

/// `GET /citizen/my-payments/`: the three lists of the Payments tab.
class MyPayments {
  const MyPayments({
    required this.totalDue,
    required this.due,
    required this.paid,
    required this.fines,
  });

  final String totalDue;
  final List<Bill> due;
  final List<Payment> paid;
  final List<Fine> fines;

  factory MyPayments.fromJson(Map<String, dynamic> json) => MyPayments(
    totalDue: json['total_due'] as String,
    due: listOf(json['due'], Bill.fromJson),
    paid: listOf(json['paid'], Payment.fromJson),
    fines: listOf(json['fines'], Fine.fromJson),
  );
}

class BillLine {
  const BillLine({required this.label, required this.amount});

  final Words label;
  final String amount;

  factory BillLine.fromJson(Map<String, dynamic> json) => BillLine(
    label: Words.fromJson(json, 'label'),
    amount: json['amount'] as String,
  );
}

/// A way to pay: online, or recorded by an officer ([how] says what to do).
class PayWay {
  const PayWay({
    required this.code,
    required this.name,
    required this.online,
    required this.how,
  });

  final String code;
  final Words name;
  final bool online;
  final Words how;

  factory PayWay.fromJson(Map<String, dynamic> json) => PayWay(
    code: json['code'] as String,
    name: Words.fromJson(json, 'name'),
    online: json['online'] as bool,
    how: Words.fromJson(json, 'how'),
  );
}

/// `GET /citizen/my-payments/bills/<id>/`: the pay screen.
class BillDetail {
  const BillDetail({
    required this.bill,
    required this.payee,
    required this.lines,
    required this.ways,
    required this.bankSlip,
  });

  final Bill bill;
  final Words payee;
  final List<BillLine> lines;
  final List<PayWay> ways;

  /// The portal page that takes a bank deposit slip, or empty.
  final String bankSlip;

  factory BillDetail.fromJson(Map<String, dynamic> json) => BillDetail(
    bill: Bill.fromJson(json),
    payee: Words.fromJson(json, 'payee'),
    lines: listOf(json['lines'], BillLine.fromJson),
    ways: listOf(json['channels'], PayWay.fromJson),
    bankSlip: textOf(json, 'bank_slip'),
  );
}

/// A payment that has begun: where the provider's page is.
class StartedPayment {
  const StartedPayment({required this.paymentNo, required this.url});

  final String paymentNo;
  final String url;

  factory StartedPayment.fromJson(Map<String, dynamic> json) => StartedPayment(
    paymentNo: json['payment_no'] as String,
    url: textOf(json, 'redirect_url'),
  );
}
