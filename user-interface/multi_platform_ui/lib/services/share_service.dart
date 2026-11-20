
import 'package:flutter/services.dart';

class ShareService {
  static const MethodChannel _channel =
      MethodChannel('supplifo/share');

  static const String reelPattern =
      r'https?://(?:www\.)?instagram\.com/reel/[^\s?#/]+';

  static String? extractReelUrl(String text) {
    final match = RegExp(
      reelPattern,
      caseSensitive: false,
    ).firstMatch(text);

    return match?.group(0);
  }

  static Future<String?> getInitialShare() async {
    final text = await _channel.invokeMethod<String>(
      'getInitialSharedText',
    );

    if (text == null) return null;

    return extractReelUrl(text);
  }

  static void listen(
    void Function(String url) onReelReceived,
  ) {
    _channel.setMethodCallHandler((call) async {
      if (call.method != 'onSharedText') return;

      final text = call.arguments as String?;
      if (text == null) return;

      final url = extractReelUrl(text);

      if (url != null) {
        onReelReceived(url);
      }
    });
  }
}
