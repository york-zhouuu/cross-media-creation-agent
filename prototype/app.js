const $ = id => document.getElementById(id);
const toast = t => { const m = $('msg'); m.textContent = t; m.style.display = 'block'; setTimeout(() => m.style.display = 'none', 2600); };
const show = id => {
  document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));
  $(id).classList.add('active');
};
if (window.pdfjsLib) pdfjsLib.GlobalWorkerOptions.workerSrc = 'https://cdn.jsdelivr.net/npm/pdfjs-dist@3.11.174/build/pdf.worker.min.js';

// ===== 存储层（IndexedDB，任务 1.10）=====
const DB_NAME = 'inspiration-library';
const DB_VERSION = 2;
const STORE = 'inspirations';
const DRAFT_STORE = 'drafts';

function openDB() {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open(DB_NAME, DB_VERSION);
    req.onupgradeneeded = e => {
      const db = e.target.result;
      if (!db.objectStoreNames.contains(STORE)) db.createObjectStore(STORE, { keyPath: 'inspiration_id' });
      if (!db.objectStoreNames.contains(DRAFT_STORE)) db.createObjectStore(DRAFT_STORE, { keyPath: 'draft_id' });
    };
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}
// 标签生产（任务 1.11）：规则版，输出 { tag, basis }。以后接 LLM 只替换这个函数内部。
function generateTags(r) {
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
async function saveInspiration(record) {
  if (!record.tags) record.tags = generateTags(record);
  const db = await openDB();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE, 'readwrite');
    tx.objectStore(STORE).put(record);
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error);
  });
}
async function listInspirations() {
  const db = await openDB();
  return new Promise((resolve, reject) => {
    const req = db.transaction(STORE, 'readonly').objectStore(STORE).getAll();
    req.onsuccess = () => resolve(req.result || []);
    req.onerror = () => reject(req.error);
  });
}
function newId() { return 'insp_' + Date.now().toString(36) + '_' + Math.random().toString(36).slice(2, 8); }
function newDraftId() { return 'draft_' + Date.now().toString(36) + '_' + Math.random().toString(36).slice(2, 8); }
async function saveDraft(record) {
  const db = await openDB();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(DRAFT_STORE, 'readwrite');
    tx.objectStore(DRAFT_STORE).put(record);
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error);
  });
}
async function listDrafts() {
  const db = await openDB();
  return new Promise((resolve, reject) => {
    const req = db.transaction(DRAFT_STORE, 'readonly').objectStore(DRAFT_STORE).getAll();
    req.onsuccess = () => resolve(req.result || []);
    req.onerror = () => reject(req.error);
  });
}
async function createDraft(intent, sourceInsp) {
  const draft = { draft_id: newDraftId(), intent: intent || '', source_inspiration_id: sourceInsp ? sourceInsp.inspiration_id : null, created_at: new Date().toISOString() };
  await saveDraft(draft);
  return draft;
}

// ===== 创作链：召回 → 取用 → 建议（任务 2.2 / 2.3）=====
let currentDraft = null;
function typeIcon(r) { return r.type === 'music' ? '🎵' : r.type === 'text' ? '📝' : '🖼️'; }

async function showDraftPage(draft) {
  currentDraft = draft;
  $('draft-intent').textContent = draft.intent ? '想画：' + draft.intent : '';
  if (draft.source_inspiration_id) {
    const list = await listInspirations();
    const src = list.find(r => r.inspiration_id === draft.source_inspiration_id);
    $('draft-source').textContent = '从灵感开始：' + (src ? itemTitle(src) : '');
  } else {
    $('draft-source').textContent = '';
  }
  $('draft-candidates').innerHTML = '';
  $('draft-suggestion').innerHTML = '';
  show('draft');
}

async function recallForDraft() {
  const list = await listInspirations();
  let q = currentDraft.intent || '';
  if (currentDraft.source_inspiration_id) {
    const src = list.find(r => r.inspiration_id === currentDraft.source_inspiration_id);
    if (src) q = q || (itemTitle(src) + ' ' + (src.tags || []).map(t => t.tag).join(' '));
  }
  let candidates;
  if (q.trim()) {
    candidates = list.filter(r => matchInspiration(r, q).hit);
    candidates.sort((a, b) => matchInspiration(b, q).clues.length - matchInspiration(a, q).clues.length);
  } else {
    candidates = list;
  }
  renderCandidates(candidates);
}

function renderCandidates(candidates) {
  const wrap = $('draft-candidates');
  wrap.innerHTML = '';
  if (!candidates.length) { wrap.innerHTML = '<div class="draft-note">没有找到相关灵感，先去添加几条吧</div>'; return; }
  candidates.forEach(r => {
    const btn = document.createElement('button');
    btn.className = 'cat';
    const span = document.createElement('span');
    span.textContent = typeIcon(r);
    btn.appendChild(span);
    btn.appendChild(document.createTextNode(itemTitle(r)));
    btn.onclick = () => pickCandidate(r);
    wrap.appendChild(btn);
  });
}

async function pickCandidate(r) {
  const s = await generateSuggestion(r);
  renderSuggestion(s);
}

