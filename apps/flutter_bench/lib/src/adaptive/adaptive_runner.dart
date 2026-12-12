/// Adaptive-mode harness (harness-contract §7): probe → run loop with MAPE-K, injections,
/// optional energy sampling. Owns the interpreter (Execute step of MAPE-K).
library;

import 'dart:async';
import 'dart:io';
import 'dart:math' as math;

import 'package:crypto/crypto.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:tflite_flutter/tflite_flutter.dart';

import '../metrics/system_metrics.dart';
import '../tasks/benchmark_task.dart';
import '../tasks/classification_task.dart';
import '../tasks/detection_task.dart';
import '../tasks/qa_task.dart';
import 'adaptive_models.dart';
import 'adaptive_params.dart';
import 'config_space.dart';
import 'fingerprint.dart';
import 'knowledge_base.dart';
import 'mape_k.dart';
import 'phase2_tasks.dart';
import 'platform_bridge.dart';
import 'record_writer.dart';
import 'scenario_factors.dart';
import 'selector.dart';
import 'vision_preprocess.dart';

/// One app launch = one run.
class RunSpec {
  /// `run` (controller × cell), `calibration` (one fixed config, warm-up + measure),
  /// `factorial` (P2-RQ1: one fixed config in one factor cell, warm-up + measure, no loop; ADR-0018) or
  /// `idle` (energy baseline: the model is loaded in one fixed config, no inference, ADR-0014).
  final String mode;
  final String modelId;

  /// default | best_static | single_source | interaction_aware | oracle | fixed (1.0.0: adaptive)
  final String controller;

  /// Factor cell (steady | drift | heat | load | drift+heat | drift+load | heat+load | drift+heat+load),
  /// `calibration`, or a 1.0.0 scenario name (drift_injected | background_load | thermal).
  final String scenario;
  final String? configId; // calibration, factorial and idle only
  final int session;
  final bool energy;

  const RunSpec({
    required this.mode,
    required this.modelId,
    required this.controller,
    required this.scenario,
    required this.session,
    this.configId,
    this.energy = false,
  });
}

class _Built {
  final Interpreter interpreter;
  final AdaptiveConfig config;
  final int? effectiveThreads;
  final double loadMs;
  final RuntimeFingerprint fingerprint;

  /// Process thread count before this interpreter was created; -1 once `threads_observed` has been
  /// re-measured after the first invoke (XNNPACK creates its pool lazily, so counting around
  /// creation alone always gives 1).
  final int threadsBefore;
  const _Built(this.interpreter, this.config, this.effectiveThreads, this.loadMs, this.fingerprint,
      {this.threadsBefore = -1});
}

class AdaptiveRunner {
  final AdaptiveParams params;
  final KnowledgeBase kb;
  final void Function(String)? onLog;

  AdaptiveRunner({required this.params, required this.kb, this.onLog});

