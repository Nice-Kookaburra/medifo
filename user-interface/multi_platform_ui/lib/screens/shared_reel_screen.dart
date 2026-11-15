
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
  String? transcript;
  String? error;

  @override
  void initState() {
    super.initState();
    _transcribe();
  }

  Future<void> _transcribe() async {
    setState(() {
      isLoading = true;
      error = null;
    });

    try {
      final result = await ApiService.transcribeReel(
        widget.reelUrl,
      );

      if (!mounted) return;

      setState(() {
        transcript = result['transcript'] as String?;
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
                  'Retrieving and transcribing Reel...',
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
                onPressed: _transcribe,
                child: const Text('Retry'),
              ),
            ],

            if (transcript != null) ...[
              const Text(
                'Transcript',
                style: TextStyle(
                  fontSize: 18,
                  fontWeight: FontWeight.bold,
                ),
              ),
              const SizedBox(height: 12),
              Expanded(
                child: SingleChildScrollView(
                  child: SelectableText(transcript!),
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }
}