async function generateSuggestion(r) {
  const m = r.material || {};
  if (r.type === 'image') {
    const ref = m.photo_ref || m.screenshot_ref;
    const colors = ref ? await extractColors(ref) : [];
    return { insp: r, kind: '配色', reason: '这张图的配色可以用进你的画', colors, ref };
  }
  if (r.type === 'music') {
    const dur = m.audio_ref ? await getAudioDuration(m.audio_ref) : 0;
    const count = 6;
    const spacing = dur > 0 ? Math.round(Math.min(180, Math.max(40, dur * 30 / count))) : 60;
    return { insp: r, kind: '间距', reason: '这段声音的节奏变成一排图形的间距', spacing, count };
  }
  return { insp: r, kind: '提示', reason: '这句可以放在画布旁作灵感提示', text: m.text || m.excerpt || '' };
}

function getAudioDuration(dataUrl) {
  return new Promise(resolve => {
    const a = new Audio();
    a.onloadedmetadata = () => resolve(a.duration || 0);
    a.onerror = () => resolve(0);
    a.src = dataUrl;
  });
}

function extractColors(dataUrl, count = 4) {
  return new Promise(resolve => {
    const img = new Image();
    img.onload = () => {
      const c = document.createElement('canvas');
      const w = 40, h = 40; c.width = w; c.height = h;
      const ctx = c.getContext('2d');
      ctx.drawImage(img, 0, 0, w, h);
      const d = ctx.getImageData(0, 0, w, h).data;
      const colors = [];
      for (let i = 0; i < d.length; i += 4 * 20) {
        const hex = '#' + [d[i], d[i+1], d[i+2]].map(x => x.toString(16).padStart(2, '0')).join('');
        if (!colors.includes(hex)) colors.push(hex);
        if (colors.length >= count) break;
      }
      resolve(colors);
    };
    img.onerror = () => resolve([]);
    img.src = dataUrl;
  });
}

function renderSuggestion(s) {
  const wrap = $('draft-suggestion');
  wrap.innerHTML = '';
  const info = document.createElement('div');
  info.className = 'sugg-info';
  info.textContent = '建议（' + s.kind + '）' + s.reason + ' · 来自「' + itemTitle(s.insp) + '」';
  wrap.appendChild(info);
  if (s.colors && s.colors.length) {
    const sw = document.createElement('div');
    sw.className = 'swatches';
    s.colors.forEach(c => { const d = document.createElement('div'); d.className = 'swatch'; d.style.background = c; sw.appendChild(d); });
    wrap.appendChild(sw);
  }
  if (s.text) {
    const t = document.createElement('div');
    t.className = 'sugg-text';
    t.textContent = '“' + s.text + '”';
    wrap.appendChild(t);
  }
  if (s.spacing) {
    const t = document.createElement('div');
    t.className = 'sugg-text';
    t.textContent = s.spacing;
    wrap.appendChild(t);
  }
  const btns = document.createElement('div');
  btns.className = 'sugg-btns';
  const accept = document.createElement('button');
  accept.className = 'home-btn'; accept.textContent = '接受';
  accept.onclick = () => acceptSuggestion(s);
  const swap = document.createElement('button');
  swap.className = 'home-btn create'; swap.textContent = '换一个';
  swap.onclick = recallForDraft;
  btns.appendChild(accept); btns.appendChild(swap);
  wrap.appendChild(btns);
}

async function acceptSuggestion(s) {
  if (!currentDraft.accepted) currentDraft.accepted = [];
  currentDraft.accepted.push({ inspiration_id: s.insp.inspiration_id, kind: s.kind, colors: s.colors || null, ref: s.ref || null, text: s.text || null, spacing: s.spacing || null, count: s.count || null });
  await saveDraft(currentDraft);
  toast('已接受');
}

// ===== 画布（任务 3.1）=====
let canvasEl, canvasCtx, canvasRef = null, elements = [], currentTool = 'pen', currentColor = '#2563eb', drawing = false, currentStroke = null, selectedIndex = -1, lastX = 0, lastY = 0;

function enterCanvas() {
  canvasEl = $('draw-canvas');
  canvasEl.width = canvasEl.clientWidth;
  canvasEl.height = canvasEl.clientHeight;
  canvasCtx = canvasEl.getContext('2d');
  elements = (currentDraft && currentDraft.elements) || [];
  currentStroke = null; canvasRef = null;
  const acc = (currentDraft && currentDraft.accepted) || [];
  const colors = [];
  acc.forEach(a => { if (a.colors) a.colors.forEach(c => { if (!colors.includes(c)) colors.push(c); }); if (a.ref && !canvasRef) canvasRef = a.ref; });
  if (!colors.length) colors.push('#2563eb', '#ef4444', '#16a34a', '#eab308');
  renderPalette(colors);
  // 从声音间距建议生成一排图形（仅当画布为空时）
  const spacingAcc = acc.find(a => a.kind === '间距' && a.spacing);
  if (spacingAcc && !elements.length) {
    const n = spacingAcc.count || 6;
    const gap = spacingAcc.spacing;
    const startX = (canvasEl.width - gap * (n - 1)) / 2;
    const y = canvasEl.height / 2;
    for (let i = 0; i < n; i++) elements.push({ type: 'circle', x: startX + gap * i, y, r: 16, color: '#ffffff' });
  }
  if (canvasRef) { $('canvas-ref').src = canvasRef; $('canvas-ref').style.display = 'block'; } else { $('canvas-ref').style.display = 'none'; }
  canvasEl.onpointerdown = e => { drawing = true; e.preventDefault(); startDraw(e); };
  canvasEl.onpointermove = e => { if (drawing) moveDraw(e); };
  canvasEl.onpointerup = endDraw;
  canvasEl.onpointerleave = endDraw;
  show('canvas-view');
  redraw();
}

