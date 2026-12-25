import 'dart:convert';
import 'dart:typed_data';

import 'bilingual.dart';

class CardLine {
  const CardLine(this.label, this.text);

  final Words label;
  final Words text;

  factory CardLine.fromJson(Map<String, dynamic> json) =>
      CardLine(Words.fromJson(json, 'label'), Words.fromJson(json, 'text'));
}

/// A paper to download.
class Paper {
  const Paper(this.code, this.name);

  final String code;
  final Words name;

  factory Paper.fromJson(Map<String, dynamic> json) =>
      Paper(json['code'] as String, Words.fromJson(json, 'name'));
}

/// The server offers a renewal: a new one, or the one already under way.
class Renewal {
  const Renewal(this.label, this.target);

  final Words label;

  /// The page of the open renewal; empty when a tap starts one.
  final String target;

  factory Renewal.fromJson(Map<String, dynamic> json) =>
      Renewal(Words.fromJson(json, 'label'), textOf(json, 'target'));
}

/// A vehicle or a licence of the citizen: the same kind of card.
class MineCard {
  const MineCard({
    required this.id,
    required this.isVehicle,
    required this.title,
    required this.number,
    required this.subtitle,
    required this.status,
    required this.colour,
    required this.lines,
    required this.note,
    required this.warning,
    required this.documents,
    required this.renewal,
    required this.qr,
  });

  final String id;
  final bool isVehicle;
  final Words title;
  final Words number;
  final Words subtitle;
  final Words status;
  final String colour;
  final List<CardLine> lines;
  final Words note;
  final Words warning;
  final List<Paper> documents;
  final Renewal? renewal;

  /// The picture an officer scans; null without a valid QR.
  final Uint8List? qr;

  factory MineCard.fromJson(Map<String, dynamic> json) {
    final qr = textOf(json, 'qr');
    return MineCard(
      id: json['id'] as String,
      isVehicle: json['kind'] == 'VEHICLE',
      title: Words.fromJson(json, 'title'),
      number: Words.fromJson(json, 'number'),
      subtitle: Words.fromJson(json, 'subtitle'),
      status: Words.fromJson(json, 'status'),
      colour: textOf(json, 'colour'),
      lines: listOf(json['lines'], CardLine.fromJson),
      note: Words.fromJson(json, 'note'),
      warning: Words.fromJson(json, 'warning'),
      documents: listOf(json['documents'], Paper.fromJson),
      renewal: json['renewal'] == null
          ? null
          : Renewal.fromJson((json['renewal'] as Map).cast()),
      qr: qr.isEmpty ? null : base64Decode(qr),
    );
  }
}

/// A service with its page in the citizen portal.
class PortalService {
  const PortalService(this.name, this.target);

  final Words name;
  final String target;

  factory PortalService.fromJson(Map<String, dynamic> json) =>
      PortalService(Words.fromJson(json, 'name'), json['target'] as String);
}

/// `GET /citizen/mine/`: the vehicles, the licences and the other services.
class Mine {
  const Mine({required this.cards, required this.services, this.savedAt});

  final List<MineCard> cards;
  final List<PortalService> services;

  /// Set when there is no internet and this is what the phone kept.
  final DateTime? savedAt;

  bool get isSaved => savedAt != null;

  factory Mine.fromJson(Map<String, dynamic> json, {DateTime? savedAt}) => Mine(
    cards: listOf(json['cards'], MineCard.fromJson),
    services: listOf(json['services'], PortalService.fromJson),
    savedAt: savedAt,
  );
}
