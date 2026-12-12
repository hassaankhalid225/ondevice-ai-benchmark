package pk.edu.uos.bench.flutter_bench

import android.app.Activity
import android.content.Intent
import android.content.IntentFilter
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.os.BatteryManager
import android.os.Build
import android.os.SystemClock
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel
import java.io.File
import java.io.InputStream
import java.security.MessageDigest
import java.util.zip.ZipFile

/**
 * Phase 2 adaptive-mode channel `pk.edu.uos.bench/adaptive` (harness-contract §7).
 * Benchmark-mode channel `pk.edu.uos.bench/metrics` in MainActivity is unchanged.
 */
object AdaptiveChannels {
    private const val CHANNEL = "pk.edu.uos.bench/adaptive"
    private var lastTotal = -1L
    private var lastIdle = -1L
    private var lastOwnCpuMs = -1L

    fun register(activity: Activity, engine: FlutterEngine) {
        MethodChannel(engine.dartExecutor.binaryMessenger, CHANNEL).setMethodCallHandler { call, result ->
            try {
                when (call.method) {
                    "preprocessImage" -> result.success(
                        preprocessImage(
                            call.argument<ByteArray>("bytes")!!,
                            call.argument<Int>("size")!!,
                            call.argument<String>("encoding")
                                ?: if (call.argument<Boolean>("int8") == true) "int8c" else "float01"
                        )
                    )
                    "runtimeLibInfo" -> result.success(runtimeLibInfo(activity))
                    "battery" -> result.success(battery(activity))
                    "otherProcessCpuPct" -> result.success(otherProcessCpuPct())
                    "startStress" -> {
                        File(activity.filesDir, StressService.STATUS_FILE).delete() // no stale dose from a previous run
                        val i = Intent(activity, StressService::class.java)
                            .putExtra("threads", call.argument<Int>("threads") ?: 2)
                        if (Build.VERSION.SDK_INT >= 26) activity.startForegroundService(i) else activity.startService(i)
                        result.success(true)
                    }
                    // Delivered stressor dose written by StressService (ADR-0022), or null before its first write.
                    "stressStatus" -> result.success(stressStatus(activity))
                    "presentCores" -> result.success(presentCores())
                    "stopStress" -> {
                        activity.stopService(Intent(activity, StressService::class.java))
                        result.success(true)
                    }
                    "extras" -> {
                        val b = activity.intent.extras
                        val m = HashMap<String, Any?>()
                        b?.keySet()?.forEach { k ->
                            @Suppress("DEPRECATION")
                            val v = b.get(k)
                            if (v is String || v is Int || v is Boolean || v is Long || v is Double) m[k] = v
                        }
                        result.success(m)
                    }
                    else -> result.notImplemented()
                }
            } catch (e: Exception) {
                result.error("adaptive", e.message, null)
            }
        }
    }

    /**
     * Native pre-processing path (harness-contract §7.2, ADR-0021): BitmapFactory decode -> [DartLinearResize]
     * (an exact port of the Dart path's `copyResize` linear) -> NHWC RGB. Until ADR-0021 this used
     * createScaledBitmap(filter=true) like apps/android_native_bench, which samples at pixel centres and did not
     * match the Dart tensors (EXP-003 §10.3). The decoders still differ (libjpeg-turbo vs the `image` package).
     * Element rule by `encoding` (same four rules as the Dart `InputEncoding`, same arithmetic):
     * float01: v / 255 (Phase 1), int8c: v - 128 (Phase 1 int8), float255: v as float (Phase 2 MobileNetV3 fp32),
     * uint8: the raw byte v (Phase 2 uint8 inputs). Input bytes are already in memory (t0 parity with the Dart path).
     */
    fun preprocessImage(bytes: ByteArray, size: Int, encoding: String): Map<String, Any> {
        val t0 = SystemClock.elapsedRealtimeNanos()
        val opts = BitmapFactory.Options().apply { inPreferredConfig = Bitmap.Config.ARGB_8888 }
        val bitmap = BitmapFactory.decodeByteArray(bytes, 0, bytes.size, opts)
        val decodeMs = (SystemClock.elapsedRealtimeNanos() - t0) / 1e6
        val w = bitmap.width
        val h = bitmap.height
        val src = IntArray(w * h)
        bitmap.getPixels(src, 0, w, 0, 0, w, h)
        bitmap.recycle()
        val rgb = ByteArray(size * size * 3)
        DartLinearResize.resize(src, w, h, size, rgb)
        val n = rgb.size
        val tensor: Any = when (encoding) {
            "uint8" -> rgb
            "int8c" -> ByteArray(n) { i -> ((rgb[i].toInt() and 0xFF) - 128).toByte() }
            // Dart computes r / 255.0 in double and stores it in a Float32List: same rounding here.
            "float01" -> FloatArray(n) { i -> ((rgb[i].toInt() and 0xFF) / 255.0).toFloat() }
            "float255" -> FloatArray(n) { i -> (rgb[i].toInt() and 0xFF).toFloat() }
            else -> throw IllegalArgumentException("unknown input encoding: $encoding")
        }
        return mapOf("tensor" to tensor, "decodeMs" to decodeMs)
    }

