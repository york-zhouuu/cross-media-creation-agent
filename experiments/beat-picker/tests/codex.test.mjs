import test from 'node:test';
import assert from 'node:assert/strict';
import {tmpdir} from 'node:os';
import {mkdtempSync} from 'node:fs';
import {join} from 'node:path';
import {connect} from '../codex-bridge.mjs';
test('独立测试库通过两个 Codex 会话分别确认和读取', {skip:process.env.TEST_CODEX!=='1'},async()=>{
 const testDir=mkdtempSync(join(tmpdir(),'tg-isolated-'));
 let client=await connect({testDir});
 try{
  assert.equal(client.desc._meta.ui.resourceUri,'ui://tonggan/rhythm-picker-v1.html');
  assert.ok((await client.widget()).includes('音乐选段'));
  const initial=await client.call('open_beat_picker');
  assert.strictEqual(initial.structuredContent.selection,null);
  const wanted={track_id:'beat-b',start_ms:1250,end_ms:6250};
  const selected=(await client.call('save_beat_selection',wanted)).structuredContent.selection;
  assert.equal(selected.beat_count,4);assert.equal(selected.start_ms,1250);assert.equal(selected.end_ms,6250);
  client.close();
  client=await connect({testDir});
  assert.deepEqual((await client.call('read_beat_selection')).structuredContent.selection,selected);
  assert.equal((await client.call('save_beat_selection',{...wanted,start_ms:8000})).isError,true);
  assert.deepEqual((await client.call('read_beat_selection')).structuredContent.selection,selected);
 }finally{client.close()}
});
