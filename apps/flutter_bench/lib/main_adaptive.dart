// Phase 2 adaptive-mode entry point (harness-contract §7). Benchmark mode (lib/main.dart) is unchanged.
//
// Build:  flutter build apk --release -t lib/main_adaptive.dart
// Launch: adb shell am start -n pk.edu.uos.bench.flutter_bench/.MainActivity \
//           --es mode run --es model efficientdet_lite0 --es controller interaction_aware --es scenario steady \
//           --ei session 1 --ez autorun true [--ez energy true] [--ez dev true]
//   P2-RQ1 factorial (fixed config, factor cell; ADR-0018):
//           --es mode factorial --es controller fixed --es config_id cpu4_fp32_dart --es scenario drift+heat
//   calibration: --es mode calibration --es controller fixed --es config_id cpu4_fp32_native --es scenario calibration
//   idle energy baseline (unplugged): --es mode idle --es controller fixed --es scenario steady --es config_id cpudef_fp32_dart
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import 'src/adaptive/adaptive_params.dart';
import 'src/adaptive/adaptive_runner.dart';
import 'src/adaptive/knowledge_base.dart';
import 'src/adaptive/platform_bridge.dart';
import 'src/metrics/system_metrics.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(const MaterialApp(debugShowCheckedModeBanner: false, home: AdaptivePage()));
}

class AdaptivePage extends StatefulWidget {
  const AdaptivePage({super.key});

  @override
  State<AdaptivePage> createState() => _AdaptivePageState();
}

class _AdaptivePageState extends State<AdaptivePage> {
  String _status = 'Adaptive mode: waiting for intent extras';

  @override
  void initState() {
    super.initState();
    _start();
  }

  void _log(String m) {
    SystemMetrics.log(m);
    debugPrint(m);
  }

  Future<void> _start() async {
    final x = await PlatformBridge.extras();
    if (x['autorun'] != true) return;
    final dev = x['dev'] == true;
    try {
      final params = await AdaptiveParams.load(dev: dev, mode: x['mode'] as String? ?? 'run');
      KnowledgeBase kb = KnowledgeBase.empty;
      try {
        kb = KnowledgeBase.fromJsonString(await rootBundle.loadString('assets/kb/knowledge_base.json'));
      } catch (e) {
        if (!dev) rethrow;
        _log('[KB] none bundled (dev run): $e');
      }
      final spec = RunSpec(
        mode: x['mode'] as String? ?? 'run',
        modelId: x['model'] as String? ?? 'efficientdet_lite0',
        controller: x['controller'] as String? ?? 'interaction_aware',
        scenario: x['scenario'] as String? ?? 'steady',
        configId: x['config_id'] as String?,
        session: (x['session'] as int?) ?? 1,
        energy: x['energy'] == true,
      );
      setState(() => _status = 'Running ${spec.modelId} ${spec.controller}/${spec.scenario} s${spec.session}');
      final f = await AdaptiveRunner(params: params, kb: kb, onLog: _log).run(spec);
      _log('[DONE] ${f.path}');
    } catch (e) {
      _log('[ERROR] $e');
    }
    await SystemMetrics.finish();
  }

  // Static screen only (no animations): contract §2.
  @override
  Widget build(BuildContext context) => Scaffold(body: Center(child: Text(_status)));
}
