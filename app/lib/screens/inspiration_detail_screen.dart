import 'package:flutter/material.dart';
import '../api/api_client.dart';
import '../models/inspiration.dart';

class InspirationDetailScreen extends StatefulWidget {
  final Inspiration inspiration;
  const InspirationDetailScreen({super.key, required this.inspiration});

  @override
  State<InspirationDetailScreen> createState() => _InspirationDetailScreenState();
}

class _InspirationDetailScreenState extends State<InspirationDetailScreen> {
  final _api = ApiClient();
  late Inspiration _insp;

  @override
  void initState() {
    super.initState();
    _insp = widget.inspiration;
  }

  Future<void> _editNote() async {
    final controller = TextEditingController(text: _insp.note);
    final newNote = await showDialog<String>(
      context: context,
      builder: (_) => AlertDialog(
        title: const Text('补一句点评'),
        content: TextField(
          controller: controller,
          maxLines: 3,
          decoration: const InputDecoration(hintText: '写下你的点评'),
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(context), child: const Text('取消')),
          FilledButton(onPressed: () => Navigator.pop(context, controller.text.trim()), child: const Text('保存')),
        ],
      ),
    );
    if (newNote == null) return;
    try {
      final updated = await _api.updateInspiration(_insp.id, {'note': newNote});
      if (mounted) setState(() => _insp = Inspiration.fromJson(updated));
    } catch (e) {
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('保存失败：$e')));
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: Text(_insp.title, maxLines: 1, overflow: TextOverflow.ellipsis)),
      body: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('类型：${_insp.type} · 来源：${_insp.source}'),
            const SizedBox(height: 12),
            if (_insp.tagText.isNotEmpty) Text('标签：${_insp.tagText}'),
            const SizedBox(height: 12),
            Text('文字点评：${_insp.note.isEmpty ? '（无）' : _insp.note}'),
            const SizedBox(height: 20),
            FilledButton.icon(
              onPressed: _editNote,
              icon: const Icon(Icons.edit),
              label: const Text('补点评'),
            ),
          ],
        ),
      ),
    );
  }
}
