/// Dart side of the Phase 2 platform channel `pk.edu.uos.bench/adaptive`
/// (Kotlin: `AdaptiveChannels.kt`). Benchmark-mode channels are untouched.
library;

import 'dart:typed_data';

import 'package:flutter/services.dart';

import 'phase2_models.dart';

class NativePreprocessResult {
  /// Float32List (fp32 input) or Int8List (int8 input), NHWC RGB.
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
  /// createScaledBitmap(size, size, filter=true) → NHWC RGB in [encoding] (unit_f32 v/255, centered_i8 v−128,
  /// raw_f32 v, raw_u8 v).
  static Future<NativePreprocessResult> preprocessImage(Uint8List jpeg, int size, InputEncoding encoding) async {
    final res = await _ch.invokeMapMethod<String, dynamic>('preprocessImage', {
      'bytes': jpeg,
      'size': size,
      'encoding': encoding.wire,
    });
    if (res == null) throw StateError('preprocessImage returned null');
    final raw = res['tensor'];
    final TypedData tensor = switch (encoding) {
      InputEncoding.centeredI8 => Int8List.view((raw as Uint8List).buffer, raw.offsetInBytes, raw.lengthInBytes),
      InputEncoding.rawU8 => raw as Uint8List,
      _ => raw as Float32List,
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

  /// All intent extras as a map (adaptive mode reads its own keys).
  static Future<Map<String, dynamic>> extras() async =>
      await _ch.invokeMapMethod<String, dynamic>('extras') ?? <String, dynamic>{};
}