  Future<File> run(RunSpec spec) async {
    if (!kReleaseMode && !params.dev) {
      throw StateError('Release build required for measurements (CLAUDE.md rule 5).');
    }
    final modelSpec = AdaptiveModels.lookup(spec.modelId, modelFiles: params.modelFiles);
    final vision = modelSpec.vision;
    if (modelSpec.phase == 1 && !params.dev) {
      throw StateError('${spec.modelId} is a Phase 1 stand-in model; Phase 2 data uses the official models (ADR-0016)');
    }
    final modelSha = await _verifyModelFiles(modelSpec);
    if (spec.configId != null) {
      final p = AdaptiveConfig.parse(spec.configId!).precision;
      if (!modelSpec.files.containsKey(p)) {
        throw ArgumentError('${spec.modelId} has no $p variant (available: ${modelSpec.precisions.join(', ')})');
      }
    }

    final deviceId = await SystemMetrics.getDeviceId();
    final deviceClass = (params.campaign['device_class'] as Map?)?[deviceId] as String?;
    final libFp = await RuntimeFingerprint.captureLibrary();
    final factors = ScenarioFactors.parse(spec.scenario);
    final factorial = spec.mode == 'factorial';
    if (factorial && (spec.configId == null || spec.controller != 'fixed' || !ScenarioFactors.isCellName(spec.scenario))) {
      throw ArgumentError('factorial mode needs --es controller fixed, a config_id and a factor cell as scenario');
    }
    final bound = params.requirementBoundMs(spec.modelId, deviceId);
    final runId = '${DateTime.now().microsecondsSinceEpoch.toRadixString(16)}-${math.Random().nextInt(1 << 32).toRadixString(16)}';

    final writer = RecordWriter(
      header: {
        'schema_version': '1.3',
        'protocol_version': params.protocolVersion,
        'synthetic': false,
        'run_id': runId,
        'device_id': deviceId,
        'os': 'android',
        'os_version': await SystemMetrics.getOsVersion(),
        'api_level': await SystemMetrics.getApiLevel(),
        'platform': 'flutter',
        'app_version': '2.0.0-adaptive',
        'build_mode': kReleaseMode ? 'release' : (kProfileMode ? 'profile' : 'debug'),
        'plugin_version': libFp.pluginVersion,
        'runtime': 'litert',
        'runtime_version': libFp.litertVersion ?? 'unknown',
        'model_id': spec.modelId,
        'session': spec.session,
        'controller': spec.controller,
        'scenario': spec.scenario,
        'scenario_factors': factors.toJson(),
        'requirement_bound_ms': bound,
      },
      fileName: RecordWriter.fileNameFor(
        modelId: spec.modelId,
        middle: switch (spec.mode) {
          'calibration' => '${spec.configId}_${spec.scenario == 'calibration' ? 'calibration' : 'calibration-${spec.scenario}'}',
          'idle' => '${spec.configId}_idle',
          'factorial' => '${spec.configId}_factorial-${spec.scenario}',
          _ => '${spec.controller}_${spec.scenario}',
        },
        session: spec.session,
      ),
    );

    if (spec.mode == 'idle') return _idleBaseline(spec, modelSpec, modelSha, libFp, writer);

    // Inputs preloaded: t0 = encoded bytes in memory (contract §7.2).
    final jpegs = <Uint8List>[];
    if (vision) {
      for (var i = 0; i < 50; i++) {
        final bd = await rootBundle.load(modelSpec.inputAsset(i));
        jpegs.add(bd.buffer.asUint8List(bd.offsetInBytes, bd.lengthInBytes));
      }
    }
    final tasks = <String, BenchmarkTask>{};
    Future<BenchmarkTask> taskFor(String precision) async {
      final existing = tasks[precision];
      if (existing != null) return existing;
      final int8 = precision == 'int8';
      final BenchmarkTask t = switch ((modelSpec.phase, modelSpec.task)) {
        (2, 'classification') => ImageNetClassifierTask(uint8Output: int8),
        (2, _) => CocoDetectorTask(),
        (_, 'classification') => ClassificationTask(isInt8: int8),
        (_, 'detection') => DetectionTask(isInt8: int8),
        _ => QATask(isInt8: int8),
      };
      await t.init();
      return tasks[precision] = t;
    }

    final preprocessors = <String, VisionPreprocessor>{};
    VisionPreprocessor prepFor(String precision) => preprocessors.putIfAbsent(
          precision,
          () => VisionPreprocessor(size: modelSpec.inputSize, encoding: modelSpec.encodings[precision]!),
        );

    // ---------------------------------------------------------------- configuration space & selector
    final arms = enumerateConfigSpace(vision: vision, delegates: const ['cpu', 'gpu', 'nnapi'], precisions: modelSpec.precisions);
    final priors = kb.priorsFor(deviceId: deviceId, deviceClass: deviceClass, modelId: spec.modelId);
    final initial = _initialConfig(spec, deviceId, priors, arms, modelSpec.defaultPrecision);
    final selector = Selector(
      arms: arms,
      initial: initial,
      params: params.selector,
      priorMs: priors,
      switchCostPriorMs: kb.switchCostsFor(deviceId: deviceId, modelId: spec.modelId),
      memoryCapMib: params.memoryCapMib,
    );
    for (final c in arms) {
      if (c.delegate == 'nnapi') selector.markInfeasible(c, 'nnapi_not_exposed_by_tflite_flutter_0.12.1');
      if (c.precision == 'int8') {
        final agree = ((params.campaign['int8_agreement_pct'] as Map?)?['$deviceId|${spec.modelId}'] as num?)?.toDouble();
        if (agree == null ? !params.dev : agree < params.accuracyGuardPct) {
          selector.markInfeasible(c, 'accuracy_guard');
        }
      }
    }
    final loop = MapeKLoop(
      selector: selector,
      detectorParams: params.detector,
      planning: const {'adaptive', 'interaction_aware', 'single_source'}.contains(spec.controller),
      // single_source reacts to latency only: no fingerprint check, no envelope, no attribution (ADR-0018 item 6)
      attribution: spec.controller != 'single_source',
      analyzeParams: params.analyze,
    );
    List<String>? lastSources; // latest attribution, carried into a drift-triggered adaptation_event

    // ---------------------------------------------------------------- scenario setup
    // Stressor doses per device (ADR-0022): load = half the present cores (protocol rule), heat = all of them.
    final cores = (factors.load || factors.heat) ? await PlatformBridge.presentCores() : 0;
    final loadThreads = resolveStressThreads(params.stressThreadsRule ?? params.stressThreads,
        presentCores: cores, fallback: params.stressThreads);
    final loadDose = params.stressThreadsRule == null
        ? '$loadThreads threads'
        : '$loadThreads threads (${params.stressThreadsRule}, $cores cores present)';
    String? preheatDetail;
    if (factors.heat) {
      preheatDetail = await _preheat(cores);
    } else {
      await _waitCool();
    }
    final oracle = spec.controller == 'oracle' ? params.oracleSchedule(deviceId, spec.modelId, spec.scenario) : const <(int, String)>[];

    // Onsets: factorial runs apply every factor from iteration 0 (the warm-up absorbs the transient,
    // protocol `factors.onset.rq1`); evaluation runs use the pre-registered onset and load window.
    final driftAt = factorial ? 0 : params.threadDriftAt;
    final loadStart = factorial ? 0 : params.bgWindowStart;
    final loadEnd = factorial ? null : params.bgWindowEnd;
    int? threadOverride; // drift injection: effective threads differ from configured, unknown to the loop
    final injections = <String, Map<String, dynamic>>{
      if (factors.drift) 'drift': {'type': 'thread_default', 'active': false, 'at_iteration': driftAt, 'detail': null},
      if (factors.heat) 'heat': {'type': 'thermal', 'active': true, 'at_iteration': 0, 'detail': preheatDetail},
      if (factors.load)
        'load': {'type': 'background_load', 'active': false, 'at_iteration': loadStart, 'detail': loadDose},
    };

    // ---------------------------------------------------------------- build initial interpreter
    _Built built = await _build(modelSpec, initial, libFp, threadOverride);
    Map<String, dynamic>? pendingEvent = {
      'from_config': null,
      'to_config': initial.id,
      'reason': 'initial',
      'switch_cost_ms': built.loadMs,
    };
    Map<String, dynamic>? pendingDrift;
    final expectedVersion = kb.expectedLitertVersion(deviceId);
    // single_source reacts to latency only: no fingerprint check (ADR-0018 item 6).
    if (spec.controller != 'single_source' && MapeKLoop.fingerprintMismatch(
        expectedLitertVersion: expectedVersion,
        observedLitertVersion: libFp.litertVersion,
        expectedLibSha256: kb.expectedLibSha256(deviceId),
        observedLibSha256: libFp.libSha256)) {
      loop.markFingerprintMismatch();
      lastSources = loop.sourcesNow();
      pendingDrift = {
        'iteration': 0,
        'stage': 'fingerprint',
        'statistic': null,
        'threshold': null,
        'attribution': 'unknown',
        'uncertainty_attribution': lastSources,
      };
      if (loop.planning) selector.onDrift();
      onLog?.call('[DRIFT] fingerprint: expected LiteRT $expectedVersion, loaded ${libFp.litertVersion}');
    }

    final energy = spec.energy
        ? _EnergySampler(params.energySampleMs, writer, () {
            final c = built.config;
            return {
              'model_sha256': modelSha[c.precision],
              'precision': c.precision,
              'delegate': c.delegate,
              'threads': c.delegate == 'cpu' ? c.threads : -1,
              'config_id': c.id,
              'preprocess_path': c.preprocessPath.name,
            };
          })
        : null;
    energy?.start();

    final calibration = spec.mode == 'calibration';
    final fixedRun = calibration || factorial; // no MAPE-K loop; 20 warm-up iterations
    final total = calibration
        ? 120 // 20 warm-up + 100 measure
        : factorial
            ? 20 + params.rq1MeasureIterations
            : params.iterationsPerRun;
    final sw = Stopwatch();
    final lo = Stopwatch();
    double? pss, bgCpu, batteryTemp, cpuWall;
    String thermal = await SystemMetrics.getThermalStatus();
    var cpuMark = ProcProbe.cpuTimeMs();
    final wallMark = Stopwatch()..start();

    try {
      for (var i = 0; i < total; i++) {
        // -------- injections (outside the loop's knowledge, outside timed region)
        final driftInj = injections['drift'];
        if (driftInj != null && i == driftAt) {
          if (built.config.delegate == 'cpu') {
            final configured = built.config.threads == -1 ? 1 : built.config.threads;
            threadOverride = driftThreadsAfter(configured, threadsAfter: params.driftThreadsAfter);
            driftInj['active'] = true;
            driftInj['detail'] = 'threads $configured -> $threadOverride (all later CPU builds)';
            final old = built;
            built = await _build(modelSpec, old.config, libFp, threadOverride);
            old.interpreter.close();
          } else {
            // thread_default drift has no effect on a non-CPU delegate; recorded, not silently dropped.
            driftInj['detail'] = 'not applied: delegate ${built.config.delegate}';
          }
        }
        final loadInj = injections['load'];
        if (loadInj != null) {
          if (i == loadStart) {
            await PlatformBridge.startStress(loadThreads);
            loadInj['active'] = true;
          } else if (i == loadEnd) {
            await PlatformBridge.stopStress();
            loadInj['active'] = false;
          } else if (loadInj['active'] == true && i % params.bgCpuEveryN == 0) {
            // Delivered dose, measured by the stressor itself (ground truth only; the loop never sees it).
            final st = await PlatformBridge.stressStatus();
            if (st != null) {
              loadInj['detail'] = '$loadDose, duty ${st.duty.toStringAsFixed(2)} over ${(st.wallMs / 1000).round()} s';
            }
          }
        }

        // -------- timed region t0..t3 (contract §2/§7.3)
        final cfg = built.config;
        final task = await taskFor(cfg.precision);
        final idx = i % 50;
        double decodeMs = 0;
        sw
          ..reset()
          ..start();
        final dynamic pre;
        if (vision) {
          final out = await prepFor(cfg.precision).run(jpegs[idx], cfg.preprocessPath);
          pre = out.input;
          decodeMs = out.decodeMs;
        } else {
          pre = await task.preprocess(idx);
        }
        final t1 = sw.elapsedMicroseconds;
        final out = task.runInference(built.interpreter, pre);
        final t2 = sw.elapsedMicroseconds;
        final digest = task.postprocess(out);
        final t3 = sw.elapsedMicroseconds;
        sw.stop();
        final nativeUs = built.interpreter.lastNativeInferenceDurationMicroSeconds;

        // cpu/wall ratio over the last 20 inferences of this build (passive, no extra invokes; outside the
        // loop-overhead timer): fingerprint field and the load surrogate where /proc/stat is unreadable (ADR-0020)
        if (i % 20 == 19 && cpuMark >= 0) {
          final cpuNow = ProcProbe.cpuTimeMs();
          cpuWall = (cpuNow - cpuMark) / math.max(wallMark.elapsedMilliseconds, 1);
          cpuMark = cpuNow;
          wallMark.reset();
        }

        // -------- MAPE-K (outside t0..t3), timed as loop overhead
        lo
          ..reset()
          ..start();
        // threads_observed: re-count once after the first invoke of each CPU build (pool now exists)
        if (built.threadsBefore >= 0) {
          final now = ProcProbe.threadCount();
          final f0 = built.fingerprint;
          built = _Built(built.interpreter, built.config, built.effectiveThreads, built.loadMs,
              now < 0 ? f0 : f0.withThreads(configured: f0.threadsConfigured, observed: now - built.threadsBefore + 1, cpuWall: f0.cpuWallRatio));
        }
        if (i % params.pssEveryN == 0) pss = await SystemMetrics.getPssMb();
        if (i % params.thermalEveryN == 0) {
          thermal = await SystemMetrics.getThermalStatus();
          batteryTemp = (await PlatformBridge.battery()).tempC;
        }
        if (i % params.bgCpuEveryN == 0) bgCpu = await PlatformBridge.otherProcessCpuPct();
        final sample = StageSample(
          preprocessMs: t1 / 1000.0,
          inferenceMs: (t2 - t1) / 1000.0,
          inferenceNativeMs: nativeUs > 0 ? nativeUs / 1000.0 : (t2 - t1) / 1000.0,
          postprocessMs: (t3 - t2) / 1000.0,
          endToEndMs: t3 / 1000.0,
        );
        final outcome = fixedRun
            ? const StepOutcome()
            : loop.step(i, sample,
                pssMb: pss,
                thermalStatus: thermal,
                bgCpuPct: bgCpu,
                batteryTempC: batteryTemp,
                cpuWallRatio: cpuWall,
                threadsObserved: built.config.delegate == 'cpu' && built.threadsBefore < 0
                    ? built.fingerprint.threadsObserved
                    : null,
                kbExpectedMs: priors[cfg.id]);
        Decision? decision = outcome.decision;
        if (decision == null && oracle.isNotEmpty) {
          for (final (from, id) in oracle) {
            if (from == i + 1 && id != selector.current.id) {
              decision = selector.force(AdaptiveConfig.parse(id), SwitchReason.oracleSchedule);
            }
          }
        }
        lo.stop();

        RuntimeFingerprint fp = built.fingerprint;
        if (i % 20 == 19 && cpuWall != null) {
          fp = fp.withThreads(configured: fp.threadsConfigured, observed: fp.threadsObserved, cpuWall: cpuWall);
        }

        final drift = outcome.drift;
        if (drift != null) {
          pendingDrift = {
            'iteration': drift.iteration,
            'stage': drift.stage,
            'statistic': drift.statistic,
            'threshold': drift.threshold,
            'attribution': drift.attribution,
            'uncertainty_attribution': drift.sources,
          };
          lastSources = drift.sources ?? lastSources;
          onLog?.call('[DRIFT] ${drift.stage} at $i (${drift.sources ?? drift.attribution})');
        }
        final env = outcome.envelope;
        if (env != null) {
          lastSources = outcome.envelopeSources;
          onLog?.call('[ENVELOPE] ${env.stage} at $i r=${env.residualLogRatio.toStringAsFixed(3)} '
              '${env.kbCheck ? '(knowledge-base check) ' : ''}${outcome.envelopeSources}');
        }

        writer.add({
          'phase': fixedRun && i < 20 ? 'warmup' : 'measure',
          'iteration': i,
          'input_index': idx,
          'status': 'ok',
          'model_sha256': modelSha[cfg.precision],
          'precision': cfg.precision,
          'delegate': cfg.delegate,
          'threads': cfg.delegate == 'cpu' ? cfg.threads : -1,
          'config_id': cfg.id,
          'preprocess_path': cfg.preprocessPath.name,
          'preprocess_ms': sample.preprocessMs,
          'decode_ms': vision ? decodeMs : null,
          'inference_ms': sample.inferenceMs,
          'inference_native_ms': sample.inferenceNativeMs,
          'postprocess_ms': sample.postprocessMs,
          'end_to_end_ms': sample.endToEndMs,
          'model_load_ms': pendingEvent != null ? built.loadMs : null,
          'loop_overhead_ms': lo.elapsedMicroseconds / 1000.0,
          'kb_expected_ms': priors[cfg.id],
          'pss_mb': pss,
          'thermal_status': thermal,
          'bg_cpu_pct': bgCpu,
          'battery_temp_c': batteryTemp,
          'output_digest': digest,
          'adaptation_event': pendingEvent,
          'drift_detected_at': pendingDrift,
          'envelope_violation': env == null
              ? null
              : {...env.toJson(), 'kb_check': env.kbCheck, 'uncertainty_attribution': outcome.envelopeSources},
          // 1.2 single injection (legacy analysis) + 1.3 list, one entry per active factor
          'injection': injections.length == 1 ? Map<String, dynamic>.from(injections.values.single) : null,
          'injections': [for (final v in injections.values) Map<String, dynamic>.from(v)],
          'requirement_violated': bound == null ? null : sample.endToEndMs > bound,
          'runtime_fingerprint': fp.toJson(),
        });
        pendingEvent = null;
        pendingDrift = null;

        // -------- Execute (between iterations; cost reported on the next record)
        if (decision != null) {
          final from = built;
          if (decision.to.needsRebuildFrom(from.config)) {
            try {
              built = await _build(modelSpec, decision.to, libFp, threadOverride);
              from.interpreter.close();
              selector.recordSwitchCost(decision.to, built.loadMs);
              pendingEvent = _event(decision, built.loadMs, lastSources);
            } catch (e) {
              onLog?.call('[EXECUTE] ${decision.to} failed: $e');
              selector.markInfeasible(decision.to, 'build_failed');
              selector.force(from.config, decision.reason);
              pendingEvent = _event(Decision(decision.to, from.config, decision.reason, 0), 0);
            }
          } else {
            built = _Built(from.interpreter, decision.to, from.effectiveThreads, 0, from.fingerprint);
            pendingEvent = _event(decision, 0, lastSources);
          }
          loop.onSwitchExecuted();
          cpuMark = ProcProbe.cpuTimeMs();
          wallMark.reset();
        }
        await Future<void>.delayed(Duration.zero);
      }
    } finally {
      energy?.stop();
      if (factors.load) await PlatformBridge.stopStress();
      built.interpreter.close();
    }
    final f = await writer.flush();
    onLog?.call('[EXPORT] ${f.path}');
    return f;
  }

