import test from 'node:test';
import assert from 'node:assert/strict';
import {fixture,selection} from './browser-fixture.mjs';

test('在操作页收藏鼓点甲，再选一段并重启 Codex',async t=>{
  const {host,f,page,el,hit,shown,values,selected,visit,favorite}=await fixture(t,{target:'beat-a'});
  await visit();
  await shown('primary');
  assert.equal(await el('primary').innerText(),'收藏选段');
  assert.equal(await el('secondary').innerText(),'收藏整首');
  for(const width of [320,390,550,840]){
    await page.setViewportSize({width,height:850});
    assert.ok(await f.locator('body').evaluate(b=>b.scrollWidth<=innerWidth));
  }
  assert.deepEqual(await selected(),[0,12]);
  const box=await el('left').boundingBox();
  const x=box.x+box.width/2, y=box.y+box.height/2;
  await page.mouse.move(x,y); await page.mouse.down();
  await page.mouse.move(x+70,y,{steps:4}); await page.mouse.up();
  assert.ok((await selected())[0]>0);
  await hit('full');
  await values(3.421,9);
  assert.deepEqual(await selected(),[3.421,9]);
  await el('left').press('ArrowLeft');
  assert.deepEqual(await selected(),[3.42,9]);
  await hit('loop');await hit('play');
  await f.getByText('停止试听').waitFor();
  await hit('play');await hit('loop');
  assert.equal((await favorite('span')).length,0);
  await hit('primary');
  await shown('again');
  const a=(await selection(page));
  assert.equal(a.duration_ms,5580);
  assert.equal(a.start_ms,3420);assert.equal(a.end_ms,9000);
  await hit('again');
  await shown('primary');
  await values(1,4.5);
  await hit('play');
  await f.getByText('停止试听').waitFor();
  await hit('cancel');
  await shown('again');
  assert.deepEqual((await favorite('span')).map(row=>row.id),[a.record.id]);
  await hit('again');await shown('primary');
  await values(1,4.5);
  await hit('primary');
  await shown('again');
  const b=(await selection(page));
  assert.deepEqual(b.source,a.source);
  assert.notEqual(b.record.id,a.record.id);
  assert.equal((await favorite('span')).length,2);
  assert.equal((await favorite('asset')).length,0);
  const manage=args=>host.client.run('manage_sound',args);
  const unclear=await manage({operation:'note-0',action:'text',target:[a.record,b.record],text:'像下雨'});
  assert.equal(unclear.saved,false);
  assert.equal(unclear.state,'choose');
  assert.deepEqual(unclear.choices.map(c=>[c.title,c.position.start_ms,c.position.end_ms,c.listen.target]),
    [['鼓点甲',3420,9000,a.record],['鼓点甲',1000,4500,b.record]]);
  assert.deepEqual((await host.client.run('read_library',{view:'expressions',...a.record})).records,[]);
  const preview=await host.client.run('open_sound',unclear.choices[0].listen);
  assert.equal(preview.start_ms,3420);
  const quotes=[];
  for(const text of ['像下雨','像有人在跑']){
    quotes.push(await manage({operation:'note-'+quotes.length,action:'text',target:a.record,text}));
  }
  const target={id:quotes[1].id,version:1};
  await manage({operation:'star',action:'favorite',target,active:true,expected:0});
  assert.deepEqual((await favorite('expression')).map(r=>r.id),[target.id]);
  await manage({operation:'unstar',action:'favorite',target,active:false,expected:1});
  const id=host.client.tid;
  await page.locator('#reopen').click();
  await page.getByText('新 Codex 会话已从收藏取回这段声音。').waitFor();
  await f.getByText('听听当时的声音').waitFor();
  await shown('play');
  assert.notEqual(host.client.tid,id);
  assert.deepEqual(await selected(),[1,4.5]);
  const read=args=>host.client.run('read_library',args).then(r=>r.records);
  const all=await read({view:'spans',...a.source});
  assert.deepEqual(all.map(row=>row.id),[a.record.id,b.record.id]);
  assert.deepEqual(all.map(row=>row.expressions.length),[2,0]);
  assert.deepEqual(await favorite('expression'),[]);
  const original=await host.client.run('open_sound',{intent:'listen',target:a.record});
  assert.deepEqual([original.start_ms,original.end_ms],[3420,9000]);
  const history=await read({view:'expressions',...a.record});
  for(const [i,q] of history.entries()){
    for(const k of ['id','text','created_at','author'])assert.equal(q[k],quotes[i][k]);
    assert.equal(q.sources[0].context.start_ms,3420);
    assert.deepEqual(q.sources[0].context.asset,a.source);
  }
  assert.equal(history.length,2);
  console.log('新会话先取 B 再取 A',b.duration_ms,a.duration_ms,'毫秒',history.map(r=>r.text));
});


test('创作入口临时取用、输入越界与显式收藏',async t=>{
  const {host,page,f,el,hit,shown,visit,values,favorite}=await fixture(t,{intent:'create',target:'beat-b'});
  await visit();
  assert.equal(await el('primary').innerText(),'用这一段');
  assert.equal(await el('secondary').innerText(),'收藏选段');
  for(const [a,b] of [[-1,5],[0,12.001],[4.5,4.5],[5,4]]){
    await values(a,b);assert.ok(await el('primary').isDisabled());
  }
  await values(1.25,6.25);
  await hit('primary');await f.getByText(/仅用于本次创作/).waitFor();
  assert.equal((await selection(page)).temporary,true);
  assert.equal((await selection(page)).duration_ms,5000);
  for(const kind of ['asset','span'])assert.deepEqual(await favorite(kind),[]);
  await visit();await shown('secondary');await values(1.25,6.25);await hit('secondary');
  await shown('again');
  assert.equal((await favorite('span')).length,1);
  assert.equal((await selection(page)).temporary,false);
});


