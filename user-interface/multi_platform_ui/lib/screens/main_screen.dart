
import 'package:flutter/material.dart';

import 'home_screen.dart';
import 'history_screen.dart';
import 'results_screen.dart';

class MainScreen extends StatefulWidget {
  const MainScreen({super.key});

  @override
  State<MainScreen> createState() => _MainScreenState();
}

class _MainScreenState extends State<MainScreen> {
  int selectedIndex = 0;
  final List<String> history = [];

  void addClaim(String claim) {
    setState(() {
      history.insert(0, claim);
    });

    Navigator.push(
      context,
      MaterialPageRoute(
        builder: (_) => ResultsScreen(claim: claim),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: SafeArea(
        child: selectedIndex == 0
            ? HomeScreen(onCheck: addClaim)
            : HistoryScreen(history: history),
      ),
      bottomNavigationBar: NavigationBar(
        selectedIndex: selectedIndex,
        onDestinationSelected: (index) {
          setState(() => selectedIndex = index);
        },
        destinations: const [
          NavigationDestination(
            icon: Icon(Icons.home_outlined),
            selectedIcon: Icon(Icons.home),
            label: 'Home',
          ),
          NavigationDestination(
            icon: Icon(Icons.history),
            label: 'History',
          ),
        ],
      ),
    );
  }
}
