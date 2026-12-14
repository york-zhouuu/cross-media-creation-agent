import 'package:flutter/material.dart';

class SourceDef {
  final String key;
  final String name;
  final IconData icon;
  const SourceDef(this.key, this.name, this.icon);
}

const Map<String, List<SourceDef>> CATEGORIES = {
  'music': [
    SourceDef('local_audio', '本地音频', Icons.audiotrack),
    SourceDef('qq_music_link', 'QQ 音乐链接', Icons.link),
  ],
  'text': [
    SourceDef('write_text', '写一句', Icons.edit),
    SourceDef('pdf_excerpt', '摘一段 PDF', Icons.picture_as_pdf),
    SourceDef('wechat_article', '摘公众号文章', Icons.article),
  ],
  'image': [
    SourceDef('exhibition_photo', '看展拍照', Icons.photo_camera),
    SourceDef('online_screenshot', '线上截图', Icons.screenshot),
  ],
};
