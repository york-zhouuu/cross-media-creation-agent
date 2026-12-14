import Database from 'better-sqlite3';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const __dirname = dirname(fileURLToPath(import.meta.url));
const db = new Database(join(__dirname, '..', 'data.sqlite'));

db.exec(`
  CREATE TABLE IF NOT EXISTS inspirations (
    inspiration_id TEXT PRIMARY KEY,
    version INTEGER DEFAULT 1,
    type TEXT NOT NULL,
    source TEXT NOT NULL,
    material TEXT,
    fragments TEXT,
    note TEXT DEFAULT '',
    tags TEXT,
    created_at TEXT,
    occurred_at TEXT,
    location TEXT
  );
  CREATE TABLE IF NOT EXISTS drafts (
    draft_id TEXT PRIMARY KEY,
    intent TEXT DEFAULT '',
    source_inspiration_id TEXT,
    elements TEXT,
    accepted TEXT,
    created_at TEXT
  );
`);

export default db;
