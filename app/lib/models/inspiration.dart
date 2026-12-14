class Inspiration {
  final String id;
  final String type; // music / text / image
  final String source;
  final Map<String, dynamic>? material;
  final List<dynamic> fragments;
  final String note;
  final List<dynamic> tags;
  final String? createdAt;
  final String? occurredAt;
  final String? location;

  Inspiration({
    required this.id,
    required this.type,
    required this.source,
    this.material,
    this.fragments = const [],
    this.note = '',
    this.tags = const [],
    this.createdAt,
    this.occurredAt,
    this.location,
  });

  factory Inspiration.fromJson(Map<String, dynamic> json) => Inspiration(
        id: json['inspiration_id'] as String,
        type: json['type'] as String,
        source: json['source'] as String,
        material: json['material'] as Map<String, dynamic>?,
        fragments: json['fragments'] as List<dynamic>? ?? [],
        note: json['note'] as String? ?? '',
        tags: json['tags'] as List<dynamic>? ?? [],
        createdAt: json['created_at'] as String?,
        occurredAt: json['occurred_at'] as String?,
        location: json['location'] as String?,
      );

  /// 列表标题：优先显示内容，其次来源名
  String get title {
    final m = material;
    if (m?['text'] != null) return m!['text'] as String;
    if (m?['excerpt'] != null) return m!['excerpt'] as String;
    if (m?['title'] != null) return m!['title'] as String;
    if (note.isNotEmpty) return note;
    return source;
  }

  String get tagText =>
      tags.map((t) => '#${t is Map ? t['tag'] : t}').join('  ');
}
