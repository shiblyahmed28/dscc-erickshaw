import 'dart:convert';

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/config/app_config.dart';
import '../../../core/models/scan_result.dart';
import '../../auth/auth_controller.dart';

class RecentScan {
  const RecentScan({
    required this.type,
    required this.id,
    required this.titleBn,
    required this.titleEn,
    required this.at,
  });

  final ProfileType type;
  final String id;
  final String titleBn;
  final String titleEn;
  final DateTime at;

  Map<String, Object> toJson() => {
    'type': type.name,
    'id': id,
    'title_bn': titleBn,
    'title_en': titleEn,
    'at': at.toIso8601String(),
  };

  factory RecentScan.fromJson(Map<String, dynamic> json) => RecentScan(
    type: ProfileType.values.byName(json['type'] as String),
    id: json['id'] as String,
    titleBn: json['title_bn'] as String,
    titleEn: json['title_en'] as String,
    at: DateTime.parse(json['at'] as String),
  );
}

const recentScansPrefix = 'recent_scans.';

/// The signed-in officer's last ten scans, kept on the phone.
class RecentScans extends Notifier<List<RecentScan>> {
  static const limit = 10;

  String? get _key {
    final id = ref.read(meProvider)?.id;
    return id == null ? null : '$recentScansPrefix$id';
  }

  @override
  List<RecentScan> build() {
    ref.watch(meProvider);
    final key = _key;
    final saved = key == null
        ? null
        : ref.read(sharedPreferencesProvider).getString(key);
    if (saved == null) return const [];
    return [
      for (final item in jsonDecode(saved) as List)
        RecentScan.fromJson((item as Map).cast<String, dynamic>()),
    ];
  }

  Future<void> add(ScanResult result, {DateTime? now}) async {
    final scan = RecentScan(
      type: result.type,
      id: result.id,
      titleBn: result.summary.titleBn,
      titleEn: result.summary.titleEn,
      at: now ?? DateTime.now(),
    );
    state = [scan, ...state.where((s) => s.id != scan.id)].take(limit).toList();
    final key = _key;
    if (key == null) return;
    await ref
        .read(sharedPreferencesProvider)
        .setString(key, jsonEncode([for (final s in state) s.toJson()]));
  }
}

final recentScansProvider = NotifierProvider<RecentScans, List<RecentScan>>(
  RecentScans.new,
);