function renderPalette(colors) {
  const p = $('palette'); p.innerHTML = '';
  colors.forEach(c => {
    const d = document.createElement('div');
    d.className = 'swatch' + (c === currentColor ? ' active' : '');
    d.style.background = c;
    d.onclick = () => { currentColor = c; renderPalette(colors); };
    p.appendChild(d);
  });
}

function getPos(e) { const r = canvasEl.getBoundingClientRect(); return { x: e.clientX - r.left, y: e.clientY - r.top }; }
function hitTest(x, y) {
  for (let i = elements.length - 1; i >= 0; i--) {
    const el = elements[i];
    let hit = false;
    if (el.type === 'circle') hit = Math.hypot(x - el.x, y - el.y) <= el.r + 6;
    else if (el.type === 'rect') hit = x >= el.x - 6 && x <= el.x + el.w + 6 && y >= el.y - 6 && y <= el.y + el.h + 6;
    else if (el.type === 'line') hit = distToSeg(x, y, el.x1, el.y1, el.x2, el.y2) < 8;
    else if (el.type === 'stroke') hit = el.points.some(p => Math.hypot(x - p.x, y - p.y) < 8);
    if (hit) return i;
  }
  return -1;
}
function distToSeg(px, py, x1, y1, x2, y2) {
  const dx = x2 - x1, dy = y2 - y1;
  const len2 = dx * dx + dy * dy;
  let t = len2 ? ((px - x1) * dx + (py - y1) * dy) / len2 : 0;
  t = Math.max(0, Math.min(1, t));
  return Math.hypot(px - (x1 + t * dx), py - (y1 + t * dy));
}
function moveElement(el, dx, dy) {
  if (el.type === 'circle' || el.type === 'rect') { el.x += dx; el.y += dy; }
  else if (el.type === 'line') { el.x1 += dx; el.y1 += dy; el.x2 += dx; el.y2 += dy; }
  else if (el.type === 'stroke') { el.points.forEach(p => { p.x += dx; p.y += dy; }); }
}
function startDraw(e) {
  const { x, y } = getPos(e);
  if (currentTool === 'select') { selectedIndex = hitTest(x, y); lastX = x; lastY = y; }
  else if (currentTool === 'erase') { const i = hitTest(x, y); if (i >= 0) { elements.splice(i, 1); redraw(); } }
  else if (currentTool === 'pen') currentStroke = { type: 'stroke', color: currentColor, points: [x, y] };
  else if (currentTool === 'circle') { elements.push({ type: 'circle', x, y, r: 40, color: currentColor }); redraw(); }
  else if (currentTool === 'square') { elements.push({ type: 'rect', x: x - 30, y: y - 30, w: 60, h: 60, color: currentColor }); redraw(); }
  else if (currentTool === 'line') currentStroke = { type: 'line', x1: x, y1: y, x2: x, y2: y, color: currentColor };
}
function moveDraw(e) {
  if (!drawing) return;
  const { x, y } = getPos(e);
  if (currentTool === 'select' && selectedIndex >= 0) { moveElement(elements[selectedIndex], x - lastX, y - lastY); lastX = x; lastY = y; redraw(); }
  else if (currentTool === 'pen' && currentStroke) { currentStroke.points.push(x, y); redraw(); }
  else if (currentTool === 'line' && currentStroke) { currentStroke.x2 = x; currentStroke.y2 = y; redraw(); }
}
function endDraw() { if (currentStroke) { elements.push(currentStroke); currentStroke = null; } selectedIndex = -1; redraw(); }

function drawEl(el) {
  canvasCtx.strokeStyle = el.color; canvasCtx.fillStyle = el.color; canvasCtx.lineWidth = 3;
  if (el.type === 'stroke') { canvasCtx.beginPath(); el.points.forEach((p, i) => i ? canvasCtx.lineTo(p.x, p.y) : canvasCtx.moveTo(p.x, p.y)); canvasCtx.stroke(); }
  else if (el.type === 'circle') { canvasCtx.beginPath(); canvasCtx.arc(el.x, el.y, el.r, 0, Math.PI * 2); canvasCtx.stroke(); }
  else if (el.type === 'rect') canvasCtx.strokeRect(el.x, el.y, el.w, el.h);
  else if (el.type === 'line') { canvasCtx.beginPath(); canvasCtx.moveTo(el.x1, el.y1); canvasCtx.lineTo(el.x2, el.y2); canvasCtx.stroke(); }
}
function redraw() { canvasCtx.clearRect(0, 0, canvasEl.width, canvasEl.height); elements.forEach(drawEl); if (currentStroke) drawEl(currentStroke); }
function clearCanvas() { elements = []; currentStroke = null; redraw(); }
function exportCanvas() { const a = document.createElement('a'); a.href = canvasEl.toDataURL('image/png'); a.download = '画作.png'; a.click(); }
function setTool(t) { currentTool = t; document.querySelectorAll('#tools .tool').forEach(b => b.classList.remove('active')); $('tool-' + t).classList.add('active'); }