    /** `threads`, `wallMs`, `cpuMs` (list), `duty` from the stressor's status file; null if absent. */
    private fun stressStatus(activity: Activity): Map<String, Any>? {
        val f = File(activity.filesDir, StressService.STATUS_FILE)
        if (!f.exists()) return null
        val kv = f.readText().trim().split(" ").mapNotNull { p ->
            val j = p.indexOf('=')
            if (j <= 0) null else p.substring(0, j) to p.substring(j + 1)
        }.toMap()
        return mapOf(
            "threads" to (kv["threads"]?.toIntOrNull() ?: 0),
            "wallMs" to (kv["wall_ms"]?.toLongOrNull() ?: 0L),
            "cpuMs" to (kv["cpu_ms"]?.split(",")?.mapNotNull { it.toLongOrNull() } ?: emptyList()),
            "duty" to (kv["duty"]?.toDoubleOrNull() ?: 0.0),
        )
    }

    /**
     * Number of CPU cores the kernel reports as present (`/sys/devices/system/cpu/present`, e.g. "0-7"), which
     * does not change when cores are hot-unplugged; falls back to availableProcessors (ADR-0022 load dose).
     */
    private fun presentCores(): Int {
        try {
            val txt = File("/sys/devices/system/cpu/present").readText().trim()
            var n = 0
            for (part in txt.split(",")) {
                val r = part.split("-")
                n += if (r.size == 2) r[1].toInt() - r[0].toInt() + 1 else 1
            }
            if (n > 0) return n
        } catch (_: Exception) {
        }
        return Runtime.getRuntime().availableProcessors()
    }

    /** Path + SHA-256 of the loaded LiteRT library (extracted file, or the APK zip entry). */
    private fun runtimeLibInfo(activity: Activity): Map<String, String?> {
        val name = "libtensorflowlite_jni.so"
        val info = activity.applicationInfo
        val f = File(info.nativeLibraryDir, name)
        if (f.exists()) return mapOf("path" to f.absolutePath, "sha256" to sha256(f.inputStream()))
        val apks = listOf(info.sourceDir) + (info.splitSourceDirs?.toList() ?: emptyList())
        for (apk in apks) {
            ZipFile(apk).use { zip ->
                for (abi in Build.SUPPORTED_ABIS) {
                    val e = zip.getEntry("lib/$abi/$name") ?: continue
                    return mapOf("path" to "$apk!/lib/$abi/$name", "sha256" to sha256(zip.getInputStream(e)))
                }
            }
        }
        return mapOf("path" to null, "sha256" to null)
    }

    private fun sha256(input: InputStream): String {
        val md = MessageDigest.getInstance("SHA-256")
        input.use { s ->
            val buf = ByteArray(1 shl 16)
            while (true) {
                val n = s.read(buf)
                if (n <= 0) break
                md.update(buf, 0, n)
            }
        }
        return md.digest().joinToString("") { "%02x".format(it) }
    }

    private fun battery(activity: Activity): Map<String, Any?> {
        val bm = activity.getSystemService(Activity.BATTERY_SERVICE) as BatteryManager
        val sticky = activity.registerReceiver(null, IntentFilter(Intent.ACTION_BATTERY_CHANGED))
        val current = bm.getIntProperty(BatteryManager.BATTERY_PROPERTY_CURRENT_NOW)
        val charge = bm.getIntProperty(BatteryManager.BATTERY_PROPERTY_CHARGE_COUNTER)
        val voltage = sticky?.getIntExtra(BatteryManager.EXTRA_VOLTAGE, -1) ?: -1
        val plugged = (sticky?.getIntExtra(BatteryManager.EXTRA_PLUGGED, 0) ?: 0) != 0
        // tenths of a degree C; available on every API level, unlike PowerManager thermal status (API 29+)
        val temp = sticky?.getIntExtra(BatteryManager.EXTRA_TEMPERATURE, Int.MIN_VALUE) ?: Int.MIN_VALUE
        return mapOf(
            "currentUa" to if (current == Int.MIN_VALUE) null else current,
            "chargeCounterUah" to if (charge == Int.MIN_VALUE || charge <= 0) null else charge,
            "voltageMv" to if (voltage <= 0) null else voltage,
            "charging" to plugged,
            "tempC" to if (temp == Int.MIN_VALUE) null else temp / 10.0
        )
    }

    /**
     * CPU load of all other processes (%) from /proc/stat minus this process. Returns null where
     * /proc/stat is not readable (restricted for apps on many Android 8+ builds).
     */
    private fun otherProcessCpuPct(): Double? {
        return try {
            val f = File("/proc/stat").bufferedReader().use { it.readLine() }.trim().split("\\s+".toRegex()).drop(1)
                .map { it.toLong() }
            val idle = f[3] + f.getOrElse(4) { 0L }
            val total = f.sum()
            val own = readOwnCpuMs()
            val res = if (lastTotal >= 0 && total > lastTotal) {
                val dTotal = (total - lastTotal).toDouble()
                val dBusy = dTotal - (idle - lastIdle)
                val dOwnTicks = (own - lastOwnCpuMs) / 10.0
                (((dBusy - dOwnTicks) / dTotal) * 100.0 * Runtime.getRuntime().availableProcessors()).coerceAtLeast(0.0)
            } else null
            lastTotal = total; lastIdle = idle; lastOwnCpuMs = own
            res
        } catch (e: Exception) {
            null
        }
    }

    private fun readOwnCpuMs(): Long {
        val s = File("/proc/self/stat").readText()
        val rest = s.substring(s.lastIndexOf(')') + 2).split(" ")
        return (rest[11].toLong() + rest[12].toLong()) * 10L
    }
}
