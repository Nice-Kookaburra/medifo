
import 'package:flutter/material.dart';

import 'screens/main_screen.dart';
import 'screens/shared_reel_screen.dart';
import 'services/share_service.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(const MedifoApp());
}

class MedifoApp extends StatefulWidget {
  const MedifoApp({super.key});

  @override
  State<MedifoApp> createState() => _MedifoAppState();
}

class _MedifoAppState extends State<MedifoApp> {
  final GlobalKey<NavigatorState> navigatorKey =
      GlobalKey<NavigatorState>();

  String? _lastReelUrl;

  @override
  void initState() {
    super.initState();

    // Receive links while Medifo is already running.
    ShareService.listen(_openSharedReel);

    // Receive links that launched Medifo.
    _checkInitialShare();
  }

  Future<void> _checkInitialShare() async {
    try {
      final url = await ShareService.getInitialShare();

      if (url != null) {
        _openSharedReel(url);
      }
    } catch (e) {
      debugPrint('Failed to read initial share: $e');
    }
  }

  void _openSharedReel(String url) {
    if (_lastReelUrl == url) return;

    _lastReelUrl = url;

    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;

      final navigator = navigatorKey.currentState;
      if (navigator == null) return;

      navigator.push(
        MaterialPageRoute(
          builder: (_) => SharedReelScreen(
            reelUrl: url,
          ),
        ),
      ).then((_) {
        if (mounted && _lastReelUrl == url) {
          _lastReelUrl = null;
        }
      });
    });
  }

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      navigatorKey: navigatorKey,
      title: 'Medifo',
      debugShowCheckedModeBanner: false,
      scrollBehavior: const MaterialScrollBehavior().copyWith(
        overscroll: false,
      ),
      theme: ThemeData(
        useMaterial3: true,
        colorScheme: ColorScheme.fromSeed(
          seedColor: const Color(0xFF087F8C),
        ),
        scaffoldBackgroundColor: const Color(0xFFF6F9FA),
      ),
      home: const MainScreen(),
    );
  }
}
