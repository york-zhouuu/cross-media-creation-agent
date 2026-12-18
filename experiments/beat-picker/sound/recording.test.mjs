import test from 'node:test';
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
import {fixture,selection} from './browser-fixture.mjs';
const rain=fileURLToPath(new URL('../../../examples/open-sounds/rain.wav',import.meta.url));

// Chrome provides the stream via getUserMedia, with the physical microphone disabled.
async function monitor(page){
  await page.addInitScript(()=>{
    const open=navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
    window.tracks=[];
    navigator.mediaDevices.getUserMedia=async opts=>{
      const stream=await open(opts);
      tracks.push(...stream.getTracks());
      return stream;
    };
  });
}
async function begin(ctx){
  await ctx.hit('rec');
  await ctx.f.getByText('停止录音').waitFor();
  await ctx.f.locator('#timer').filter({hasText:/[1-9]\d*\.\d 秒/}).waitFor();
}
async function stopped(ctx){
  const states=await ctx.el('rec').evaluate(()=>window.tracks.map(t=>t.readyState));
  assert.ok(states.length&&states.every(s=>s==='ended'));
}
async function capture(ctx){
  await begin(ctx);
  await ctx.hit('rec');
  await ctx.shown('review');
  await stopped(ctx);
  const duration=await ctx.el('take').evaluate(async a=>{
    await a.play();
    const result=a.duration;
    a.pause();
    return result;
  });
  assert.ok(Number.isFinite(duration)&&duration>0);
}
test('重录、放弃、中断、录音原件及口述在新会话可分别回听',async t=>{
  const ctx=await fixture(t,{intent:'record'},rain);
  const {host,page,el,f,hit,shown,visit,favorite,values}=ctx;
  await monitor(page);await visit();
  assert.equal(await el('rec').evaluate(()=>window.tracks.length),0);
  await capture(ctx);await hit('discard');
  assert.deepEqual(await favorite('asset'),[]);
  await begin(ctx);
  await el('rec').evaluate(()=>window.tracks.at(-1).dispatchEvent(new Event('ended')));
  await shown('review');await stopped(ctx);
  await f.getByText(/录音中断/).waitFor();
  assert.deepEqual(await favorite('asset'),[]);
  await capture(ctx);
  assert.deepEqual(await favorite('asset'),[]);
  await hit('accept');await shown('again');
  const asset=(await selection(page)).record;
  const [song]=await favorite('asset');
  assert.equal(song.source,'recording');assert.ok(song.captured_at);
  assert.equal(song.id,asset.id);
  await hit('again');await shown('primary');
  await values(.05,.45);await hit('primary');await shown('again');
  const span=(await selection(page)).record;
  await hit('again');await shown('primary');
  await values(.2,.7);await hit('primary');await shown('again');
  assert.equal((await favorite('span')).length,2);
  const comment=await fixture(t,{root:ctx.root,intent:'comment',target:span},rain);
  await monitor(comment.page);await comment.visit();
  assert.deepEqual(await comment.selected(),[.05,.45]);
  await capture(comment);await comment.hit('accept');
  await comment.f.getByText(/口述已保留/).waitFor();
  const voice=(await selection(comment.page)).record;
  await comment.page.locator('#reopen').click();
  await comment.page.getByText(/新 Codex 会话已从收藏/).waitFor();
  await comment.f.getByText('听听当时的声音').waitFor();
  await comment.shown('play');
  await comment.hit('play');
  await comment.f.getByText('停止试听').waitFor();
  const client=comment.host.client;
  const {records}=await client.run('read_library',{view:'expressions',...span});
  assert.equal(records.length,1);
  assert.equal(records[0].id,voice.id);
  assert.equal(records[0].sources[0].id,span.id);
  assert.ok(records[0].playable&&records[0].created_at);
  assert.deepEqual(await comment.favorite('asset'),[song]);
  const original=await client.run('open_sound',{intent:'listen',target:asset});
  assert.equal(original.duration_ms,song.duration_ms);
  assert.notEqual(records[0].id,song.id);
  console.log('录音原件',song.duration_ms,'毫秒，口述',records[0].duration_ms,'毫秒');
});
test('拒绝授权、设备缺失与主动取消',async t=>{
  const ctx=await fixture(t,{intent:'record'},rain);
  const {host,el,hit,f,visit,page,favorite}=ctx;
  await monitor(page);
  await visit();await begin(ctx);await hit('cancel');
  await f.getByText(/本次没有新增收藏/).waitFor();
  await stopped(ctx);
  assert.deepEqual(await favorite('asset'),[]);
  await visit();
  await el('rec').evaluate(()=>{navigator.mediaDevices.getUserMedia=()=>Promise.reject(new DOMException('no','NotFoundError'))});
  await hit('rec');await f.getByText(/可以改选 WAV 文件/).waitFor();
  assert.ok(await el('pick').isVisible());
  const row=await host.client.run('manage_sound',{action:'whole',operation:'a',target:'beat-a'});
  const target={id:row.id,version:row.version};
  const note=await fixture(t,{root:ctx.root,intent:'comment',target});
  await note.page.addInitScript(()=>{
    navigator.mediaDevices.getUserMedia=()=>Promise.reject(new DOMException('no','NotAllowedError'));
  });
  await note.visit();await note.hit('rec');await note.f.getByText(/可以给原来的片段写一句/).waitFor();
  await note.el('note').fill('像一群小人在跳舞');
  await note.hit('send');await note.f.getByText(/已记在这段声音下/).waitFor();
  const {records}=await host.client.run('read_library',{view:'expressions',...target});
  assert.equal(records.length,1);
  assert.equal(records[0].text,'像一群小人在跳舞');
});
