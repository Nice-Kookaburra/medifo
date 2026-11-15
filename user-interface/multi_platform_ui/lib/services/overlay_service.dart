
import 'package:flutter/services.dart';

class OverlayService {
  static const MethodChannel _channel =
      MethodChannel('medifo/overlay');

  static Future<bool> start() async {
    return await _channel.invokeMethod<bool>(
          'startOverlay',
        ) ??
        false;
  }

  static Future<void> stop() async {
    await _channel.invokeMethod('stopOverlay');
  }
}
