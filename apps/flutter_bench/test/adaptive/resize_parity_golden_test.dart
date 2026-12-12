// Guards the Dart side of the Dart/native resize parity (harness-contract §7.2, ADR-0021).
//
// The native path (android/.../DartLinearResize.kt) is a port of `copyResize(..., Interpolation.linear)` from the
// `image` package 4.12.0. Its JVM unit test (android/app/src/test/.../DartLinearResizeTest.kt) checks the same
// SHA-256 values for the same synthetic pattern. If this test fails after a package upgrade, the port no longer
// matches: re-check DartLinearResize.kt before collecting data. Synthetic pixel pattern only (no real inputs).
import 'package:crypto/crypto.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:image/image.dart' as img_lib;

/// 37 x 29 synthetic pattern with sharp steps (also built in DartLinearResizeTest.kt).
img_lib.Image syntheticPattern() {
  final im = img_lib.Image(width: 37, height: 29);
  for (var y = 0; y < 29; y++) {
    for (var x = 0; x < 37; x++) {
      im.setPixelRgb(x, y, (x * 37 + y * 11) % 256, (x * 5 + y * 53) % 256, (x * x + y * y) % 256);
    }
  }
  return im;
}

const goldenSha256 = {
  11: 'eede3976a85b0930b387b00d08f160b34c06106ab4655eadcbc922e0881641eb', // downscale
  50: '18559da7ad03d480fb16e0ce793822ea81e031005535c51145879d7f8e22a968', // upscale
};

void main() {
  for (final entry in goldenSha256.entries) {
    test('copyResize linear to ${entry.key}x${entry.key} matches the golden shared with the Kotlin port', () {
      final r = img_lib.copyResize(syntheticPattern(),
          width: entry.key, height: entry.key, interpolation: img_lib.Interpolation.linear);
      final bytes = r.getBytes(order: img_lib.ChannelOrder.rgb);
      expect(bytes.length, entry.key * entry.key * 3);
      expect(sha256.convert(bytes).toString(), entry.value);
    });
  }
}
