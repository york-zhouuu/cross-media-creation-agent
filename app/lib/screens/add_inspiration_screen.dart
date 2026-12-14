import 'package:flutter/material.dart';
import '../api/api_client.dart';

/// 添加灵感：先实现最简的「写一句」，其它 6 个入口后续逐个加。
class AddInspirationScreen extends StatefulWidget {
  const AddInspirationScreen({super.key});
  @override
  State<AddInspirationScreen> createState() => _AddInspirationScreenState();
}

class _AddInspirationScreenState extends State<AddInspirationScreen> {
  final _api = ApiClient();
  final _controller = TextEditingController();
  bool _saving = false;

  Future<void> _save() async {
    final text = _controller.text.trim();
    if (text.isEmpty) return;
    setState(() => _saving = true);
    try {
      await _api.createInspiration({
        'type': 'text',
        'source': 'write_text',
        'material': {'text': text},
        'note': '',
      });
      if (mounted) Navigator.pop(context);
    } catch (e) {
      if (mounted) {
        setState(() => _saving = false);
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('保存失败：$e')));
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('写一句')),
      body: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          children: [
            TextField(
              controller: _controller,
              maxLines: 4,
              decoration: const InputDecoration(hintText: '写下你此刻的想法…', border: OutlineInputBorder()),
            ),
            const SizedBox(height: 16),
            SizedBox(
              width: double.infinity,
              child: FilledButton(onPressed: _saving ? null : _save, child: const Text('收下')),
            ),
          ],
        ),
      ),
    );
  }
}