test('授权的手鼓实录从文件选择器导入，删除副本后在新会话回听',async t=>{
  const {copyFile,unlink,readFile}=await import('node:fs/promises');
  const {host,root,page,f,el,hit,shown,visit,values,selected,favorite}=await fixture(t);
  const file=root+'/手鼓.wav';
  const original=new URL('../../../examples/open-sounds/djembe.wav',import.meta.url);
  await copyFile(original,file);
  await visit();
  await el('file').setInputFiles({name:'损坏.wav',mimeType:'audio/wav',buffer:Buffer.from('broken')});
  await f.locator('#status[data-error=true]').waitFor();
  assert.deepEqual(await favorite('asset'),[]);
  await el('file').setInputFiles(file);
  await shown('primary');
  assert.equal(await el('title').innerText(),'手鼓.wav');
  await values(1.235,5.678);
  await hit('primary');await shown('again');
  await unlink(file);
  const first=(await selection(page));
  await page.locator('#reopen').click();
  await page.getByText('新 Codex 会话已从收藏取回这段声音。').waitFor();
  await f.getByText('听听当时的声音').waitFor();await shown('play');
  assert.deepEqual(await selected(),[1.235,5.678]);
  await hit('play');await f.getByText('停止试听').waitFor();
  await f.getByText('试听选段').waitFor();
  const {source,request_id,selection_id}=await host.client.run('open_sound',{intent:'listen',target:first.source});
  const bytes=await host.client.run('sound_audio',{request_id,selection_id,source});
  assert.deepEqual(Buffer.from(bytes.audio,'base64'),await readFile(original));
  assert.deepEqual(await favorite('asset'),[]);
  assert.equal((await favorite('span')).length,1);
  console.log('实录已回听，完整文件逐字节一致',first.duration_ms,'毫秒');
});


test('同一宿主的两个页面各自跨会话回听，核对 Web Audio 实际参数',async t=>{
  const ctx=await fixture(t,{target:'beat-a'});
  const {host,page,visit,hit,values,shown}=ctx;
  await page.context().addInitScript(()=>{
    const start=AudioBufferSourceNode.prototype.start;
    AudioBufferSourceNode.prototype.start=function(...args){
      window.schedule=[...args,this.loop,this.loopStart,this.loopEnd];
      return start.apply(this,args);
    };
  });
  await visit();
  const other=await page.context().newPage();
  other.setDefaultTimeout(12000);
  await other.goto(host.url);
  const f=other.frameLocator('iframe');
  await f.locator('#primary:visible').waitFor();
  await values(3.42,9);await hit('primary');await shown('again');
  await f.locator('#start').fill("1.25");await f.locator('#end').fill('6.25');
  await f.locator('#primary').click();
  await f.locator('#again:visible').waitFor();
  for(const [tab,a,b] of [[page,3.42,9],[other,1.25,6.25]]){
    await tab.locator('#reopen').click();
    await tab.getByText('新 Codex 会话已从收藏取回这段声音。').waitFor();
    const frame=tab.frameLocator('iframe');
    await frame.getByText('听听当时的声音').waitFor();
    await frame.locator('#play').click();
    await frame.getByText('停止试听').waitFor();
    assert.deepEqual(await frame.locator('#play').evaluate(()=>window.schedule),
      [0,a,Math.round((b-a)*1000)/1000,false,a,b]);
    await frame.locator('#loop').click();
    await frame.getByText('停止试听').waitFor();
    assert.deepEqual(await frame.locator('#play').evaluate(()=>window.schedule),[0,a,true,a,b]);
    await frame.locator('#play').click();
  }
});

for(const format of ['mp3','m4a']){
  test('导入 '+format+' 的本地 WAV 副本，按试听位置在新会话取回',async t=>{
    const {execFileSync}=await import('node:child_process');
    const {fileURLToPath}=await import('node:url');
    const {existsSync,unlinkSync}=await import('node:fs');
    const tool=fileURLToPath(new URL('../../../.tonggan/asr/bin/ffmpeg',import.meta.url));
    const source=fileURLToPath(new URL('../../../examples/open-sounds/rain.wav',import.meta.url));
    const {root,visit,page,el,shown,hit,values,selected,f}=await fixture(t);
    const path=root+'/rain.'+format;
    execFileSync(existsSync(tool)?tool:'ffmpeg',['-v','error','-i',source,'-t','4',path]);
    await visit();await el('file').setInputFiles(path);await shown('primary');
    assert.match(await el('title').innerText(),/WAV 副本/);
    await values(0.45,2.25);
    await hit('play');await f.getByText('停止试听').waitFor();
    await hit('primary');await shown('again');
    unlinkSync(path);
    await page.locator('#reopen').click();
    await page.getByText('新 Codex 会话已从收藏取回这段声音。').waitFor();
    await shown('play');
    assert.deepEqual(await selected(),[0.45,2.25]);
  });
}
