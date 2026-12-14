// 规则版 AI：标签生成 + 建议生成。
// 之后接真模型（LLM）时，只需替换这两个函数的内部实现，接口形状不变。

export function generateTags(r) {
  const tags = [];
  const typeName = r.type === 'music' ? '音乐' : r.type === 'text' ? '文字' : '画面';
  tags.push({ tag: typeName, basis: '类型' });
  const m = r.material || {};
  const text = (m.text || m.excerpt || '').trim();
  if (text) {
    const words = text.split(/[\s,，。.!！?？;；:：、/\\]+/).filter(w => w.length >= 2);
    const picked = words.length ? words.slice(0, 3) : [text.slice(0, 12)];
    picked.forEach(w => tags.push({ tag: w, basis: '原文' }));
  }
  if (r.note && r.note.trim()) tags.push({ tag: r.note.trim().slice(0, 20), basis: '点评' });
  return tags;
}

export function generateSuggestion(r) {
  const m = r.material || {};
  if (r.type === 'image') {
    return {
      kind: '配色',
      reason: '这张图的配色可以用进你的画',
      ref: m.photo_ref || m.screenshot_ref || null,
      colors: null, // 配色提取待接媒体处理/LLM
    };
  }
  if (r.type === 'music') {
    return {
      kind: '间距',
      reason: '这段声音的节奏可以变成一排图形的间距',
      spacing: null, // 节奏分析待接媒体处理/LLM
      count: 6,
    };
  }
  return { kind: '提示', reason: '这句可以放在画布旁作灵感提示', text: m.text || m.excerpt || '' };
}
