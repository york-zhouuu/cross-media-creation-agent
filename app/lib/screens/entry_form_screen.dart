import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';
import 'package:file_picker/file_picker.dart';
import '../api/api_client.dart';
import '../models/sources.dart';

/// 通用入口表单：根据来源显示不同字段，收下后 POST 到后端。
class EntryFormScreen extends StatefulWidget {
  final SourceDef source;
  const EntryFormScreen({super.key, required this.source});

  @override
  State<EntryFormScreen> createState() => _EntryFormScreenState();
}

class _EntryFormScreenState extends State<EntryFormScreen> {
  final _api = ApiClient();
  final _link = TextEditingController();
  final _title = TextEditingController();
  final _text = TextEditingController();
  final _note = TextEditingController();
  String? _media;
  String? _mediaName;
  bool _saving = false;

  String get _key => widget.source.key;
  bool get _isMedia => _key == 'online_screenshot' || _key == 'local_audio' || _key == 'pdf_excerpt' || _key == 'exhibition_photo';
  bool get _isLink => _key == 'qq_music_link' || _key == 'wechat_article';
  bool get _isText => _key == 'write_text' || _key == 'pdf_excerpt' || _key == 'wechat_article';

  Future<void> _pick() async {
    if (_key == 'online_screenshot' || _key == 'exhibition_photo') {
      final picked = await ImagePicker().pickImage(source: ImageSource.gallery);
      if (picked == null) return;
      final bytes = await picked.readAsBytes();
      setState(() {
        _media = base64Encode(bytes);
        _mediaName = picked.name;
      });
    } else {
      final result = await FilePicker.platform.pickFiles(withData: true);
      if (result == null || result.files.isEmpty) return;
      setState(() {
        _media = base64Encode(result.files.first.bytes!);
        _mediaName = result.files.first.name;
      });
    }
  }

  Future<void> _save() async {
    setState(() => _saving = true);
    try {
      await _api.createInspiration(_buildBody());
      if (mounted) Navigator.pop(context);
    } catch (e) {
      if (mounted) {
        setState(() => _saving = false);
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('保存失败：$e')));
      }
    }
  }

  Map<String, dynamic> _buildBody() {
    final type = _key == 'local_audio' || _key == 'qq_music_link'
        ? 'music'
        : _key == 'exhibition_photo' || _key == 'online_screenshot'
            ? 'image'
            : 'text';
    Map<String, dynamic> material;
    switch (_key) {
      case 'write_text':
        material = {'text': _text.text.trim()};
      case 'qq_music_link':
        material = {'link': _link.text.trim(), 'title': _title.text.trim().isEmpty ? null : _title.text.trim()};
      case 'wechat_article':
        material = {'article_link': _link.text.trim(), 'title': _title.text.trim().isEmpty ? null : _title.text.trim(), 'excerpt': _text.text.trim()};
      case 'pdf_excerpt':
        material = {'pdf_ref': _media, 'excerpt': _text.text.trim()};
      case 'online_screenshot':
        material = {'screenshot_ref': _media, 'source_link': _link.text.trim().isEmpty ? null : _link.text.trim()};
      case 'local_audio':
        material = {'audio_ref': _media};
      default:
        material = {'photo_ref': _media};
    }
    return {'type': type, 'source': _key, 'material': material, 'note': _note.text.trim()};
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: Text(widget.source.name)),
      body: Padding(
        padding: const EdgeInsets.all(16),
        child: ListView(
          children: [
            if (_isMedia) ...[
              if (_mediaName != null) Text('已选：$_mediaName'),
              const SizedBox(height: 8),
              FilledButton.tonal(
                onPressed: _pick,
                child: Text(_key == 'exhibition_photo' || _key == 'online_screenshot' ? '从相册选图' : '选择文件'),
              ),
              const SizedBox(height: 16),
            ],
            if (_isLink) ...[
              TextField(controller: _link, decoration: const InputDecoration(labelText: '链接', border: OutlineInputBorder())),
              const SizedBox(height: 12),
            ],
            if (_key == 'qq_music_link') ...[
              TextField(controller: _title, decoration: const InputDecoration(labelText: '曲名（可选）', border: OutlineInputBorder())),
              const SizedBox(height: 12),
            ],
            if (_key == 'wechat_article') ...[
              TextField(controller: _title, decoration: const InputDecoration(labelText: '标题（可选）', border: OutlineInputBorder())),
              const SizedBox(height: 12),
            ],
            if (_isText) ...[
              TextField(
                controller: _text,
                maxLines: 4,
                decoration: InputDecoration(labelText: _key == 'write_text' ? '写一句' : '摘录一段', border: const OutlineInputBorder()),
              ),
              const SizedBox(height: 12),
            ],
            TextField(controller: _note, maxLines: 2, decoration: const InputDecoration(labelText: '点评（可选）', border: OutlineInputBorder())),
            const SizedBox(height: 20),
            FilledButton(onPressed: _saving ? null : _save, child: const Text('收下')),
          ],
        ),
      ),
    );
  }
}
