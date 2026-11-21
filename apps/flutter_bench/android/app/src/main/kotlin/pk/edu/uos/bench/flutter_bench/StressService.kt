package pk.edu.uos.bench.flutter_bench

import android.app.Service
import android.content.Intent
import android.os.IBinder
import kotlin.concurrent.thread

/**
 * Background-load stressor for the Phase 2 `background_load` and `thermal` scenarios.
 * Runs in its own process (`:stress`, see AndroidManifest) so its CPU time is not counted as
 * the app's own; N busy threads until stopped.
 */
class StressService : Service() {
    @Volatile private var running = false
    private val workers = mutableListOf<Thread>()

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (!running) {
            running = true
            val n = intent?.getIntExtra("threads", 2) ?: 2
            repeat(n) {
                workers += thread(name = "stress-$it", isDaemon = true) {
                    var x = 0.0
                    while (running) {
                        x += Math.sqrt(x + 1.0)
                        if (x > 1e12) x = 0.0
                    }
                }
            }
        }
        return START_NOT_STICKY
    }

    override fun onDestroy() {
        running = false
        workers.clear()
        super.onDestroy()
    }

    override fun onBind(intent: Intent?): IBinder? = null
}