  /// Idle-app energy baseline (ADR-0014): load the model in one fixed configuration, run no
  /// inference, and sample the battery for `energy.idle_baseline_seconds`. Records use
  /// `phase: idle`, controller `fixed` and scenario `steady`. The baseline is reported next to
  /// energy per inference, never silently subtracted.
  Future<File> _idleBaseline(
      RunSpec spec, AdaptiveModelSpec modelSpec, Map<String, String> modelSha, RuntimeFingerprint libFp, RecordWriter writer) async {
    if (spec.configId == null) throw ArgumentError('idle mode needs --es config_id');
    if (spec.controller != 'fixed' || spec.scenario != 'steady') {
      throw ArgumentError('idle mode records controller=fixed, scenario=steady');
    }
    await _waitCool();
    final config = AdaptiveConfig.parse(spec.configId!);
    final built = await _build(modelSpec, config, libFp, null);
    final sampler = _EnergySampler(
      params.energySampleMs,
      writer,
      () => {
        'model_sha256': modelSha[config.precision],
        'precision': config.precision,
        'delegate': config.delegate,
        'threads': config.delegate == 'cpu' ? config.threads : -1,
        'config_id': config.id,
        'preprocess_path': config.preprocessPath.name,
        'runtime_fingerprint': built.fingerprint.toJson(),
      },
      phase: 'idle',
    );
    onLog?.call('[IDLE] ${config.id}: ${params.idleBaselineSeconds} s, no inference');
    sampler.start();
    try {
      await Future<void>.delayed(Duration(seconds: params.idleBaselineSeconds));
    } finally {
      sampler.stop();
      built.interpreter.close();
    }
    final f = await writer.flush();
    onLog?.call('[EXPORT] ${f.path}');
    return f;
  }

