import 'package:flutter/material.dart';
import '../widgets/claim_input.dart';
import '../services/overlay_service.dart';


class HomeScreen extends StatelessWidget {
  final ValueChanged<String> onCheck;

  const HomeScreen({
    super.key,
    required this.onCheck,
  });


  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: PreferredSize(
        preferredSize: const Size.fromHeight(80),
        child: Container(
          decoration: BoxDecoration(
            color: Colors.white,
            borderRadius: const BorderRadius.only(
              bottomLeft: Radius.circular(24),
              bottomRight: Radius.circular(24),
            ),
            boxShadow: [
              BoxShadow(
                color: Colors.black.withValues(alpha: 0.12),
                blurRadius: 24,
                offset: const Offset(0, 10),
              ),
            ],
          ),
          child: AppBar(
            backgroundColor: Colors.transparent,
            surfaceTintColor: Colors.transparent,
            elevation: 0,
            toolbarHeight: 80,
            automaticallyImplyLeading: false,
            title: Row(
              children: [
                Icon(
                  Icons.health_and_safety,
                  color: Theme.of(context).colorScheme.primary,
                  size: 32,
                ),
                const SizedBox(width: 10),
                const Text(
                  'Supplifo',
                  style: TextStyle(
                    fontSize: 26,
                    fontWeight: FontWeight.bold,
                  ),
                ),
              ],
            ),
            actions: [
              IconButton(
                icon: const Icon(Icons.settings_outlined),
                iconSize: 28,
                tooltip: 'Settings',
                onPressed: () {
                  // TODO: Open settings screen
                },
              ),
              const SizedBox(width: 12),
            ],
          ),
        ),
      ),


      // Only this section scrolls
      body: ListView(
        padding: const EdgeInsets.all(24),
        children: [
          const SizedBox(height: 8),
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
              elevation: 3,
              shadowColor: Colors.black.withValues(alpha: 0.12),
              shape: RoundedRectangleBorder(
                borderRadius: BorderRadius.circular(16),
              ),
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
                    
          Card(
            color: Colors.white,
            child: Padding(
              padding: const EdgeInsets.all(12),
              child: ListTile(
                leading: Icon(
                  Icons.smart_toy_outlined,
                  color: Theme.of(context).colorScheme.primary,
                ),
                title: const Text('Floating Supplifo Assistant'),
                subtitle: const Text(
                  'Check health claims while using other apps.',
                ),
                trailing: const Icon(Icons.open_in_new),
                onTap: () async {
                  final started = await OverlayService.start();

                  if (!context.mounted) return;

                  ScaffoldMessenger.of(context).showSnackBar(
                    SnackBar(
                      content: Text(
                        started
                            ? 'Floating assistant activated'
                            : 'Allow display over other apps, then try again.',
                      ),
                    ),
                  );
                },
              ),
            ),
          ),

        ],
      ),
    );
  }
}