$('enter-canvas').onclick = enterCanvas;
$('tool-pen').onclick = () => setTool('pen');
$('tool-circle').onclick = () => setTool('circle');
$('tool-square').onclick = () => setTool('square');
$('tool-line').onclick = () => setTool('line');
$('tool-select').onclick = () => setTool('select');
$('tool-erase').onclick = () => setTool('erase');
$('tool-clear').onclick = clearCanvas;
$('tool-export').onclick = exportCanvas;

function saveCanvas() {
  if (!currentDraft) return;
  currentDraft.elements = elements;
  saveDraft(currentDraft);
  toast('已保存画稿');
}

async function renderDrafts() {
  const list = await listDrafts();
  list.sort((a, b) => (b.created_at || '').localeCompare(a.created_at || ''));
  const wrap = $('draft-list');
  wrap.innerHTML = '';
  if (!list.length) { wrap.innerHTML = '<div class="empty">还没有画稿</div>'; return; }
  list.forEach(d => {
    const div = document.createElement('div');
    div.className = 'item';
    const body = document.createElement('div');
    body.className = 'item-body';
    const title = document.createElement('div');
    title.className = 'item-title';
    title.textContent = d.intent || '（从灵感开始）';
    const sub = document.createElement('div');
    sub.className = 'item-sub';
    sub.textContent = new Date(d.created_at).toLocaleString();
    body.appendChild(title); body.appendChild(sub);
    div.appendChild(body);
    div.onclick = () => showDraftPage(d);
    wrap.appendChild(div);
  });
}

$('tool-save').onclick = saveCanvas;
$('drafts-btn').onclick = () => { renderDrafts(); show('drafts'); };