  /// SHA-256 of every model file of [model], checked against the registered hash (contract §1). A hash that
  /// is not registered yet (Phase 2 before the author's export lock) is allowed in dev runs only. Returns the
  /// measured hashes, which are what the records carry.
  Future<Map<String, String>> _verifyModelFiles(AdaptiveModelSpec model) async {
    final out = <String, String>{};
    for (final p in model.precisions) {
      final file = model.fileFor(p);
      final ByteData bd;
      try {
        bd = await rootBundle.load(file);
      } catch (e) {
        throw StateError('Model asset $file missing: run models/scripts/stage_phase2_assets.py and rebuild ($e)');
      }
      final actual = sha256.convert(bd.buffer.asUint8List(bd.offsetInBytes, bd.lengthInBytes)).toString();
      final expected = model.sha256[p];
      if (expected == null) {
        if (!params.dev) {
          throw StateError('SHA-256 of $file is not registered (models/manifest-phase2.yaml → benchkit export-protocol)');
        }
        onLog?.call('[MODEL] $file sha256 $actual (not registered yet; dev run)');
      } else if (expected.toLowerCase() != actual) {
        throw StateError('Model SHA-256 mismatch for $file: expected $expected, got $actual (contract §1)');
      }
      out[p] = actual;
    }
    return out;
  }

