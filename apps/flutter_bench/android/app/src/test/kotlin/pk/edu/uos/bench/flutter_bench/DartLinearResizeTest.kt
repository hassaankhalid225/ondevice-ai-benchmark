package pk.edu.uos.bench.flutter_bench

import java.security.MessageDigest
import org.junit.Assert.assertEquals
import org.junit.Test

/**
 * JVM check that [DartLinearResize] gives the same bytes as the Dart `image` package's copyResize (linear),
 * ADR-0021. The SHA-256 values come from the Dart side (test/adaptive/resize_parity_golden_test.dart), for the
 * same synthetic pattern. Run: `cd apps/flutter_bench/android && ./gradlew :app:testReleaseUnitTest`.
 */
class DartLinearResizeTest {
    private val w = 37
    private val h = 29

    private fun pattern(): IntArray = IntArray(w * h) { i ->
        val x = i % w
        val y = i / w
        val r = (x * 37 + y * 11) % 256
        val g = (x * 5 + y * 53) % 256
        val b = (x * x + y * y) % 256
        (0xFF shl 24) or (r shl 16) or (g shl 8) or b
    }

    private fun sha256Hex(b: ByteArray): String =
        MessageDigest.getInstance("SHA-256").digest(b).joinToString("") { "%02x".format(it) }

    private fun resized(size: Int): ByteArray =
        ByteArray(size * size * 3).also { DartLinearResize.resize(pattern(), w, h, size, it) }

    @Test
    fun downscaleMatchesDartGolden() =
        assertEquals("eede3976a85b0930b387b00d08f160b34c06106ab4655eadcbc922e0881641eb", sha256Hex(resized(11)))

    @Test
    fun upscaleMatchesDartGolden() =
        assertEquals("18559da7ad03d480fb16e0ce793822ea81e031005535c51145879d7f8e22a968", sha256Hex(resized(50)))

    @Test
    fun sameSizeIsACopy() {
        val src = pattern()
        val out = ByteArray(w * w * 3)
        val square = IntArray(w * w) { src[it % src.size] }
        DartLinearResize.resize(square, w, w, w, out)
        for (i in 0 until w * w) {
            assertEquals((square[i] shr 16) and 0xFF, out[3 * i].toInt() and 0xFF)
            assertEquals((square[i] shr 8) and 0xFF, out[3 * i + 1].toInt() and 0xFF)
            assertEquals(square[i] and 0xFF, out[3 * i + 2].toInt() and 0xFF)
        }
    }
}