// ===== 七个入口（任务 1.3 骨架）=====
const SOURCES = {
  music: [
    { key: 'local_audio', name: '本地音频', icon: '🎵' },
    { key: 'qq_music_link', name: 'QQ 音乐链接', icon: '🔗' },
  ],
  text: [
    { key: 'write_text', name: '写一句', icon: '✏️' },
    { key: 'pdf_excerpt', name: '摘一段 PDF', icon: '📄' },
    { key: 'wechat_article', name: '摘公众号文章', icon: '📰' },
  ],
  image: [
    { key: 'exhibition_photo', name: '看展拍照', icon: '📷' },
    { key: 'online_screenshot', name: '线上截图', icon: '🖼️' },
  ],
};
const SOURCE_NAMES = { exhibition_photo: '看展拍照', online_screenshot: '线上截图', local_audio: '本地音频', qq_music_link: 'QQ 音乐链接', write_text: '写一句', pdf_excerpt: 'PDF 摘录', wechat_article: '公众号摘录' };
function itemTitle(r) {
  const m = r.material || {};
  return m.text || m.excerpt || m.title || r.note || SOURCE_NAMES[r.source] || r.source;
}
function extractSongName(v) {
  const a = v.match(/《([^》]+)》/);
  if (a) return a[1].trim();
  const urlIdx = v.search(/https?:\/\//);
  const beforeUrl = urlIdx >= 0 ? v.slice(0, urlIdx) : v;
  const parts = beforeUrl.split(/[-–—]/);
  if (parts.length >= 2) return parts[0].trim();
  return '';
}
let currentQuery = '';
let currentInsp = null;
function matchInspiration(r, query) {
  const q = query.trim().toLowerCase();
  if (!q) return { hit: true, clues: [] };
  const clues = [];
  const checks = [
    ['标签', (r.tags || []).map(t => t.tag).join(' ')],
    ['点评', r.note || ''],
    ['内容', (r.material && (r.material.text || r.material.excerpt || r.material.title)) || ''],
    ['来源', SOURCE_NAMES[r.source] || ''],
    ['类型', r.type === 'music' ? '音乐' : r.type === 'text' ? '文字' : '画面'],
  ];
  for (const [label, val] of checks) {
    if (val && val.toLowerCase().includes(q)) clues.push(label);
  }
  return { hit: clues.length > 0, clues };
}

// ===== 首页列表 =====
async function renderList() {
  const list = await listInspirations();
  // 迁移：给没有标签的旧条目补生成标签
  for (const r of list) {
    if (!r.tags) { r.tags = generateTags(r); await saveInspiration(r); }
  }
  list.sort((a, b) => (b.created_at || '').localeCompare(a.created_at || ''));
  const q = currentQuery;
  const filtered = q.trim() ? list.filter(r => matchInspiration(r, q).hit) : list;
  const wrap = $('inspiration-list');
  wrap.innerHTML = '';
  const empty = $('empty');
  $('inspiration-list').style.display = filtered.length ? 'block' : 'none';
  empty.style.display = filtered.length ? 'none' : 'flex';
  empty.innerHTML = q.trim() ? '没找到相关灵感<br>换个词试试' : '还没有灵感<br>点下面「添加灵感」开始';
  filtered.forEach(r => {
    const div = document.createElement('div');
    div.className = 'item';
    const thumb = document.createElement('div');
    thumb.className = 'item-thumb';
    const img = r.material && (r.material.photo_ref || r.material.screenshot_ref);
    if (img) thumb.style.backgroundImage = `url(${img})`;
    else if (r.material && r.material.text) thumb.textContent = '📝';
    else if (r.type === 'music') thumb.textContent = '🎵';
    else thumb.textContent = '📦';
    const body = document.createElement('div');
    body.className = 'item-body';
    const title = document.createElement('div');
    title.className = 'item-title';
    title.textContent = itemTitle(r);
    const sub = document.createElement('div');
    sub.className = 'item-sub';
    const hasAudio = r.material && r.material.audio_ref;
    const m = matchInspiration(r, q);
    const clueStr = q.trim() && m.clues.length ? ' · 命中：' + m.clues.join('/') : '';
    sub.textContent = (SOURCE_NAMES[r.source] || r.source) + (hasAudio ? ' · 🎤 语音' : '') + clueStr + ' · ' + new Date(r.created_at).toLocaleString();
    body.appendChild(title); body.appendChild(sub);
    div.appendChild(thumb); div.appendChild(body);
    div.onclick = () => openDetail(r);
    wrap.appendChild(div);
  });
}

function openDetail(r) {
  currentInsp = r;
  const src = r.source;
  const m = r.material || {};
  const isText = src === 'write_text';
  const hasVoice = src === 'exhibition_photo';
  const isAudio = src === 'local_audio';
  const isLink = src === 'qq_music_link' || src === 'wechat_article' || src === 'pdf_excerpt';

  // 主内容区
  const showPhoto = !isText && !isAudio && !isLink;
  $('detail-photo').style.display = showPhoto ? 'block' : 'none';
  $('detail-text').style.display = (isText || isLink) ? 'block' : 'none';
  if (isText) $('detail-text').textContent = m.text;
  else if (isLink) $('detail-text').textContent = m.excerpt || m.title || SOURCE_NAMES[src];
  else if (showPhoto) $('detail-photo').src = (m.photo_ref || m.screenshot_ref) || '';

  // 出处链接
  const link = m.link || m.article_link || m.source_link;
  $('detail-link').style.display = link ? 'block' : 'none';
  if (link) $('detail-link').href = link;

  // 音频行：看展拍照（现场语音）或本地音频（试听）
  const showAudio = hasVoice || isAudio;
  $('detail-audio-line').style.display = showAudio ? 'flex' : 'none';
  $('audio-label').textContent = hasVoice ? '🎤 现场语音' : '🎵 音频试听';
  const a = $('detail-audio');
  const ar = m.audio_ref;
  if (showAudio && ar) {
    a.src = (typeof ar === 'string') ? ar : URL.createObjectURL(ar);
    a.style.display = 'block';
    $('detail-audio-none').style.display = 'none';
  } else {
    a.style.display = 'none'; a.removeAttribute('src');
    $('detail-audio-none').style.display = 'inline';
  }

  // 文字点评：写一句不显示，其余显示
  $('detail-note-line').style.display = isText ? 'none' : 'flex';
  $('detail-note').textContent = r.note || '（无）';

  let meta = (SOURCE_NAMES[src] || src) + ' · ' + new Date(r.created_at).toLocaleString();
  if (r.fragments && r.fragments[0] && r.fragments[0].page) meta += ' · 第 ' + r.fragments[0].page + ' 页';
  if (r.occurred_at) meta += ' · 拍摄 ' + new Date(r.occurred_at).toLocaleString();
  $('detail-meta').textContent = meta;
  const tagEl = $('detail-tags');
  if (r.tags && r.tags.length) {
    tagEl.textContent = r.tags.map(t => '#' + t.tag).join('  ');
    tagEl.style.display = 'block';
  } else {
    tagEl.style.display = 'none';
  }
  show('detail');
}

// ===== 导航 =====
document.querySelectorAll('.back').forEach(b => b.onclick = () => show(b.dataset.back));
$('add-btn').onclick = () => show('category');
$('search').oninput = e => { currentQuery = e.target.value; renderList(); };
$('create-btn').onclick = () => { $('create-intent').value = ''; $('create-go').disabled = true; show('create'); };
$('create-intent').oninput = e => { $('create-go').disabled = !e.target.value.trim(); };
$('create-voice').onclick = () => {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SR) { toast('此浏览器不支持语音输入，请手写'); return; }
  const rec = new SR();
  rec.lang = 'zh-CN';
  rec.onresult = e => {
    const text = e.results[0][0].transcript;
    $('create-intent').value = text;
    $('create-go').disabled = !text.trim();
  };
  rec.onerror = () => toast('语音识别失败');
  rec.start();
};
$('create-go').onclick = async () => {
  const intent = $('create-intent').value.trim();
  if (!intent) return;
  const draft = await createDraft(intent, null);
  showDraftPage(draft);
};
$('detail-create').onclick = async () => {
  if (!currentInsp) return;
  const draft = await createDraft('', currentInsp);
  showDraftPage(draft);
};
$('edit-note').onclick = () => {
  if (!currentInsp) return;
  const newNote = prompt('补一句点评', currentInsp.note || '');
  if (newNote === null) return;
  currentInsp.note = newNote.trim();
  currentInsp.version = (currentInsp.version || 1) + 1;
  currentInsp.tags = generateTags(currentInsp);
  saveInspiration(currentInsp).then(() => { openDetail(currentInsp); toast('点评已更新，标签已重新生成'); });
};
$('draft-recall').onclick = recallForDraft;
document.querySelectorAll('.cat').forEach(b => b.onclick = () => {
  const type = b.dataset.type;
  const list = SOURCES[type];
  $('source-title').textContent = type === 'music' ? '音乐' : type === 'text' ? '文字' : '画面';
  const wrap = $('source-list');
  wrap.innerHTML = '';
  list.forEach(s => {
    const btn = document.createElement('button');
    btn.className = 'cat';
    btn.innerHTML = `<span>${s.icon}</span>${s.name}`;
    btn.onclick = () => openSource(s.key);
    wrap.appendChild(btn);
  });
  show('source');
});

