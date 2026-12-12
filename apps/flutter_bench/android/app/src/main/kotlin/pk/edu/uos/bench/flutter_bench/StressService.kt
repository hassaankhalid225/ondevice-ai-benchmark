package pk.edu.uos.bench.flutter_bench

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.IBinder
import android.os.SystemClock
import java.io.File
import java.util.concurrent.atomic.AtomicLongArray
import kotlin.concurrent.thread

/**
 * CPU stressor for the Phase 2 load factor and the heat preheat (protocol `factors.load` / `factors.heat`).
 * Runs in its own process (`:stress`, see AndroidManifest) so its CPU time is not counted as the app's own;
 * N busy threads until stopped.
 *
 * ADR-0022: it runs as a **foreground service**. As a plain started service its process could be put in a
 * background scheduling group; in the 2026-12-12 dev test (Smart 7) four threads burned for 900 s without the
 * battery warming and load slowed only the 4-thread configuration, which is what a stressor confined to a few
 * cores or a small CPU share would do. Each worker also measures its own CPU time, and the service writes the
 * delivered dose to [STATUS_FILE] (`duty` = CPU time / wall time per thread, 1.0 = one fully busy core per
 * thread), so every run records how much load it actually got.
 */
class StressService : Service() {
    @Volatile private var running = false
    private val workers = mutableListOf<Thread>()
    private var cpuMs = AtomicLongArray(0)
    private var startWall = 0L

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        goForeground()
        if (!running) {
            running = true
            val n = intent?.getIntExtra("threads", 2) ?: 2
            cpuMs = AtomicLongArray(n)
            startWall = SystemClock.elapsedRealtime()
            val cpuStart = LongArray(n)
            repeat(n) { k ->
                workers += thread(name = "stress-$k", isDaemon = true) {
                    cpuStart[k] = SystemClock.currentThreadTimeMillis()
                    var x = 0.0
                    var iter = 0
                    while (running) {
                        x += Math.sqrt(x + 1.0)
                        if (x > 1e12) x = 0.0
                        if (++iter and 0xFFFFF == 0) cpuMs.set(k, SystemClock.currentThreadTimeMillis() - cpuStart[k])
                    }
                    cpuMs.set(k, SystemClock.currentThreadTimeMillis() - cpuStart[k])
                }
            }
            thread(name = "stress-status", isDaemon = true) {
                while (running) {
                    writeStatus()
                    Thread.sleep(2000)
                }
            }
        }
        return START_NOT_STICKY
    }

    private fun goForeground() {
        val nm = getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        if (Build.VERSION.SDK_INT >= 26) {
            nm.createNotificationChannel(
                NotificationChannel(CHANNEL_ID, "Benchmark load generator", NotificationManager.IMPORTANCE_LOW)
            )
        }
        val n: Notification = (if (Build.VERSION.SDK_INT >= 26) Notification.Builder(this, CHANNEL_ID)
        else @Suppress("DEPRECATION") Notification.Builder(this))
            .setContentTitle("Benchmark load generator running")
            .setSmallIcon(android.R.drawable.stat_notify_sync)
            .setOngoing(true)
            .build()
        if (Build.VERSION.SDK_INT >= 34) {
            startForeground(NOTIFICATION_ID, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE)
        } else {
            startForeground(NOTIFICATION_ID, n)
        }
    }

    private fun writeStatus() {
        val wall = SystemClock.elapsedRealtime() - startWall
        val cpu = LongArray(cpuMs.length()) { cpuMs.get(it) }
        val duty = if (wall > 0 && cpu.isNotEmpty()) cpu.sum().toDouble() / cpu.size / wall else 0.0
        try {
            File(filesDir, STATUS_FILE).writeText(
                "threads=${cpu.size} wall_ms=$wall cpu_ms=${cpu.joinToString(",")} duty=${"%.3f".format(duty)}\n"
            )
        } catch (_: Exception) {
            // status is diagnostic only; a write failure must not stop the stressor
        }
    }

    override fun onDestroy() {
        running = false
        for (w in workers) w.join(200)
        writeStatus()
        workers.clear()
        if (Build.VERSION.SDK_INT >= 24) stopForeground(STOP_FOREGROUND_REMOVE)
        else @Suppress("DEPRECATION") stopForeground(true)
        super.onDestroy()
    }

    override fun onBind(intent: Intent?): IBinder? = null

    companion object {
        const val STATUS_FILE = "stress_status.txt"
        private const val CHANNEL_ID = "stress"
        private const val NOTIFICATION_ID = 7301
    }
}
