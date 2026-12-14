import 'package:flutter/material.dart';
import '../api/api_client.dart';
import 'draft_screen.dart';

/// 开始创作：从文字意图创建画稿，进入画稿页。
class CreateScreen extends StatefulWidget {
  const CreateScreen({super.key});
  @override
  State<CreateScreen> createState() => _CreateScreenState();
}

class _CreateScreenState extends State<CreateScreen> {
  final _api = ApiClient();
  final _controller = TextEditingController();
  bool _saving = false;

  Future<void> _create() async {
    final intent = _controller.text.trim();
    if (intent.isEmpty) return;
    setState(() => _saving = true);
    try {
      final draft = await _api.createDraft({'intent': intent});
      if (mounted) {
        await Navigator.push(context, MaterialPageRoute(builder: (_) => DraftScreen(draft: draft)));
        _controller.clear();
      }
    } catch (e) {
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('创建失败：$e')));
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('开始创作')),
      body: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          children: [
            TextField(
              controller: _controller,
              maxLines: 3,
              decoration: const InputDecoration(hintText: '想画点什么？写一句，比如：用照片的配色画一张夜路', border: OutlineInputBorder()),
            ),
            const SizedBox(height: 16),
            SizedBox(width: double.infinity, child: FilledButton(onPressed: _saving ? null : _create, child: const Text('创建画稿'))),
          ],
        ),
      ),
    );
  }
}
