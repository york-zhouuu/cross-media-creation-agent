import 'package:flutter/material.dart';
import '../api/api_client.dart';
import '../models/inspiration.dart';
import 'canvas_screen.dart';

/// 画稿页：找灵感 → 候选 → 生成建议。
class DraftScreen extends StatefulWidget {
  final Map<String, dynamic> draft;
  const DraftScreen({super.key, required this.draft});
  @override
  State<DraftScreen> createState() => _DraftScreenState();
}

class _DraftScreenState extends State<DraftScreen> {
  final _api = ApiClient();
  List<Inspiration> _candidates = [];
  Map<String, dynamic>? _suggestion;
  bool _finding = false;

  Future<void> _find() async {
    setState(() => _finding = true);
    try {
      final list = await _api.listInspirations();
      final intent = (widget.draft['intent'] ?? '').toString();
      final all = list.map((e) => Inspiration.fromJson(e as Map<String, dynamic>)).toList();
      setState(() {
        _candidates = intent.isEmpty ? all : all.where((r) => r.title.contains(intent) || intent.contains(r.title)).toList();
      });
    } catch (e) {
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('查找失败：$e')));
    } finally {
      if (mounted) setState(() => _finding = false);
    }
  }

  Future<void> _suggest(Inspiration r) async {
    try {
      final res = await _api.suggest({'type': r.type, 'material': r.material});
      if (mounted) setState(() => _suggestion = res);
    } catch (e) {
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('建议失败：$e')));
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('画稿')),
      body: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('想画：${widget.draft['intent'] ?? ''}', style: const TextStyle(fontSize: 16)),
            const SizedBox(height: 12),
            SizedBox(width: double.infinity, child: FilledButton(onPressed: _finding ? null : _find, child: const Text('找灵感'))),
            const SizedBox(height: 8),
            SizedBox(width: double.infinity, child: FilledButton.tonal(onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const CanvasScreen())), child: const Text('进画布'))),
            const SizedBox(height: 12),
            Expanded(
              child: ListView(
                children: [
                  ..._candidates.map((r) => ListTile(
                        leading: const Icon(Icons.auto_awesome),
                        title: Text(r.title, maxLines: 1, overflow: TextOverflow.ellipsis),
                        onTap: () => _suggest(r),
                      )),
                ],
              ),
            ),
            if (_suggestion != null) ...[
              const Divider(),
              Text('建议（${_suggestion!['kind']}）：${_suggestion!['reason']}'),
            ],
          ],
        ),
      ),
    );
  }
}
