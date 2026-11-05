
import 'package:flutter/material.dart';
import '../widgets/claim_input.dart';

class HomeScreen extends StatelessWidget {
  final ValueChanged<String> onCheck;

  const HomeScreen({
    super.key,
    required this.onCheck,
  });

  @override
  Widget build(BuildContext context) {
    return ListView(
      padding: const EdgeInsets.all(24),
      children: [
        const SizedBox(height: 20),        
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            // Medifo logo and name
            Row(
              children: [
                Icon(
                  Icons.health_and_safety,
                  color: Theme.of(context).colorScheme.primary,
                  size: 32,
                ),
                const SizedBox(width: 10),
                const Text(
                  'Medifo',
                  style: TextStyle(
                    fontSize: 26,
                    fontWeight: FontWeight.bold,
                  ),
                ),
              ],
            ),

            // Settings button
            IconButton(
              icon: const Icon(Icons.settings_outlined),
              tooltip: 'Settings',
              iconSize: 28,
              onPressed: () {
                // TODO: Navigate to settings screen
              },
            ),
          ],
        ),

        const SizedBox(height: 48),
        const Text(
          'Understand health claims.',
          style: TextStyle(
            fontSize: 30,
            fontWeight: FontWeight.bold,
          ),
        ),
        const SizedBox(height: 12),
        const Text(
          'Check supplement claims using reliable '
          'scientific evidence, explained in simple language.',
          style: TextStyle(
            fontSize: 16,
            color: Colors.black54,
            height: 1.5,
          ),
        ),
        const SizedBox(height: 32),

        ClaimInput(onSubmit: onCheck),

        const SizedBox(height: 32),
        const Text(
          'Try an example',
          style: TextStyle(
            fontSize: 18,
            fontWeight: FontWeight.w600,
          ),
        ),
        const SizedBox(height: 12),
        ...[
          'Does creatine improve muscle growth?',
          'Does magnesium improve sleep?',
          'Can vitamin C prevent colds?',
        ].map(
          (example) => Card(
            color: Colors.white,
            elevation: 0,
            child: ListTile(
              title: Text(example),
              trailing: const Icon(
                Icons.arrow_forward_ios,
                size: 16,
              ),
              onTap: () => onCheck(example),
            ),
          ),
        ),
      ],
    );
  }
}
