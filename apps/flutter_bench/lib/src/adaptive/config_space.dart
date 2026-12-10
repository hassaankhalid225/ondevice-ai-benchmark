/// Phase 2 configuration space (protocol-adaptive.yaml `config_space`, ADR-0012).
///
/// config_id = `<delegate+threads>_<precision>_<preprocess>`, e.g. `cpu4_fp32_native`,
/// `gpu_int8_dart`, `cpudef_fp32_dart` (plugin defaults, `default` controller only).
library;

enum PreprocessPath { dart, native }

final RegExp configIdPattern = RegExp(r'^(cpu[124]|cpudef|gpu|nnapi)_(fp32|int8)_(dart|native)$');

class AdaptiveConfig {
  /// `cpu`, `gpu` or `nnapi`.
  final String delegate;

  /// CPU threads; `-1` = runtime/plugin default (`cpudef`). Ignored (0 in the id) for gpu/nnapi.
  final int threads;

  /// `fp32` or `int8`.
  final String precision;
  final PreprocessPath preprocessPath;

  const AdaptiveConfig({
    required this.delegate,
    required this.threads,
    required this.precision,
    required this.preprocessPath,
  });

  /// The `default` controller's configuration: plugin defaults, fp32, Dart pre-processing.
  static const AdaptiveConfig pluginDefault = AdaptiveConfig(
    delegate: 'cpu',
    threads: -1,
    precision: 'fp32',
    preprocessPath: PreprocessPath.dart,
  );

  /// Plugin defaults at [precision] (int8 for a model that exists only in int8, protocol `controllers.default`).
  static AdaptiveConfig pluginDefaultFor(String precision) => AdaptiveConfig(
        delegate: 'cpu',
        threads: -1,
        precision: precision,
        preprocessPath: PreprocessPath.dart,
      );

  bool get isPluginDefault => delegate == 'cpu' && threads == -1;

  String get id {
    final head = switch (delegate) {
      'cpu' => threads == -1 ? 'cpudef' : 'cpu$threads',
      _ => delegate,
    };
    return '${head}_${precision}_${preprocessPath.name}';
  }

  static AdaptiveConfig parse(String id) {
    final m = configIdPattern.firstMatch(id);
    if (m == null) throw FormatException('Invalid config_id: $id');
    final head = m.group(1)!;
    final delegate = head.startsWith('cpu') ? 'cpu' : head;
    final threads = head == 'cpudef'
        ? -1
        : head.startsWith('cpu')
            ? int.parse(head.substring(3))
            : 0;
    return AdaptiveConfig(
      delegate: delegate,
      threads: threads,
      precision: m.group(2)!,
      preprocessPath: PreprocessPath.values.byName(m.group(3)!),
    );
  }

  /// True if moving from [other] to this config needs a new interpreter
  /// (delegate, threads or precision differ). Changing only the pre-processing path does not.
  bool needsRebuildFrom(AdaptiveConfig other) =>
      delegate != other.delegate || threads != other.threads || precision != other.precision;

  AdaptiveConfig withThreads(int t) =>
      AdaptiveConfig(delegate: delegate, threads: t, precision: precision, preprocessPath: preprocessPath);

  @override
  bool operator ==(Object other) => other is AdaptiveConfig && other.id == id;

  @override
  int get hashCode => id.hashCode;

  @override
  String toString() => id;
}

/// Enumerates the configuration space for one model (before the on-device feasibility probe).
List<AdaptiveConfig> enumerateConfigSpace({
  required bool vision,
  List<String> delegates = const ['cpu', 'gpu', 'nnapi'],
  List<int> threads = const [1, 2, 4],
  List<String> precisions = const ['fp32', 'int8'],
}) {
  final paths = vision ? PreprocessPath.values : const [PreprocessPath.dart];
  final out = <AdaptiveConfig>[];
  for (final d in delegates) {
    final ts = d == 'cpu' ? threads : const [0];
    for (final t in ts) {
      for (final p in precisions) {
        for (final path in paths) {
          out.add(AdaptiveConfig(delegate: d, threads: t, precision: p, preprocessPath: path));
        }
      }
    }
  }
  return out;
}
