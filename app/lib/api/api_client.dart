import 'dart:convert';
import 'package:http/http.dart' as http;

/// 后端 API 客户端。
/// baseUrl 说明：
///   - iOS 模拟器 / 桌面：http://localhost:3000
///   - Android 模拟器：http://10.0.2.2:3000
///   - 真机：电脑的局域网 IP，如 http://192.168.x.x:3000
class ApiClient {
  final String baseUrl;
  ApiClient({this.baseUrl = 'http://localhost:3000'});

  Future<List<dynamic>> listInspirations() async {
    final res = await http.get(Uri.parse('$baseUrl/inspirations'));
    return jsonDecode(res.body) as List<dynamic>;
  }

  Future<Map<String, dynamic>> createInspiration(Map<String, dynamic> body) async {
    final res = await http.post(
      Uri.parse('$baseUrl/inspirations'),
      headers: {'Content-Type': 'application/json'},
      body: jsonEncode(body),
    );
    return jsonDecode(res.body) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> updateInspiration(String id, Map<String, dynamic> body) async {
    final res = await http.patch(
      Uri.parse('$baseUrl/inspirations/$id'),
      headers: {'Content-Type': 'application/json'},
      body: jsonEncode(body),
    );
    return jsonDecode(res.body) as Map<String, dynamic>;
  }

  Future<List<dynamic>> listDrafts() async {
    final res = await http.get(Uri.parse('$baseUrl/drafts'));
    return jsonDecode(res.body) as List<dynamic>;
  }

  Future<Map<String, dynamic>> createDraft(Map<String, dynamic> body) async {
    final res = await http.post(
      Uri.parse('$baseUrl/drafts'),
      headers: {'Content-Type': 'application/json'},
      body: jsonEncode(body),
    );
    return jsonDecode(res.body) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> updateDraft(String id, Map<String, dynamic> body) async {
    final res = await http.patch(
      Uri.parse('$baseUrl/drafts/$id'),
      headers: {'Content-Type': 'application/json'},
      body: jsonEncode(body),
    );
    return jsonDecode(res.body) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> suggest(Map<String, dynamic> body) async {
    final res = await http.post(
      Uri.parse('$baseUrl/ai/suggestion'),
      headers: {'Content-Type': 'application/json'},
      body: jsonEncode(body),
    );
    return jsonDecode(res.body) as Map<String, dynamic>;
  }
}
