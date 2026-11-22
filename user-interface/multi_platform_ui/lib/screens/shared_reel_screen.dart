
import 'package:flutter/material.dart';

import '../services/api_service.dart';

class SharedReelScreen extends StatefulWidget {
  final String reelUrl;

  const SharedReelScreen({
    super.key,
    required this.reelUrl,
  });

  @override
  State<SharedReelScreen> createState() =>
      _SharedReelScreenState();
}

class _SharedReelScreenState
    extends State<SharedReelScreen> {
  bool isLoading = true;
  String? answer;
  String? error;
  bool hasAnswer = false;

  @override
  void initState() {
    super.initState();
    _analyze();
  }

  Future<void> _analyze() async {
    setState(() {
      isLoading = true;
      answer = null;
      error = null;
      hasAnswer = false;
    });

    try {
      final result = await ApiService.analyzeReel(
        widget.reelUrl,
      );

      if (!mounted) return;

      final analysis =
          result['analysis'] as Map<String, dynamic>;

      final success = analysis['ok'] == true;

      setState(() {
        hasAnswer = success;
        answer = success
            ? (analysis['answer']?.toString() ??
                'No answer was returned.')
            : (analysis['message']?.toString() ??
                'There is not enough evidence to answer.');
        isLoading = false;
      });
    } catch (e) {
      if (!mounted) return;

      setState(() {
        error = e.toString();
        isLoading = false;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Reel Analysis'),
      ),
      body: Padding(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'Instagram Reel',
              style: TextStyle(
                fontSize: 22,
                fontWeight: FontWeight.bold,
              ),
            ),
            const SizedBox(height: 12),
            SelectableText(widget.reelUrl),
            const SizedBox(height: 24),

            if (isLoading) ...[
              const Center(
                child: CircularProgressIndicator(),
              ),
              const SizedBox(height: 12),
              const Center(
                child: Text(
                  'Checking Reel claims against evidence...',
                ),
              ),
            ],

            if (error != null) ...[
              Text(
                error!,
                style: const TextStyle(
                  color: Colors.red,
                ),
              ),
              const SizedBox(height: 12),
              ElevatedButton(
                onPressed: _analyze,
                child: const Text('Retry'),
              ),
            ],

            if (answer != null) ...[
              Text(
                hasAnswer
                    ? 'Supplifo Evidence Results'
                    : 'Evidence Unavailable',
                style: const TextStyle(
                  fontSize: 18,
                  fontWeight: FontWeight.bold,
                ),
              ),
              const SizedBox(height: 12),
              Expanded(
                child: SingleChildScrollView(
                  child: SelectableText(answer!),
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }
}
