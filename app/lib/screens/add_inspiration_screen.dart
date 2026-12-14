import 'package:flutter/material.dart';
import '../models/sources.dart';
import 'entry_form_screen.dart';

/// 添加灵感：选类别 → 选入口 → 填表单。
class AddInspirationScreen extends StatelessWidget {
  const AddInspirationScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return DefaultTabController(
      length: 3,
      child: Scaffold(
        appBar: AppBar(
          title: const Text('添加灵感'),
          bottom: const TabBar(tabs: [Tab(text: '音乐'), Tab(text: '文字'), Tab(text: '画面')]),
        ),
        body: TabBarView(children: [
          _category(context, 'music'),
          _category(context, 'text'),
          _category(context, 'image'),
        ]),
      ),
    );
  }

  Widget _category(BuildContext context, String key) {
    return ListView(
      children: CATEGORIES[key]!
          .map((s) => ListTile(
                leading: Icon(s.icon),
                title: Text(s.name),
                trailing: const Icon(Icons.chevron_right),
                onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => EntryFormScreen(source: s))),
              ))
          .toList(),
    );
  }
}
