/// Knowledge (K of MAPE-K): expectations generated offline by `benchkit knowledge-base` from
/// processed benchmark data. Every entry carries its provenance (`basis`, `sources`), so each
/// expected value traces back to files in `data/raw/` (CLAUDE.md rule 3).
///
/// JSON format (kb_schema "1"):
/// ```json
/// { "kb_schema": "1", "generated_utc": "...", "provenance": {...},
///   "entries": [ {"device_id": "dev-…", "device_class": "entry", "model_id": "…", "config_id": "cpu4_fp32_dart",
///                 "end_to_end_ms": 123.4, "basis": "phase1_measured|phase1_composed|phase2_calibration",
///                 "n_sessions": 8, "sources": ["data/raw/…"]} ],
///   "switch_costs": [ {"device_id": "…", "model_id": "…", "config_id": "…", "model_load_ms": 1630.0, "sources": [...]} ],
///   "fingerprints": [ {"device_id": "…", "platform": "flutter", "litert_version": "2.20.0", "threads_observed": null} ] }
/// ```
library;

import 'dart:convert';

class KbEntry {
  final String deviceId;
  final String? deviceClass;
  final String modelId;
  final String configId;
  final double endToEndMs;
  final String basis;

  const KbEntry({
    required this.deviceId,
    required this.deviceClass,
    required this.modelId,
    required this.configId,
    required this.endToEndMs,
    required this.basis,
  });

  factory KbEntry.fromJson(Map<String, dynamic> j) => KbEntry(
        deviceId: j['device_id'] as String,
        deviceClass: j['device_class'] as String?,
        modelId: j['model_id'] as String,
        configId: j['config_id'] as String,
        endToEndMs: (j['end_to_end_ms'] as num).toDouble(),
        basis: j['basis'] as String? ?? 'unknown',
      );
}

class KnowledgeBase {
  final List<KbEntry> entries;
  final List<Map<String, dynamic>> switchCosts;
  final List<Map<String, dynamic>> fingerprints;

  const KnowledgeBase({this.entries = const [], this.switchCosts = const [], this.fingerprints = const []});

  static const empty = KnowledgeBase();

  factory KnowledgeBase.fromJsonString(String s) {
    final j = jsonDecode(s) as Map<String, dynamic>;
    if (j['kb_schema'] != '1') throw FormatException('Unsupported kb_schema: ${j['kb_schema']}');
    return KnowledgeBase(
      entries: [for (final e in (j['entries'] as List? ?? const [])) KbEntry.fromJson(e as Map<String, dynamic>)],
      switchCosts: [for (final e in (j['switch_costs'] as List? ?? const [])) e as Map<String, dynamic>],
      fingerprints: [for (final e in (j['fingerprints'] as List? ?? const [])) e as Map<String, dynamic>],
    );
  }

  /// Expected end-to-end latency: exact device first, else the median over the same device class.
  double? expectedMs({required String deviceId, String? deviceClass, required String modelId, required String configId}) {
    final exact = entries.where((e) => e.deviceId == deviceId && e.modelId == modelId && e.configId == configId);
    if (exact.isNotEmpty) return exact.first.endToEndMs;
    if (deviceClass == null) return null;
    final same = entries
        .where((e) => e.deviceClass == deviceClass && e.modelId == modelId && e.configId == configId)
        .map((e) => e.endToEndMs)
        .toList();
    return _median(same);
  }

  /// Priors for every config id of [modelId] on this device (or class).
  Map<String, double> priorsFor({required String deviceId, String? deviceClass, required String modelId}) {
    final ids = entries.where((e) => e.modelId == modelId).map((e) => e.configId).toSet();
    return {
      for (final id in ids)
        if (expectedMs(deviceId: deviceId, deviceClass: deviceClass, modelId: modelId, configId: id) case final v?)
          id: v,
    };
  }

  Map<String, double> switchCostsFor({required String deviceId, required String modelId}) => {
        for (final e in switchCosts)
          if (e['device_id'] == deviceId && e['model_id'] == modelId && e['model_load_ms'] != null)
            e['config_id'] as String: (e['model_load_ms'] as num).toDouble(),
      };

  /// LiteRT version the knowledge base assumes for this device (or any device if unknown).
  String? expectedLitertVersion(String deviceId) {
    for (final f in fingerprints) {
      if (f['device_id'] == deviceId && f['platform'] == 'flutter') return f['litert_version'] as String?;
    }
    final any = fingerprints.where((f) => f['platform'] == 'flutter').map((f) => f['litert_version']).toSet();
    return any.length == 1 ? any.first as String? : null;
  }

  /// SHA-256 of the LiteRT library the knowledge base expects (observed bundled library), if recorded.
  String? expectedLibSha256(String deviceId) {
    for (final f in fingerprints) {
      if (f['device_id'] == deviceId && f['platform'] == 'flutter') return f['lib_sha256'] as String?;
    }
    final any = fingerprints.where((f) => f['platform'] == 'flutter').map((f) => f['lib_sha256']).toSet();
    return any.length == 1 ? any.first as String? : null;
  }

  static double? _median(List<double> xs) {
    if (xs.isEmpty) return null;
    final s = [...xs]..sort();
    final m = s.length ~/ 2;
    return s.length.isOdd ? s[m] : (s[m - 1] + s[m]) / 2;
  }
}