function openSource(key) {
  if (key === 'exhibition_photo') { show('camera'); initCamera(); }
  else if (key === 'write_text') { $('write-text').value = ''; $('write-save').disabled = true; show('write'); }
  else if (key === 'online_screenshot') { $('ss-preview').style.display = 'none'; $('ss-preview').removeAttribute('src'); $('ss-link').value = ''; $('ss-note').value = ''; $('ss-save').disabled = true; show('screenshot'); }
  else if (key === 'local_audio') { aiDataUrl = null; $('ai-player').style.display = 'none'; $('ai-player').removeAttribute('src'); $('ai-preview').style.display = 'none'; $('ai-note').value = ''; $('ai-save').disabled = true; show('audio-import'); }
  else if (key === 'qq_music_link') { $('qm-link').value = ''; $('qm-title').value = ''; $('qm-time').value = ''; $('qm-note').value = ''; $('qm-save').disabled = true; show('qq-music'); }
  else if (key === 'wechat_article') { $('wx-link').value = ''; $('wx-title').value = ''; $('wx-excerpt').value = ''; $('wx-note').value = ''; $('wx-save').disabled = true; show('wechat'); }
  else if (key === 'pdf_excerpt') { pfDataUrl = null; pfPdf = null; $('pf-name').textContent = ''; $('pf-page').value = ''; $('pf-excerpt').value = ''; $('pf-save').disabled = true; $('pf-canvas').style.display = 'none'; $('pf-preview-page').style.display = 'none'; show('pdf'); }
  else toast('「' + (SOURCE_NAMES[key] || key) + '」待实现（M1 后续）');
}

// ===== 看展拍照 =====
let videoStream = null, audioStream = null, recorder = null, chunks = [];
let recStart = 0, timerId = null, recording = false, interrupted = false;
let photoDataUrl = null, audioBlob = null, shutterPosMs = null, firstTime = true;

function supportedMime() {
  const t = ['audio/mp4', 'audio/webm;codecs=opus', 'audio/webm'];
  for (const x of t) if (MediaRecorder.isTypeSupported(x)) return x;
  return '';
}

async function initCamera() {
  try {
    videoStream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' } });
    $('preview').srcObject = videoStream;
    if (firstTime) {
      $('hint').classList.add('show');
      setTimeout(() => $('hint').classList.remove('show'), 3000);
      firstTime = false;
    }
  } catch (err) {
    $('album-btn').style.display = 'block';
    toast('相机不可用，可以从相册选图');
  }
}

async function startRecording() {
  if (recording) return;
  try { audioStream = await navigator.mediaDevices.getUserMedia({ audio: true }); }
  catch (err) { toast('麦克风未获准，只保留拍照'); return; }
  chunks = []; interrupted = false;
  const mime = supportedMime();
  recorder = new MediaRecorder(audioStream, mime ? { mimeType: mime } : {});
  recorder.ondataavailable = e => { if (e.data && e.data.size) chunks.push(e.data); };
  recorder.onstop = () => { audioBlob = new Blob(chunks, { type: mime }); };
  recorder.onerror = () => { interrupted = true; };
  recorder.start();
  recording = true; recStart = Date.now(); shutterPosMs = null;
  $('mic').classList.add('recording');
  $('rec-status').style.display = 'flex';
  $('done').style.display = 'block';
  buildWaveform();
  timerId = setInterval(() => {
    const s = Math.floor((Date.now() - recStart) / 1000);
    $('timer').textContent = Math.floor(s/60) + ':' + String(s%60).padStart(2,'0');
  }, 200);
}
function buildWaveform() {
  const w = $('waveform'); w.innerHTML = '';
  for (let i = 0; i < 16; i++) { const s = document.createElement('span'); s.style.animationDelay = (i*0.06)+'s'; w.appendChild(s); }
}

function capturePhoto() {
  const v = $('preview');
  const c = document.createElement('canvas');
  c.width = v.videoWidth; c.height = v.videoHeight;
  c.getContext('2d').drawImage(v, 0, 0);
  photoDataUrl = c.toDataURL('image/jpeg', 0.9);
  const f = $('flash'); f.classList.remove('on'); void f.offsetWidth; f.classList.add('on');
  setTimeout(() => f.classList.remove('on'), 160);
  $('thumb').style.backgroundImage = `url(${photoDataUrl})`;
  $('thumb').style.display = 'block';
  const s = $('shutter'); s.classList.remove('ripple'); void s.offsetWidth; s.classList.add('ripple');
  if (recording) { shutterPosMs = Date.now() - recStart; toast('已拍照，继续说'); }
  else goConfirm();
}

