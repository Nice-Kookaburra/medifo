
import 'package:flutter/material.dart';
import '../services/api_service.dart';

class ResultsScreen extends StatefulWidget {
  final String claim;

  const ResultsScreen({
    super.key,
    required this.claim,
  });

  @override
  State<ResultsScreen> createState() => _ResultsScreenState();
}

class _ResultsScreenState extends State<ResultsScreen> {
  final ApiService api = ApiService();

  bool isLoading = true;
  String? answer;
  String? error;
  String? status;
  bool hardToRead = false;

  @override
  void initState() {
    super.initState();
    checkClaim();
  }

  Future<void> checkClaim() async {
    setState(() {
      isLoading = true;
      answer = null;
      error = null;
      status = null;
      hardToRead = false;
    });

    try {
      final result = await api.answerUser(widget.claim);

      if (!mounted) return;

      setState(() {
        status = result['status']?.toString();
        answer = (result['answer'] ??
                result['message'] ??
                'No answer available.')
            .toString();
        hardToRead = result['hard_to_read'] == true;
        isLoading = false;
      });
    } catch (e) {
      if (!mounted) return;

      setState(() {
        error = 'Unable to check the claim: $e';
        isLoading = false;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Claim results'),
      ),
      body: ListView(
        padding: const EdgeInsets.all(24),
        children: [
          const Text(
            'Your claim',
            style: TextStyle(
              fontSize: 14,
              color: Colors.black54,
            ),
          ),
          const SizedBox(height: 8),
          Text(
            widget.claim,
            style: const TextStyle(
              fontSize: 24,
              fontWeight: FontWeight.bold,
            ),
          ),
          const SizedBox(height: 24),

          Card(
            color: const Color(0xFFE7F4F5),
            elevation: 0,
            child: Padding(
              padding: const EdgeInsets.all(20),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Row(
                    children: [
                      Icon(Icons.science_outlined),
                      SizedBox(width: 8),
                      Text(
                        'Evidence assessment',
                        style: TextStyle(
                          fontSize: 18,
                          fontWeight: FontWeight.bold,
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 16),

                  if (isLoading) ...[
                    const Center(
                      child: CircularProgressIndicator(),
                    ),
                    const SizedBox(height: 16),
                    const Center(
                      child: Text(
                        'Checking scientific evidence...',
                        textAlign: TextAlign.center,
                      ),
                    ),
                  ] else if (error != null) ...[
                    Text(
                      error!,
                      style: const TextStyle(
                        fontSize: 15,
                        height: 1.5,
                        color: Colors.red,
                      ),
                    ),
                    const SizedBox(height: 16),
                    ElevatedButton.icon(
                      onPressed: checkClaim,
                      icon: const Icon(Icons.refresh),
                      label: const Text('Try again'),
                    ),
                  ] else ...[
                    if (status != null) ...[
                      Text(
                        'Status: $status',
                        style: const TextStyle(
                          fontSize: 13,
                          color: Colors.black54,
                        ),
                      ),
                      const SizedBox(height: 12),
                    ],

                    SelectableText(
                      answer ?? 'No answer available.',
                      style: const TextStyle(
                        fontSize: 15,
                        height: 1.6,
                      ),
                    ),

                    if (hardToRead) ...[
                      const SizedBox(height: 16),
                      const Text(
                        'Note: This answer may contain '
                        'some complex language.',
                        style: TextStyle(
                          fontSize: 13,
                          color: Colors.black54,
                        ),
                      ),
                    ],
                  ],
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}
