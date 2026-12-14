import 'package:flutter/material.dart';
import '../api/api_client.dart';
import '../models/inspiration.dart';
import 'add_inspiration_screen.dart';
import 'inspiration_detail_screen.dart';

class InspirationListScreen extends StatefulWidget {
  const InspirationListScreen({super.key});
  @override
  State<InspirationListScreen> createState() => _InspirationListScreenState();
}

class _InspirationListScreenState extends State<InspirationListScreen> {
  final _api = ApiClient();
  List<Inspiration> _items = [];
  bool _loading = true;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() => _loading = true);
    try {
      final list = await _api.listInspirations();
      if (mounted) {
        setState(() {
          _items = list.map((e) => Inspiration.fromJson(e as Map<String, dynamic>)).toList();
          _loading = false;
        });
      }
    } catch (e) {
      if (mounted) {
        setState(() => _loading = false);
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('加载失败：$e')));
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('我的灵感')),
      floatingActionButton: FloatingActionButton(
        onPressed: () async {
          await Navigator.push(context, MaterialPageRoute(builder: (_) => const AddInspirationScreen()));
          _load();
        },
        child: const Icon(Icons.add),
      ),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : _items.isEmpty
              ? const Center(child: Text('还没有灵感，点右下角 + 开始'))
              : ListView.builder(
                  itemCount: _items.length,
                  itemBuilder: (_, i) {
                    final it = _items[i];
                    return ListTile(
                      leading: Icon(
                        it.type == 'music'
                            ? Icons.music_note
                            : it.type == 'text'
                                ? Icons.notes
                                : Icons.image,
                      ),
                      title: Text(it.title, maxLines: 1, overflow: TextOverflow.ellipsis),
                      subtitle: Text(it.tagText.isEmpty ? it.source : it.tagText),
                      onTap: () async {
                        await Navigator.push(context, MaterialPageRoute(builder: (_) => InspirationDetailScreen(inspiration: it)));
                        _load();
                      },
                    );
                  },
                ),
    );
  }
}