function done() { if (recording) stopRecording(); goConfirm(); }
function stopRecording() {
  if (recorder && recorder.state !== 'inactive') recorder.stop();
  recording = false; clearInterval(timerId);
  $('mic').classList.remove('recording'); $('rec-status').style.display = 'none'; $('done').style.display = 'none';
}

function goConfirm() {
  if (!photoDataUrl) { toast('先按快门拍一张'); return; }
  $('photo').src = photoDataUrl;
  const a = $('audio');
  if (audioBlob) { a.src = URL.createObjectURL(audioBlob); a.style.display = 'block'; }
  else a.style.display = 'none';
  $('append').style.display = interrupted ? 'block' : 'none';
  show('confirm');
}

// ===== 收下：落库 + 回成功页 =====
async function save() {
  const record = {
    inspiration_id: newId(),
    version: 1,
    type: 'image',
    source: 'exhibition_photo',
    material: { photo_ref: photoDataUrl, audio_ref: audioBlob || null },
    fragments: shutterPosMs != null ? [{ shutter_pos_ms: shutterPosMs }] : [],
    note: $('note-input').value.trim(),
    created_at: new Date().toISOString(),
    occurred_at: null,
    location: null,
  };
  try { await saveInspiration(record); }
  catch (err) { toast('保存失败：' + err.message); return; }
  stopAll();
  show('saved');
}

function retake() {
  audioBlob = null; photoDataUrl = null; shutterPosMs = null; interrupted = false;
  $('thumb').style.display = 'none'; $('append').style.display = 'none';
  show('camera');
  const v = $('preview');
  if (videoStream) { v.srcObject = videoStream; v.play().catch(() => {}); }
}

function appendRecord() {
  if (!audioBlob || !audioStream) { toast('没有可补录的录音'); return; }
  const mime = supportedMime();
  const rec = new MediaRecorder(audioStream, mime ? { mimeType: mime } : {});
  const c2 = [];
  rec.ondataavailable = e => { if (e.data && e.data.size) c2.push(e.data); };
  rec.onstop = () => {
    audioBlob = new Blob([audioBlob, new Blob(c2, { type: mime })], { type: mime });
    $('audio').src = URL.createObjectURL(audioBlob); toast('已补录并拼接');
  };
  rec.start();
  toast('补录中… 再说一句，然后点「补录一句」结束');
  const btn = $('append'); const orig = btn.onclick;
  btn.onclick = () => { rec.stop(); btn.onclick = orig; toast('补录结束'); };
}

function stopAll() {
  [videoStream, audioStream].forEach(s => { if (s) s.getTracks().forEach(t => t.stop()); });
  videoStream = audioStream = null;
}

