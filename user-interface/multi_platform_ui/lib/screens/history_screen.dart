
import 'package:flutter/material.dart';
import 'results_screen.dart';

class HistoryScreen extends StatelessWidget {
  final List<String> history;

  const HistoryScreen({
    super.key,
    required this.history,
  });

  @override
  Widget build(BuildContext context) {
    return ListView(
      padding: const EdgeInsets.all(24),
      children: [
        const SizedBox(height: 20),
        const Text(
          'Your history',
          style: TextStyle(
            fontSize: 28,
            fontWeight: FontWeight.bold,
          ),
        ),
        const SizedBox(height: 12),
        const Text(
          'Claims you have checked during this session.',
          style: TextStyle(color: Colors.black54),
        ),
        const SizedBox(height: 24),
        if (history.isEmpty)
          const Card(
            color: Colors.white,
            child: Padding(
              padding: EdgeInsets.all(24),
              child: Text('No claims checked yet.'),
            ),
          )
        else
          ...history.map(
            (claim) => Card(
              color: Colors.white,
              child: ListTile(
                leading: const Icon(Icons.fact_check_outlined),
                title: Text(claim),
                trailing: const Icon(Icons.chevron_right),
                onTap: () {
                  Navigator.push(
                    context,
                    MaterialPageRoute(
                      builder: (_) => ResultsScreen(claim: claim),
                    ),
                  );
                },
              ),
            ),
          ),
      ],
    );
  }
}
