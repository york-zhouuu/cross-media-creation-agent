import 'package:flutter/material.dart';
import 'screens/home_screen.dart';

void main() {
  runApp(const CrossMediaApp());
}

class CrossMediaApp extends StatelessWidget {
  const CrossMediaApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: '跨媒介创作',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(seedColor: Colors.blue),
        useMaterial3: true,
      ),
      home: const HomeScreen(),
    );
  }
}
