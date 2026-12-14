import { serve } from '@hono/node-server';
import { Hono } from 'hono';
import db from './db.js';
import { generateTags, generateSuggestion } from './ai/rules.js';

const app = new Hono();
const newId = p => p + '_' + Date.now().toString(36) + '_' + Math.random().toString(36).slice(2, 8);

const JSON_FIELDS = ['material', 'fragments', 'tags', 'elements', 'accepted'];

function normalize(rec) {
  const r = { ...rec };
  for (const k of JSON_FIELDS) {
    if (r[k] != null) r[k] = JSON.stringify(r[k]);
  }
  return r;
}
function parseRow(row) {
  const r = { ...row };
  for (const k of JSON_FIELDS) {
    if (r[k]) { try { r[k] = JSON.parse(r[k]); } catch { /* 忽略损坏数据 */ } }
  }
  return r;
}

// ===== 灵感 =====
app.get('/inspirations', c => {
  const rows = db.prepare('SELECT * FROM inspirations ORDER BY created_at DESC').all();
  return c.json(rows.map(parseRow));
});

app.post('/inspirations', async c => {
  const body = await c.req.json();
  const rec = {
    inspiration_id: body.inspiration_id || newId('insp'),
    version: 1,
    type: body.type,
    source: body.source,
    material: body.material ?? null,
    fragments: body.fragments ?? null,
    note: body.note ?? '',
    tags: body.tags || generateTags(body),
    created_at: body.created_at || new Date().toISOString(),
    occurred_at: body.occurred_at ?? null,
    location: body.location ?? null,
  };
  db.prepare(`INSERT INTO inspirations
    (inspiration_id, version, type, source, material, fragments, note, tags, created_at, occurred_at, location)
    VALUES (@inspiration_id, @version, @type, @source, @material, @fragments, @note, @tags, @created_at, @occurred_at, @location)`)
    .run(normalize(rec));
  return c.json(parseRow(rec), 201);
});

app.patch('/inspirations/:id', async c => {
  const id = c.req.param('id');
  const body = await c.req.json();
  const old = db.prepare('SELECT * FROM inspirations WHERE inspiration_id = ?').get(id);
  if (!old) return c.json({ error: 'not found' }, 404);
  const merged = { ...parseRow(old), ...body, version: (old.version || 1) + 1 };
  merged.tags = generateTags(merged); // 更新后重新生成标签
  db.prepare(`UPDATE inspirations SET
    version=@version, type=@type, source=@source, material=@material, fragments=@fragments,
    note=@note, tags=@tags, created_at=@created_at, occurred_at=@occurred_at, location=@location
    WHERE inspiration_id=@inspiration_id`).run(normalize(merged));
  return c.json(merged);
});

// ===== 画稿 =====
app.get('/drafts', c => {
  const rows = db.prepare('SELECT * FROM drafts ORDER BY created_at DESC').all();
  return c.json(rows.map(parseRow));
});

app.post('/drafts', async c => {
  const body = await c.req.json();
  const rec = {
    draft_id: body.draft_id || newId('draft'),
    intent: body.intent ?? '',
    source_inspiration_id: body.source_inspiration_id ?? null,
    elements: body.elements ?? null,
    accepted: body.accepted ?? null,
    created_at: body.created_at || new Date().toISOString(),
  };
  db.prepare(`INSERT INTO drafts (draft_id, intent, source_inspiration_id, elements, accepted, created_at)
    VALUES (@draft_id, @intent, @source_inspiration_id, @elements, @accepted, @created_at)`)
    .run(normalize(rec));
  return c.json(parseRow(rec), 201);
});

app.patch('/drafts/:id', async c => {
  const id = c.req.param('id');
  const body = await c.req.json();
  const old = db.prepare('SELECT * FROM drafts WHERE draft_id = ?').get(id);
  if (!old) return c.json({ error: 'not found' }, 404);
  const merged = { ...parseRow(old), ...body };
  db.prepare(`UPDATE drafts SET intent=@intent, source_inspiration_id=@source_inspiration_id,
    elements=@elements, accepted=@accepted, created_at=@created_at WHERE draft_id=@draft_id`)
    .run(normalize(merged));
  return c.json(merged);
});

// ===== AI 接口（规则版）=====
app.post('/ai/tags', async c => {
  const body = await c.req.json();
  return c.json({ tags: generateTags(body) });
});

app.post('/ai/suggestion', async c => {
  const body = await c.req.json();
  return c.json(generateSuggestion(body));
});

app.get('/', c => c.text('跨媒介创作 Agent 后端已运行'));

const port = Number(process.env.PORT || 3000);
serve({ fetch: app.fetch, port }, info => {
  console.log(`后端运行在 http://localhost:${info.port}`);
});