// ===== 绑定 =====
$('mic').onclick = startRecording;
$('shutter').onclick = capturePhoto;
$('done').onclick = done;
$('album-btn').onclick = () => $('album-file').click();
$('album-file').onchange = e => {
  const f = e.target.files[0];
  if (!f) return;
  const reader = new FileReader();
  reader.onload = () => { photoDataUrl = reader.result; goConfirm(); };
  reader.readAsDataURL(f);
};
$('save').onclick = save;
$('retake').onclick = retake;
$('append').onclick = appendRecord;
$('again').onclick = () => { show('camera'); initCamera(); };
$('back-home').onclick = () => { renderList(); show('home'); };
$('write-text').oninput = e => { $('write-save').disabled = !e.target.value.trim(); };
$('write-save').onclick = async () => {
  const text = $('write-text').value.trim();
  if (!text) return;
  await saveInspiration({ inspiration_id: newId(), version: 1, type: 'text', source: 'write_text', material: { text }, fragments: [], note: '', created_at: new Date().toISOString(), occurred_at: null, location: null });
  renderList(); show('home');
};
let ssDataUrl = null, ssFileTime = null;
$('ss-pick').onclick = () => $('ss-file').click();
$('ss-file').onchange = e => {
  const f = e.target.files[0];
  if (!f) return;
  ssFileTime = f.lastModified ? new Date(f.lastModified).toISOString() : null;
  const reader = new FileReader();
  reader.onload = () => { ssDataUrl = reader.result; $('ss-preview').src = ssDataUrl; $('ss-preview').style.display = 'block'; $('ss-save').disabled = false; };
  reader.readAsDataURL(f);
};
$('ss-save').onclick = async () => {
  if (!ssDataUrl) return;
  await saveInspiration({ inspiration_id: newId(), version: 1, type: 'image', source: 'online_screenshot', material: { screenshot_ref: ssDataUrl, source_link: $('ss-link').value.trim() || null }, fragments: [], note: $('ss-note').value.trim(), created_at: new Date().toISOString(), occurred_at: ssFileTime, location: null });
  renderList(); show('home');
};
let aiDataUrl = null, aiDuration = 0;
$('ai-pick').onclick = () => $('ai-file').click();
$('ai-file').onchange = e => {
  const f = e.target.files[0];
  if (!f) return;
  const reader = new FileReader();
  reader.onload = () => {
    aiDataUrl = reader.result;
    const p = $('ai-player');
    p.src = aiDataUrl;
    p.style.display = 'block';
    p.onloadedmetadata = () => {
      aiDuration = p.duration || 0;
      $('ai-start').max = aiDuration; $('ai-end').max = aiDuration;
      $('ai-start').value = 0; $('ai-end').value = aiDuration;
      $('ai-start-val').textContent = '0s';
      $('ai-end-val').textContent = Math.round(aiDuration) + 's';
      $('ai-preview').style.display = 'block';
      $('ai-save').disabled = false;
    };
  };
  reader.readAsDataURL(f);
};
$('ai-start').oninput = () => {
  const s = +$('ai-start').value;
  if (s >= +$('ai-end').value) $('ai-end').value = s;
  $('ai-start-val').textContent = Math.round(s) + 's';
};
$('ai-end').oninput = () => {
  const e2 = +$('ai-end').value;
  if (e2 <= +$('ai-start').value) $('ai-start').value = e2;
  $('ai-end-val').textContent = Math.round(e2) + 's';
};
$('ai-preview').onclick = () => {
  const p = $('ai-player');
  const start = +$('ai-start').value, end = +$('ai-end').value;
  p.currentTime = start;
  p.play();
  const check = setInterval(() => { if (p.currentTime >= end) { p.pause(); clearInterval(check); } }, 100);
};
$('ai-save').onclick = async () => {
  if (!aiDataUrl) return;
  const start = Math.round(+$('ai-start').value * 1000), end = Math.round(+$('ai-end').value * 1000);
  await saveInspiration({ inspiration_id: newId(), version: 1, type: 'music', source: 'local_audio', material: { audio_ref: aiDataUrl }, fragments: end > start ? [{ start_ms: start, end_ms: end }] : [], note: $('ai-note').value.trim(), created_at: new Date().toISOString(), occurred_at: null, location: null });
  renderList(); show('home');
};
$('qm-link').oninput = e => {
  const v = e.target.value;
  $('qm-save').disabled = !v.trim();
  if (!$('qm-title').value.trim()) {
    const name = extractSongName(v);
    if (name) $('qm-title').value = name;
  }
};
$('qm-save').onclick = async () => {
  const link = $('qm-link').value.trim();
  if (!link) return;
  if (!/^https?:\/\/.+/.test(link)) { toast('链接格式不对，请粘贴以 http/https 开头的链接'); return; }
  const time = $('qm-time').value.trim();
  await saveInspiration({ inspiration_id: newId(), version: 1, type: 'music', source: 'qq_music_link', material: { link, title: $('qm-title').value.trim() || null }, fragments: time ? [{ time_point: time }] : [], note: $('qm-note').value.trim(), created_at: new Date().toISOString(), occurred_at: null, location: null });
  renderList(); show('home');
};
const wxReady = () => { $('wx-save').disabled = !($('wx-link').value.trim() && $('wx-excerpt').value.trim()); };
$('wx-link').oninput = wxReady;
$('wx-excerpt').oninput = wxReady;
$('wx-save').onclick = async () => {
  const link = $('wx-link').value.trim();
  const excerpt = $('wx-excerpt').value.trim();
  if (!link || !excerpt) return;
  await saveInspiration({ inspiration_id: newId(), version: 1, type: 'text', source: 'wechat_article', material: { article_link: link, title: $('wx-title').value.trim() || null, excerpt }, fragments: [], note: $('wx-note').value.trim(), created_at: new Date().toISOString(), occurred_at: null, location: null });
  renderList(); show('home');
};
let pfDataUrl = null, pfPdf = null;
$('pf-pick').onclick = () => $('pf-file').click();
$('pf-file').onchange = e => {
  const f = e.target.files[0];
  if (!f) return;
  // 存 data URL 用于保存
  const reader = new FileReader();
  reader.onload = () => { pfDataUrl = reader.result; $('pf-name').textContent = f.name; pfReady(); };
  reader.readAsDataURL(f);
  // 加载 PDF 用于预览
  const fr = new FileReader();
  fr.onload = async () => {
    try {
      pfPdf = await pdfjsLib.getDocument({ data: fr.result }).promise;
      $('pf-preview-page').style.display = 'block';
    } catch (err) { toast('无法打开这个 PDF，请换一个文件'); }
  };
  fr.readAsArrayBuffer(f);
};
const pfReady = () => { $('pf-save').disabled = !(pfDataUrl && $('pf-excerpt').value.trim()); };
$('pf-excerpt').oninput = pfReady;
$('pf-preview-page').onclick = async () => {
  if (!pfPdf) return;
  const pageNum = parseInt($('pf-page').value, 10) || 1;
  try {
    const page = await pfPdf.getPage(pageNum);
    const viewport = page.getViewport({ scale: 1 });
    const canvas = $('pf-canvas');
    const ctx = canvas.getContext('2d');
    canvas.width = viewport.width; canvas.height = viewport.height;
    await page.render({ canvasContext: ctx, viewport }).promise;
    canvas.style.display = 'block';
  } catch (err) { toast('第 ' + pageNum + ' 页不存在'); }
};
$('pf-save').onclick = async () => {
  const excerpt = $('pf-excerpt').value.trim();
  if (!pfDataUrl || !excerpt) return;
  const page = parseInt($('pf-page').value, 10);
  await saveInspiration({ inspiration_id: newId(), version: 1, type: 'text', source: 'pdf_excerpt', material: { pdf_ref: pfDataUrl, excerpt }, fragments: (page && page > 0) ? [{ page }] : [], note: '', created_at: new Date().toISOString(), occurred_at: null, location: null });
  renderList(); show('home');
};

// ===== 启动：渲染首页 =====
renderList();
