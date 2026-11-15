
import 'package:flutter/material.dart';

class ClaimInput extends StatefulWidget {
  final ValueChanged<String> onSubmit;

  const ClaimInput({
    super.key,
    required this.onSubmit,
  });

  @override
  State<ClaimInput> createState() => _ClaimInputState();
}

class _ClaimInputState extends State<ClaimInput> {
  final controller = TextEditingController();

  @override
  void dispose() {
    controller.dispose();
    super.dispose();
  }

  void submit() {
    final claim = controller.text.trim();

    if (claim.isEmpty) return;

    widget.onSubmit(claim);
    controller.clear();
  }

  @override
  Widget build(BuildContext context) {
    return Card(
      elevation: 0,
      color: Colors.white,
      child: Padding(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'What would you like to check?',
              style: TextStyle(
                fontSize: 18,
                fontWeight: FontWeight.w600,
              ),
            ),
            const SizedBox(height: 16),
            TextField(
              controller: controller,
              maxLines: 4,
              minLines: 3,
              decoration: InputDecoration(
                hintText:
                    'e.g. Does creatine improve muscle growth?',
                border: OutlineInputBorder(
                  borderRadius: BorderRadius.circular(14),
                ),
              ),
            ),
            const SizedBox(height: 16),
            SizedBox(
              width: double.infinity,
              child: FilledButton.icon(
                onPressed: submit,
                icon: const Icon(Icons.search),
                label: const Text('Check claim'),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
