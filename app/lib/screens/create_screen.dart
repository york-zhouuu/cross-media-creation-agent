import 'package:flutter/material.dart';

/// 创作页：占位，后续实现「开始创作 → 找灵感 → 建议 → 画布」。
class CreateScreen extends StatelessWidget {
  const CreateScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('创作')),
      body: const Center(child: Text('创作功能开发中\n（开始创作 → 找灵感 → 建议 → 画布）')),
    );
  }
}