  /// [sources] are written only for switches caused by an analyzed deviation (drift or fingerprint).
  Map<String, dynamic> _event(Decision d, double costMs, [List<String>? sources]) => {
        'from_config': d.from.id,
        'to_config': d.to.id,
        'reason': reasonToSchema(d.reason),
        'switch_cost_ms': costMs,
        'uncertainty_attribution':
            const {SwitchReason.drift, SwitchReason.fingerprintMismatch}.contains(d.reason) ? sources : null,
      };

  AdaptiveConfig _initialConfig(
      RunSpec spec, String deviceId, Map<String, double> priors, List<AdaptiveConfig> arms, String defaultPrecision) {
    final pluginDefault = AdaptiveConfig.pluginDefaultFor(defaultPrecision);
    switch (spec.controller) {
      case 'fixed':
        return AdaptiveConfig.parse(spec.configId!);
      case 'default':
        return pluginDefault;
      case 'best_static':
        final id = params.bestStatic(deviceId, spec.modelId);
        if (id == null && !params.dev) throw StateError('No best_static for $deviceId|${spec.modelId} in campaign.json');
        return AdaptiveConfig.parse(id ?? pluginDefault.id);
      case 'oracle':
        final s = params.oracleSchedule(deviceId, spec.modelId, spec.scenario);
        if (s.isEmpty && !params.dev) throw StateError('No oracle schedule for $deviceId|${spec.modelId}|${spec.scenario}');
        return s.isEmpty ? pluginDefault : AdaptiveConfig.parse(s.first.$2);
      default: // adaptive: start from the decision-matrix prior (best expected), else plugin defaults
        AdaptiveConfig? best;
        double bestMs = double.infinity;
        for (final c in arms) {
          final v = priors[c.id];
          if (v != null && v < bestMs && c.delegate != 'nnapi') {
            best = c;
            bestMs = v;
          }
        }
        return best ?? pluginDefault;
    }
  }

