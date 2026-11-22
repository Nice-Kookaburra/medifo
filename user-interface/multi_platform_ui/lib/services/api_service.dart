
import 'dart:convert';
import 'package:http/http.dart' as http;

class ApiService {
  static const String baseUrl = 'http://10.0.2.2:8000';

  Future<Map<String, dynamic>> answerUser(String claim) async {
    final response = await http.post(
      Uri.parse('$baseUrl/check'),
      headers: {
        'Content-Type': 'application/json',
      },
      body: jsonEncode({
        'claim': claim,
      }),
    );

    if (response.statusCode == 200) {
      return jsonDecode(response.body) as Map<String, dynamic>;
    }

    throw Exception(
      'Claim check failed: ${response.statusCode}\n'
      '${response.body}',
    );
  }

  static Future<Map<String, dynamic>> transcribeReel(
    String url,
  ) async {
    final response = await http.post(
      Uri.parse('$baseUrl/reel/transcribe'),
      headers: {
        'Content-Type': 'application/json',
      },
      body: jsonEncode({
        'url': url,
      }),
    ).timeout(const Duration(minutes: 5));

    final data = jsonDecode(response.body)
        as Map<String, dynamic>;

    if (response.statusCode != 200 ||
        data['ok'] != true) {
      throw Exception(
        data['detail'] ??
            'Unable to transcribe Reel.',
      );
    }

    return data;
  }


  static Future<Map<String, dynamic>> analyzeReel(
    String url,
  ) async {
    final response = await http.post(
      Uri.parse('$baseUrl/reel/analyze'),
      headers: {
        'Content-Type': 'application/json',
      },
      body: jsonEncode({'url': url}),
    ).timeout(const Duration(minutes: 5));

    final data = jsonDecode(response.body)
        as Map<String, dynamic>;

    if (response.statusCode != 200) {
      throw Exception(
        data['detail'] ?? 'Unable to analyse Reel.',
      );
    }

    return data;
  }
}
