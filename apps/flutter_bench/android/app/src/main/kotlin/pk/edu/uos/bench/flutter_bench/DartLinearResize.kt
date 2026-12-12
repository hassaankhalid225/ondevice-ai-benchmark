package pk.edu.uos.bench.flutter_bench

/**
 * Bilinear resize for the native pre-processing path (harness-contract §3, §7.2; ADR-0021).
 *
 * This is an exact port of `copyResize(src, width: size, height: size, interpolation: Interpolation.linear)`
 * from the Dart `image` package, version 4.12.0 (pinned in pubspec.lock): the uint8 fast path `_resizeLinear` /
 * `_linearRow` in `lib/src/transform/_resize_bytes.dart`. The Dart path calls that function, so both paths now run
 * the same resize and differ only in the JPEG decoder (BitmapFactory vs the `image` package decoder).
 *
 * Why not `Bitmap.createScaledBitmap(filter = true)`: Skia samples at pixel centres, src = (x + 0.5) * scale - 0.5,
 * while `copyResize` samples at src = x * scale. At the 640 -> 224 downscale of the Phase 2 COCO inputs that is
 * about one source pixel of shift, which made the Dart and native tensors differ by up to 220 levels and changed
 * the model output for 11-22 of 50 inputs (EXP-003 §10.3, 2026-12-12).
 *
 * The arithmetic is kept in the same order and in double precision as the Dart code, so both give the same
 * bytes for the same decoded pixels (checked against the Dart output for the 50 Phase 2 inputs, ADR-0021).
 * If the `image` package version changes, re-check this port.
 */
object DartLinearResize {
    /**
     * @param argb source pixels as returned by `Bitmap.getPixels` (0xAARRGGBB, opaque), row-major, [srcW] x [srcH]
     * @param size output width and height
     * @param out  receives size * size * 3 bytes, RGB, row-major (the Dart image's uint8 RGB buffer)
     */
    fun resize(argb: IntArray, srcW: Int, srcH: Int, size: Int, out: ByteArray) {
        require(argb.size >= srcW * srcH) { "argb too small" }
        require(out.size >= size * size * 3) { "out too small" }
        if (srcW == size && srcH == size) {
            // copyResize returns an unchanged clone when the size already matches.
            var o = 0
            for (i in 0 until size * size) {
                val p = argb[i]
                out[o++] = (p shr 16).toByte()
                out[o++] = (p shr 8).toByte()
                out[o++] = p.toByte()
            }
            return
        }
        val dx = srcW.toDouble() / size
        val dy = srcH.toDouble() / size
        val maxX = srcW - 1
        val maxY = srcH - 1
        val ixs = IntArray(size)
        val nxs = IntArray(size)
        val kxs = DoubleArray(size)
        for (x in 0 until size) {
            val fx = x * dx
            val ix = fx.toInt()
            kxs[x] = fx - ix
            ixs[x] = ix
            nxs[x] = (ix + 1).coerceIn(0, maxX)
        }
        var o = 0
        for (y in 0 until size) {
            val fy = y * dy
            val iy = fy.toInt()
            val ky = fy - iy
            val ny = (iy + 1).coerceIn(0, maxY)
            val row0 = iy * srcW
            val row1 = ny * srcW
            for (x in 0 until size) {
                val pcc = argb[row0 + ixs[x]]
                val pnc = argb[row0 + nxs[x]]
                val pcn = argb[row1 + ixs[x]]
                val pnn = argb[row1 + nxs[x]]
                val kx = kxs[x]
                var shift = 16
                while (shift >= 0) {
                    val icc = ((pcc shr shift) and 0xFF).toDouble()
                    val inc = ((pnc shr shift) and 0xFF).toDouble()
                    val icn = ((pcn shr shift) and 0xFF).toDouble()
                    val inn = ((pnn shr shift) and 0xFF).toDouble()
                    // Same expression and evaluation order as `_linearRow`; toInt truncates toward zero as in Dart,
                    // and toByte keeps the low 8 bits as a Uint8List store does.
                    out[o++] = (icc + kx * (inc - icc + ky * (icc + inn - icn - inc)) + ky * (icn - icc)).toInt().toByte()
                    shift -= 8
                }
            }
        }
    }
}