  /// Builds an interpreter for [c]. CPU threads are set via InterpreterOptions only (no explicit
  /// XNNPackDelegate: its options struct crashed in tflite_flutter 0.12.1, see ADR-0012); whether
  /// the requested threads are effective is checked by `threads_observed`.
  Future<_Built> _build(AdaptiveModelSpec model, AdaptiveConfig c, RuntimeFingerprint libFp, int? threadOverride) async {
    if (c.delegate == 'nnapi') throw UnsupportedError('NNAPI not exposed by tflite_flutter 0.12.1');
    final threadsBefore = ProcProbe.threadCount();
    final sw = Stopwatch()..start();
    Interpreter interpreter;
    int? effective;
    final path = model.fileFor(c.precision);
    if (c.isPluginDefault && threadOverride == null) {
      interpreter = await Interpreter.fromAsset(path);
    } else {
      final options = InterpreterOptions();
      if (c.delegate == 'cpu') {
        effective = threadOverride ?? (c.threads == -1 ? null : c.threads);
        if (effective != null) options.threads = effective;
      } else if (c.delegate == 'gpu') {
        options.addDelegate(GpuDelegateV2(options: GpuDelegateOptionsV2(isPrecisionLossAllowed: c.precision == 'int8')));
      }
      interpreter = await Interpreter.fromAsset(path, options: options);
    }
    sw.stop();
    final quant = model.uint8Quant[c.precision];
    if (quant != null) {
      // The uint8 input gets raw pixel bytes; that is right only for the quantisation recorded in the manifest.
      final q = interpreter.getInputTensor(0).params;
      if (!quant.matches(q.scale, q.zeroPoint)) {
        interpreter.close();
        throw StateError('${model.id} ${c.precision}: input quantisation (scale ${q.scale}, zero point ${q.zeroPoint}) '
            'differs from $quant; raw-pixel input would be wrong (models/manifest-phase2.yaml)');
      }
    }
    final threadsAfter = ProcProbe.threadCount();
    final observed = (threadsBefore >= 0 && threadsAfter >= 0 && c.delegate == 'cpu') ? threadsAfter - threadsBefore + 1 : null;
    return _Built(
      interpreter,
      c,
      effective,
      sw.elapsedMicroseconds / 1000.0,
      libFp.withThreads(configured: c.delegate == 'cpu' ? c.threads : null, observed: observed),
      threadsBefore: c.delegate == 'cpu' ? threadsBefore : -1,
    );
  }

