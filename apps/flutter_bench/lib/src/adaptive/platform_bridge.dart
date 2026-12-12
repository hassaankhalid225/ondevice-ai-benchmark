/// Dart side of the Phase 2 platform channel `pk.edu.uos.bench/adaptive`
/// (Kotlin: `AdaptiveChannels.kt`). Benchmark-mode channels are untouched.
library;

import 'dart:typed_data';

import 'package:flutter/services.dart';

import 'vision_preprocess.dart' show InputEncoding;

class NativePreprocessResult {
  /// NHWC RGB: Float32List (`float01`, `float255`), Int8List (`int8c`) or Uint8List (`uint8`).
  final TypedData tensor;

  /// Decode-only time measured on the Kotlin side (ms).
  final double decodeMs;

  const NativePreprocessResult(this.tensor, this.decodeMs);
}

class RuntimeLibInfo {
  final String? path;
  final String? sha256;
  const RuntimeLibInfo(this.path, this.sha256);
}

class BatterySample {
  final int? currentUa;
  final int? voltageMv;
  final int? chargeCounterUah;
  final bool? charging;

  /// Battery temperature (°C): thermal covariate on devices without thermal status (API < 29).
  final double? tempC;
  const BatterySample(this.currentUa, this.voltageMv, this.chargeCounterUah, this.charging, [this.tempC]);
}

class PlatformBridge {
  static const MethodChannel _ch = MethodChannel('pk.edu.uos.bench/adaptive');

  /// Native pre-processing path (harness-contract §7.2): BitmapFactory.decodeByteArray →
  /// createScaledBitmap(size, size, filter=true) → NHWC, element by [InputEncoding] (same rules as the Dart path).
  static Future<NativePreprocessResult> preprocessImage(Uint8List jpeg, int size, InputEncoding encoding) async {
    final res = await _ch.invokeMapMethod<String, dynamic>('preprocessImage', {
      'bytes': jpeg,
      'size': size,
      'encoding': encoding.wire,
    });
    if (res == null) throw StateError('preprocessImage returned null');
    final raw = res['tensor'];
    final TypedData tensor = switch (encoding) {
      InputEncoding.float01 || InputEncoding.float255 => raw as Float32List,
      InputEncoding.int8Centered => Int8List.view((raw as Uint8List).buffer, raw.offsetInBytes, raw.lengthInBytes),
      InputEncoding.uint8 => raw as Uint8List,
    };
    return NativePreprocessResult(tensor, (res['decodeMs'] as num).toDouble());
  }

  static Future<RuntimeLibInfo> runtimeLibInfo() async {
    final res = await _ch.invokeMapMethod<String, dynamic>('runtimeLibInfo');
    return RuntimeLibInfo(res?['path'] as String?, res?['sha256'] as String?);
  }

  static Future<BatterySample> battery() async {
    final r = await _ch.invokeMapMethod<String, dynamic>('battery') ?? const {};
    return BatterySample(r['currentUa'] as int?, r['voltageMv'] as int?, r['chargeCounterUah'] as int?,
        r['charging'] as bool?, (r['tempC'] as num?)?.toDouble());
  }

  /// CPU load of all other processes (%), or null where /proc/stat is not readable (Android 8+ often).
  static Future<double?> otherProcessCpuPct() => _ch.invokeMethod<double>('otherProcessCpuPct');

  /// Background-load stressor in the separate `:stress` process (busy threads).
  static Future<void> startStress(int threads) => _ch.invokeMethod('startStress', {'threads': threads});
  static Future<void> stopStress() => _ch.invokeMethod('stopStress');

  /// Delivered stressor dose (StressService status file, ADR-0022): mean CPU time / wall time per thread
  /// since the stressor started, and the wall time; null before the first status write.
  static Future<({double duty, int wallMs, int threads})?> stressStatus() async {
    final m = await _ch.invokeMapMethod<String, dynamic>('stressStatus');
    if (m == null) return null;
    return (
      duty: (m['duty'] as num).toDouble(),
      wallMs: (m['wallMs'] as num).toInt(),
      threads: (m['threads'] as num).toInt(),
    );
  }

  /// CPU cores present on the device (`/sys/devices/system/cpu/present`), for the stressor dose (ADR-0022).
  static Future<int> presentCores() async => await _ch.invokeMethod<int>('presentCores') ?? 1;

  /// All intent extras as a map (adaptive mode reads its own keys).
  static Future<Map<String, dynamic>> extras() async =>
      await _ch.invokeMapMethod<String, dynamic>('extras') ?? <String, dynamic>{};
}
