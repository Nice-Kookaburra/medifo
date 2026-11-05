
import 'package:flutter/material.dart';
import 'screens/main_screen.dart';

void main() {
  runApp(const MedifoApp());
}

class MedifoApp extends StatelessWidget {
  const MedifoApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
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