  Future<void> _waitCool() async {
    var t = await SystemMetrics.getThermalStatus();
    var n = 0;
    while (t != 'none' && t != 'light' && n < 60) {
      await Future<void>.delayed(const Duration(seconds: 5));
      t = await SystemMetrics.getThermalStatus();
      n++;
    }
  }

  /// Heat factor (protocol `factors.heat`, ADR-0019): CPU burn in the :stress process until the target, then
  /// the run starts. API >= 29: thermal status at or above `target_thermal_status`. API < 29 (thermal status is
  /// always "none" there, dev test 2026-12-02): battery temperature >= `target_battery_temp_c`; while that is
  /// TBD (dev runs) the burn runs the full `preheat_max_seconds`. Returns the injection detail: how the preheat
  /// ended and the battery temperature every 60 s (`curve`), from which the API < 29 target is fixed.
  Future<String> _preheat(int cores) async {
    final api = await SystemMetrics.getApiLevel();
    final useStatus = api >= 29;
    final target = params.heatTargetBatteryTempC;
    final t0 = (await PlatformBridge.battery()).tempC;
    final curve = <String>['0:${t0 ?? 'na'}'];
    final threads = resolveStressThreads(params.heatPreheatThreads,
        presentCores: cores, fallback: math.max(params.stressThreads, 4));
    await PlatformBridge.startStress(threads);
    final sw = Stopwatch()..start();
    var ended = 'timeout';
    var nextMark = 60;
    var status = 'none';
    while (sw.elapsed.inSeconds < params.preheatMaxSeconds) {
      final temp = (await PlatformBridge.battery()).tempC;
      if (useStatus) status = await SystemMetrics.getThermalStatus();
      if (sw.elapsed.inSeconds >= nextMark) {
        curve.add('${sw.elapsed.inSeconds}:${temp ?? 'na'}');
        nextMark += 60;
        // Progress line every 60 s: the runner (benchkit) sees the app alive during a long silent preheat.
        final st = await PlatformBridge.stressStatus();
        onLog?.call('[PREHEAT] ${sw.elapsed.inSeconds} s battery ${temp ?? 'na'} C thermal $status '
            'duty ${st?.duty.toStringAsFixed(2) ?? 'na'}');
      }
      if (useStatus) {
        if (thermalAtOrAbove(status, params.heatTargetThermalStatus)) {
          ended = status;
          break;
        }
      } else if (target != null && temp != null && temp >= target) {
        ended = 'battery>=${target}C';
        break;
      }
      await Future<void>.delayed(const Duration(seconds: 5));
    }
    final dose = await PlatformBridge.stressStatus();
    await PlatformBridge.stopStress();
    final t1 = (await PlatformBridge.battery()).tempC;
    return 'preheated ${sw.elapsed.inSeconds} s, ended: $ended, api $api, battery ${t0 ?? 'na'} -> ${t1 ?? 'na'} C, '
        'threads $threads of $cores cores, duty ${dose?.duty.toStringAsFixed(2) ?? 'na'}, curve ${curve.join(' ')}';
  }
}

