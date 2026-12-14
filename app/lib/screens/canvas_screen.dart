import 'package:flutter/material.dart';

class _DrawElement {
  final String type; // stroke / circle / rect
  final Color color;
  final List<Offset> points;
  final Offset center;
  final double radius;
  final Rect rect;
  _DrawElement.stroke(this.color, this.points)
      : type = 'stroke', center = Offset.zero, radius = 0, rect = Rect.zero;
  _DrawElement.circle(this.color, this.center, this.radius)
      : type = 'circle', points = const [], rect = Rect.zero;
  _DrawElement.rect(this.color, this.rect)
      : type = 'rect', points = const [], center = Offset.zero, radius = 0;
}

class CanvasScreen extends StatefulWidget {
  const CanvasScreen({super.key});
  @override
  State<CanvasScreen> createState() => _CanvasScreenState();
}

class _CanvasScreenState extends State<CanvasScreen> {
  final List<_DrawElement> _elements = [];
  String _tool = 'pen';
  Color _color = Colors.blue;
  final List<Color> _palette = [Colors.blue, Colors.red, Colors.green, Colors.amber, Colors.white];

  void _onPanStart(Offset p) {
    if (_tool == 'pen') {
      setState(() => _elements.add(_DrawElement.stroke(_color, [p])));
    } else if (_tool == 'circle') {
      setState(() => _elements.add(_DrawElement.circle(_color, p, 40)));
    } else if (_tool == 'rect') {
      setState(() => _elements.add(_DrawElement.rect(_color, Rect.fromCenter(center: p, width: 60, height: 60))));
    }
  }

  void _onPanUpdate(Offset p) {
    if (_tool == 'pen' && _elements.isNotEmpty) {
      setState(() => _elements.last.points.add(p));
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('画布'),
        actions: [
          IconButton(icon: const Icon(Icons.delete_outline), onPressed: () => setState(() => _elements.clear()), tooltip: '清空'),
        ],
      ),
      body: Column(
        children: [
          Expanded(
            child: GestureDetector(
              onPanStart: (d) => _onPanStart(d.localPosition),
              onPanUpdate: (d) => _onPanUpdate(d.localPosition),
              child: Container(
                color: const Color(0xFF1A1A1A),
                width: double.infinity,
                child: CustomPaint(painter: _CanvasPainter(_elements)),
              ),
            ),
          ),
          _buildPalette(),
          _buildTools(),
        ],
      ),
    );
  }

  Widget _buildPalette() {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 8),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.center,
        children: _palette.map((c) {
          final selected = _color == c;
          return GestureDetector(
            onTap: () => setState(() => _color = c),
            child: Container(
              margin: const EdgeInsets.symmetric(horizontal: 5),
              width: 32,
              height: 32,
              decoration: BoxDecoration(
                color: c,
                shape: BoxShape.circle,
                border: selected ? Border.all(color: Colors.white, width: 2.5) : null,
              ),
            ),
          );
        }).toList(),
      ),
    );
  }

  Widget _buildTools() {
    return Padding(
      padding: const EdgeInsets.only(bottom: 16),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceEvenly,
        children: [
          _toolButton('pen', Icons.edit, '画笔'),
          _toolButton('circle', Icons.circle_outlined, '圆'),
          _toolButton('rect', Icons.square_outlined, '方'),
        ],
      ),
    );
  }

  Widget _toolButton(String tool, IconData icon, String label) {
    return TextButton.icon(
      onPressed: () => setState(() => _tool = tool),
      icon: Icon(icon),
      label: Text(label),
      style: TextButton.styleFrom(backgroundColor: _tool == tool ? Colors.blue.withValues(alpha: 0.3) : null),
    );
  }
}

class _CanvasPainter extends CustomPainter {
  final List<_DrawElement> elements;
  _CanvasPainter(this.elements);

  @override
  void paint(Canvas canvas, Size size) {
    final paint = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = 3;
    for (final e in elements) {
      paint.color = e.color;
      if (e.type == 'stroke') {
        final path = Path();
        for (var i = 0; i < e.points.length; i++) {
          if (i == 0) {
            path.moveTo(e.points[i].dx, e.points[i].dy);
          } else {
            path.lineTo(e.points[i].dx, e.points[i].dy);
          }
        }
        canvas.drawPath(path, paint);
      } else if (e.type == 'circle') {
        canvas.drawCircle(e.center, e.radius, paint);
      } else if (e.type == 'rect') {
        canvas.drawRect(e.rect, paint);
      }
    }
  }

  @override
  bool shouldRepaint(_CanvasPainter oldDelegate) => true;
}
