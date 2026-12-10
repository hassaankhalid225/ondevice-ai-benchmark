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
                        val i = Intent(activity, StressService::class.java)
                            .putExtra("threads", call.argument<Int>("threads") ?: 2)
                        activity.startService(i)
                        result.success(true)
                    }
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
     * Native pre-processing path, algorithm-identical to apps/android_native_bench
     * Classification/DetectionTask: decode -> createScaledBitmap(filter=true) -> NHWC RGB.
     * Element rule by `encoding` (same four rules as the Dart `InputEncoding`):
     * float01: v / 255f (Phase 1), int8c: v - 128 (Phase 1 int8), float255: v as float (Phase 2 MobileNetV3 fp32),
     * uint8: the raw byte v (Phase 2 uint8 inputs). Input bytes are already in memory (t0 parity with the Dart path).
     */
    fun preprocessImage(bytes: ByteArray, size: Int, encoding: String): Map<String, Any> {
        val t0 = SystemClock.elapsedRealtimeNanos()
        val bitmap = BitmapFactory.decodeByteArray(bytes, 0, bytes.size)
        val decodeMs = (SystemClock.elapsedRealtimeNanos() - t0) / 1e6
        val resized = Bitmap.createScaledBitmap(bitmap, size, size, true)
        val px = IntArray(size * size)
        resized.getPixels(px, 0, size, 0, 0, size, size)
        val tensor: Any = when (encoding) {
            "int8c", "uint8" -> {
                val shift = if (encoding == "int8c") 128 else 0
                val out = ByteArray(size * size * 3)
                var i = 0
                for (p in px) {
                    out[i++] = (((p shr 16) and 0xFF) - shift).toByte()
                    out[i++] = (((p shr 8) and 0xFF) - shift).toByte()
                    out[i++] = ((p and 0xFF) - shift).toByte()
                }
                out
            }
            "float01", "float255" -> {
                val div = if (encoding == "float01") 255.0f else 1.0f
                val out = FloatArray(size * size * 3)
                var i = 0
                for (p in px) {
                    out[i++] = ((p shr 16) and 0xFF) / div
                    out[i++] = ((p shr 8) and 0xFF) / div
                    out[i++] = (p and 0xFF) / div
                }
                out
            }
            else -> throw IllegalArgumentException("unknown input encoding: $encoding")
        }
        if (resized !== bitmap) resized.recycle()
        bitmap.recycle()
        return mapOf("tensor" to tensor, "decodeMs" to decodeMs)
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