/// Energy sampling for unplugged energy runs (ADR-0014): current × voltage integrated per window,
/// plus charge-counter delta. One `phase: energy` record per sample (`phase: idle` for the baseline).
class _EnergySampler {
  final int intervalMs;
  final RecordWriter writer;
  final String phase;
  Timer? _timer;
  int _i = 0;
  BatterySample? _last;
  final Stopwatch _sw = Stopwatch();

  /// Fields of the configuration active at sampling time (schema 1.2 requires them).
  final Map<String, dynamic> Function() context;

  _EnergySampler(this.intervalMs, this.writer, this.context, {this.phase = 'energy'});

  void start() {
    _sw.start();
    _timer = Timer.periodic(Duration(milliseconds: intervalMs), (_) => _sample());
  }

  Future<void> _sample() async {
    final s = await PlatformBridge.battery();
    final dtMs = _sw.elapsedMicroseconds / 1000.0;
    _sw.reset();
    double? mj;
    if (s.currentUa != null && s.voltageMv != null) {
      // |I| (A) × V (V) × t (s) = J; × 1000 = mJ. Sign convention varies by vendor: magnitude used, probe documents it.
      mj = (s.currentUa!.abs() / 1e6) * (s.voltageMv! / 1e3) * (dtMs / 1e3) * 1e3;
    }
    final dq = (_last?.chargeCounterUah != null && s.chargeCounterUah != null)
        ? (s.chargeCounterUah! - _last!.chargeCounterUah!).toDouble()
        : null;
    writer.add({
      ...context(),
      'phase': phase,
      'iteration': _i++,
      'input_index': 0,
      'status': 'ok',
      'current_ua': s.currentUa?.toDouble(),
      'voltage_mv': s.voltageMv?.toDouble(),
      'charge_counter_uah': s.chargeCounterUah?.toDouble(),
      'charge_uah_delta': dq,
      'energy_mj': mj,
      'energy_method': mj != null ? 'current_voltage' : (dq != null ? 'charge_counter' : 'none'),
      'energy_sample_interval_ms': dtMs,
      'is_charging': s.charging,
    });
    _last = s;
  }

  void stop() => _timer?.cancel();
}
