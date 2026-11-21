/// Schema 1.2 JSONL writer for adaptive mode (harness-contract §7.4). Records are buffered in
/// memory and flushed after the run, never inside a timed region.
library;

import 'dart:convert';
import 'dart:io';

import 'package:path_provider/path_provider.dart';

class RecordWriter {
  final Map<String, dynamic> header;
  final String fileName;
  final List<Map<String, dynamic>> _records = [];

  RecordWriter({required this.header, required this.fileName});

  /// `<YYYYMMDD>_flutter_<model>_<controller>_<scenario>_s<NN>.jsonl` or, for calibration,
  /// `<YYYYMMDD>_flutter_<model>_<config_id>_calibration_s<NN>.jsonl`; probe: `..._probe_s<NN>.jsonl`.
  static String fileNameFor({required String modelId, required String middle, required int session}) {
    final now = DateTime.now().toUtc();
    final d = '${now.year}${now.month.toString().padLeft(2, '0')}${now.day.toString().padLeft(2, '0')}';
    return '${d}_flutter_${modelId}_${middle}_s${session.toString().padLeft(2, '0')}.jsonl';
  }

  void add(Map<String, dynamic> fields) {
    final rec = <String, dynamic>{...header, 'timestamp_utc': DateTime.now().toUtc().toIso8601String()};
    fields.forEach((k, v) {
      if (v != null) rec[k] = v is double ? _round(v) : v;
    });
    _records.add(rec);
  }

  int get length => _records.length;

  Future<File> flush() async {
    final ext = await getExternalStorageDirectory() ?? await getApplicationDocumentsDirectory();
    final dir = Directory('${ext.path}/results_phase2');
    if (!await dir.exists()) await dir.create(recursive: true);
    final f = File('${dir.path}/$fileName');
    final sink = f.openWrite(mode: FileMode.writeOnly);
    for (final r in _records) {
      sink.writeln(jsonEncode(r));
    }
    await sink.flush();
    await sink.close();
    _records.clear();
    return f;
  }

  static double _round(double v) => (v * 1000).round() / 1000;
}
