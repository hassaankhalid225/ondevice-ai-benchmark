/// Runtime fingerprint (ADR-0013): what actually runs, read from the loaded library and the
/// process, not from build configuration (Phase 1's `runtime_version` was a hard-coded string).
library;

import 'dart:io';

import 'package:tflite_flutter/tflite_flutter.dart' as tfl;

import 'platform_bridge.dart';

class RuntimeFingerprint {
  final String? litertVersion;
  final String? libSha256;
  final String pluginVersion;
  final int? threadsConfigured;
  final int? threadsObserved;
  final double? cpuWallRatio;

  const RuntimeFingerprint({
    required this.litertVersion,
    required this.libSha256,
    required this.pluginVersion,
    this.threadsConfigured,
    this.threadsObserved,
    this.cpuWallRatio,
  });

  RuntimeFingerprint withThreads({int? configured, int? observed, double? cpuWall}) => RuntimeFingerprint(
        litertVersion: litertVersion,
        libSha256: libSha256,
        pluginVersion: pluginVersion,
        threadsConfigured: configured,
        threadsObserved: observed,
        cpuWallRatio: cpuWall,
      );

  Map<String, dynamic> toJson() => {
        'litert_version': litertVersion,
        'lib_sha256': libSha256,
        'plugin_version': pluginVersion,
        'threads_configured': threadsConfigured,
        'threads_observed': threadsObserved,
        'cpu_wall_ratio': cpuWallRatio == null ? null : (cpuWallRatio! * 1000).round() / 1000,
      };

  /// Library-level part, captured once at start-up.
  static Future<RuntimeFingerprint> captureLibrary({String pluginVersion = '0.12.1'}) async {
    String? v;
    try {
      v = tfl.version; // TfLiteVersion() of the library the plugin actually loaded
    } catch (_) {
      v = null;
    }
    RuntimeLibInfo info;
    try {
      info = await PlatformBridge.runtimeLibInfo();
    } catch (_) {
      info = const RuntimeLibInfo(null, null);
    }
    return RuntimeFingerprint(litertVersion: v, libSha256: info.sha256, pluginVersion: pluginVersion);
  }
}

/// Thread and CPU probes from procfs. Used around interpreter creation and a few probe invokes.
class ProcProbe {
  /// Number of threads in this process.
  static int threadCount() {
    try {
      return Directory('/proc/self/task').listSync().length;
    } catch (_) {
      return -1;
    }
  }

  /// Process CPU time (utime + stime) in ms, assuming CLK_TCK = 100 (as the Phase 1 harness).
  static int cpuTimeMs() {
    try {
      final stat = File('/proc/self/stat').readAsStringSync();
      // fields after the ")" of comm; utime and stime are fields 14 and 15 overall
      final rest = stat.substring(stat.lastIndexOf(')') + 2).split(' ');
      return (int.parse(rest[11]) + int.parse(rest[12])) * 10;
    } catch (_) {
      return -1;
    }
  }
}
