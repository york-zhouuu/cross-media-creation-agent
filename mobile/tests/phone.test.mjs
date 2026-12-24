import test from 'node:test';
import assert from 'node:assert/strict';
import {createRequire} from 'node:module';
import {mkdtempSync,existsSync,rmSync,readFileSync,unlinkSync,writeFileSync} from 'node:fs';
import {join} from 'node:path';
import {tmpdir} from 'node:os';
import {fileURLToPath} from 'node:url';
import {execFile} from 'node:child_process';
import {promisify} from 'node:util';
import {PNG} from 'pngjs';
import jsQR from 'jsqr';
import {startRelay} from '../relay.mjs';
import {digest} from '../protocol.mjs';
import {initialize,pair,receiver,revoke} from '../pairing.mjs';
import {syncOnce} from '../receiver.mjs';
import {connectSound} from '../../experiments/beat-picker/sound/client.mjs';
const {chromium}=createRequire(import.meta.url)(process.env.PLAYWRIGHT_PATH||'playwright');
const sample=name=>fileURLToPath(new URL('../../examples/'+name,import.meta.url));
const desk=fileURLToPath(new URL('../desk.mjs',import.meta.url));

async function ready(t,microphone=sample('open-sounds/rain.wav')){
  const root=mkdtempSync(join(tmpdir(),'tg-phone-')),library=join(root,'library');
  const config=initialize(library,'http://localhost');
  const relay=await startRelay({directory:join(root,'relay'),readerHash:await digest(config.reader)});
  config.origin=relay.origin;
  writeFileSync(join(library,'.mobile','receiver.json'),JSON.stringify(config));
  const qr=await pair(config);
  const png=PNG.sync.read(readFileSync(qr.png));
  const url=jsQR(png.data,png.width,png.height).data;
  const browser=await chromium.launch({headless:true,executablePath:process.env.BROWSER_PATH||undefined,
    args:['--mute-audio','--disable-background-networking','--use-fake-device-for-media-stream',
      '--use-fake-ui-for-media-stream','--use-file-for-fake-audio-capture='+microphone]});
  const errors=[];
  t.after(async()=>{
    await browser.close();relay.close();rmSync(root,{recursive:true,force:true});
    assert.deepEqual(errors,[]);
  });
  const context=await browser.newContext({viewport:{width:390,height:844},isMobile:true,hasTouch:true});
  const p=await context.newPage();
  p.on('pageerror',e=>{errors.push(e.message);console.error(e.message.slice(0,160))});
  p.setDefaultTimeout(9000);
  const el=id=>p.locator('#'+id);
  const hit=id=>el(id).click();
  const action=name=>p.locator('[data-action="'+name+'"]').click();
  const count=async(state,n)=>p.waitForFunction(({state,n})=>
    document.querySelectorAll('.entry[data-state="'+state+'"]').length===n,{state,n},{timeout:10000});
  await p.goto(url);
  t.diagnostic('已打开手机页面');
  await el('pair').waitFor();
  assert.equal(p.url(),relay.origin+'/');
  await hit('pair');await el('home').waitFor();
  await p.waitForFunction(()=>navigator.serviceWorker.controller!==null);
  t.diagnostic('手机已确认且离线页面可用');
  const poll=async n=>{await hit('refresh');await count('received',n)};
  const inbox=async()=> (await receiver(config)('inbox')).items;
  // The relay runs on this event loop. Keep serving while an independent CLI pulls.
  const receive=async()=>{
    await promisify(execFile)(process.execPath,[desk,'sync'],{timeout:20000,
      env:{...process.env,TONGGAN_LIBRARY:library}});
  };
  return {p,el,hit,action,count,poll,context,config,library,inbox,receive,qr,root};
}

test('扫码后离线保存和重开，草稿不上传，恢复后不依赖 Codex 接收',async t=>{
  const {p,el,hit,action,count,poll,context,library,inbox,receive}=await ready(t);
  for(const width of [320,390,768]){
    await p.setViewportSize({width,height:812});
    assert.ok(await p.evaluate(()=>document.body.scrollWidth<=innerWidth));
  }
  await context.setOffline(true);
  await action('text');
  await el('body').fill('蓝窗像海浪');await hit('draft');
  await count('draft',1);
  await action('text');
  await el('body').fill('在展厅听见雨');await hit('save');
  await count('local',1);
  await p.reload({timeout:6000});await count('draft',1);await count('local',1);
  assert.equal((await inbox()).length,0);
  await context.setOffline(false);await hit('refresh');
  await count('waiting',1);
  assert.equal((await inbox()).length,1);
  await p.getByText('继续补充').click();await el('note').fill('小船从窗户驶过');await hit('save');
  await count('waiting',2);await count('draft',0);
  await p.reload();await count('waiting',2);
  const listed=await inbox();
  assert.equal(listed.length,2);
  assert.equal(JSON.stringify(listed).includes('蓝窗'),false);
  await receive();await poll(2);
  assert.equal((await inbox()).length,0);
  const codex=await connectSound(library);
  try{
    const {records}=await codex.run('recent_mobile',{});
    assert.equal(records.length,2);
    const hit=(await codex.run('search_capture',{query:'小船'})).matches[0];
    const view=await codex.run('open_capture',{mode:hit.mode,target:hit.target});
    assert.equal(view.original.text,'蓝窗像海浪');
    assert.equal(view.notes[0].text,'小船从窗户驶过');
  }finally{codex.close()}
});

test('快门和语音、独立录音及 WAV 选段从手机进同一电脑库',async t=>{
  const {p,el,hit,action,count,receive,poll,library}=await ready(t);
  await action('image');await hit('talk');await p.getByText('停止录音').waitFor();
  await p.waitForTimeout(700);await hit('shutter');await el('photo').waitFor();
  await p.waitForTimeout(600);await hit('rec');await el('review').waitFor();
  await el('note').fill('会流动的蓝色');
  await hit('save');await count('waiting',1);
  await action('sound');await hit('rec');await p.getByText('停止录音').waitFor();
  await p.waitForTimeout(1100);await hit('rec');await el('review').waitFor();
  await hit('save');await count('waiting',2);
  await action('files');await p.getByText('WAV 音频').click();
  await el('upload').setInputFiles(sample('star-rhythm/beat-a.wav'));
  await el('from').fill('3.42');await el('to').fill('9');
  await hit('save');await count('waiting',3);await receive();await poll(3);
  const client=await connectSound(library);
  try{
    const {records}=await client.run('recent_mobile',{});
    assert.deepEqual(records.map(r=>r.mode),['sound','sound','image']);
    const original=await client.run('open_capture',{mode:'image',target:records[2].target});
    assert.equal(original.notes[0].text,'会流动的蓝色');
    const note=original.notes[1];
    assert.ok(note.shutter_ms>0&&note.shutter_ms<note.duration_ms);
    const span=await client.run('open_sound',{intent:'listen',target:records[0].target});
    assert.deepEqual([span.start_ms,span.end_ms],[3420,9000]);
    const recorded=await client.run('open_sound',{intent:'listen',target:records[1].target});
    assert.ok(recorded.duration_ms>0);
  }finally{client.close()}
});

test('图片、PDF、公众号和 QQ 音乐保留定位及未核实状态',async t=>{
  const {p,el,hit,action,count,poll,receive,library}=await ready(t);
  await action('files');await p.getByText('照片或截图').click();
  await el('upload').setInputFiles({name:'blue.png',mimeType:'image/png',
    buffer:PNG.sync.write(new PNG({width:320,height:180}))});
  await el('photo').waitFor();
  const box=await el('photo').boundingBox();
  await p.mouse.move(box.x+10,box.y+10);await p.mouse.down();
  await p.mouse.move(box.x+80,box.y+80);await p.mouse.up();
  await hit('save');await count('waiting',1);
  await action('links');await p.getByRole('button',{name:'QQ 音乐'}).click();
  await el('url').fill('https://y.qq.com/n/ryqq/songDetail/0039MnYb0qxYhV');await el('time').fill('0:38');
  await el('unknown').check();await hit('save');await count('waiting',2);
  await action('links');await p.getByText('公众号文章').click();
  await el('url').fill('https://mp.weixin.qq.com/s/example');
  await el('body').fill('一盏小灯');await hit('save');await count('waiting',3);
  await action('files');await p.getByText('PDF 文件').click();
  await el('upload').setInputFiles(fileURLToPath(new URL('../../docs/inspiration-library-architecture.pdf',import.meta.url)));
  await el('page').fill('3');await el('manual').fill('这是手录的例子');
  await hit('save');await count('waiting',4);
  await receive();await poll(4);
  const codex=await connectSound(library);
  try{
    const {records}=await codex.run('recent_mobile',{});
    const get=async i=>codex.run('open_capture',{mode:records[i].mode,target:records[i].target});
    assert.equal((await get(0)).record.page,3);
    assert.equal((await get(1)).original.text,'一盏小灯');
    assert.equal((await get(2)).record.at_ms,38000);
    assert.equal((await get(2)).record.verification.status,'unknown');
    assert.ok((await get(3)).record.region.w>0);
  }finally{codex.close()}
});

const mandarin=fileURLToPath(new URL('../../.tonggan/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2024-07-17/test_wavs/zh.wav',import.meta.url));
test('只拍照和说话，离线保存后按真实转写的时间线索跨会话找回局部与原声',
  {skip:!existsSync(mandarin)&&'先运行 python3.11 scripts/setup-voice.py 安装模型样例'},async t=>{
  const {p,el,hit,action,count,context,receive,poll,library}=await ready(t,mandarin);
  await context.setOffline(true);
  await action('image');await hit('talk');await p.getByText('停止录音').waitFor();
  await p.waitForTimeout(2300);await hit('shutter');await el('photo').waitFor();
  await p.waitForTimeout(3300);await hit('rec');await el('review').waitFor();
  assert.equal(await el('transcribe').isChecked(),false);
  await el('transcribe').check();
  await el('photo').scrollIntoViewIfNeeded();
  const box=await el('photo').boundingBox();
  await p.mouse.move(box.x+12,box.y+12);await p.mouse.down();
  await p.mouse.move(box.x+82,box.y+82);await p.mouse.up();
  await hit('draft');await count('draft',1);await p.reload();
  await p.getByText('继续补充').click();
  await el('voiceChoice').waitFor();
  assert.equal(await el('transcribe').isChecked(),true);
  assert.equal(await el('note').inputValue(),'');
  await hit('save');await count('local',1);await p.reload();await count('local',1);
  await context.setOffline(false);await hit('refresh');await count('waiting',1);
  await receive();await poll(1);
  const first=await connectSound(library);
  const query='17:00的照片';
  let target,voice,recording;
  try{
    const {records}=await first.run('recent_mobile',{});
    assert.equal(records.length,1);
    ({target}=records[0]);
    const view=await first.run('open_capture',{target,mode:'image'});
    assert.ok(view.record.region.w>0);
    assert.equal(view.notes.length,1);
    const note=view.notes[0];
    assert.ok(!note.text&&note.shutter_ms>0&&note.shutter_ms<note.duration_ms);
    voice={id:note.id,version:note.version};
    t.diagnostic(JSON.stringify({duration:note.duration_ms,shutter:note.shutter_ms,asr:note.transcription}));
    assert.equal(note.transcription.producer,'model');
    assert.ok(note.transcription.labels.includes('下午5点'));
    recording=await first.run('capture_action',{request_id:view.request_id,action:'file',payload:{target:voice}});
    assert.equal(recording.mime,'audio/wav');
    assert.equal(Buffer.from(recording.data,'base64').subarray(0,4).toString(),'RIFF');
  }finally{first.close()}
  const client=await connectSound(library);
  try{
    const {matches}=await client.run('search_capture',{query});
    assert.deepEqual(matches.map(m=>m.target),[target]);
    const tag=matches[0].traits.find(t=>t.label==='17:00');
    const trace=await client.run('trace_trait',{trait:{id:tag.id,version:tag.version}});
    assert.equal(trace.parents[0].producer,'model');
    assert.deepEqual(trace.parents[0].evidence[0].source,voice);
    assert.equal(trace.evidence[0].role,'spoken_clock');
    assert.equal(trace.evidence[0].quote,'下午5点');
    const view=await client.run('open_capture',{target,mode:'image'});
    const file=ref=>client.run('capture_action',{request_id:view.request_id,action:'file',payload:{target:ref}});
    assert.deepEqual(await file(voice),recording);
    assert.equal((await file(view.record.asset)).mime,'image/jpeg');
    const trait=view.notes[0].transcription.trait;
    await client.run('respond_trait',{operation:'adjust',trait,action:'correct',text:'窗上的光往后跑'});
    assert.equal((await client.run('search_capture',{query})).matches.length,0);
    assert.deepEqual((await client.run('search_capture',{query:'有移动感的画面'})).matches[0].target,target);
  }finally{client.close()}
});

test('PDF 页码越界，保留摘录和点评，离线修正后只收一次',async t=>{
  const {p,el,hit,action,count,poll,config,context,inbox,receive,library}=await ready(t);
  await action('files');await p.getByText('PDF 文件').click();
  await el('upload').setInputFiles(fileURLToPath(new URL('../../docs/inspiration-library-architecture.pdf',import.meta.url)));
  await el('page').fill('999');await el('manual').fill('这是手录的例子');
  await el('note').fill('这段像风吹过窗户');await hit('save');await count('waiting',1);
  const [old]=await inbox();
  assert.deepEqual(await syncOnce(config),[{state:'failed',reason:'invalid'}]);
  await hit('refresh');await count('failed',1);
  assert.deepEqual(await inbox(),[]);
  await context.setOffline(true);await p.reload();
  await p.getByText('修正页码',{exact:true}).click();await el('page').waitFor();
  assert.equal(await el('manual').inputValue(),'这是手录的例子');
  assert.equal(await el('note').inputValue(),'这段像风吹过窗户');
  await hit('save');await p.getByText(/之间的页码/).waitFor();
  await hit('back');await count('failed',1);
  await p.getByText('修正页码',{exact:true}).click();
  await el('page').fill('3');await hit('save');await count('local',1);
  await context.setOffline(false);await hit('refresh');await count('waiting',1);
  assert.notEqual((await inbox())[0].id,old.id);
  await receive();await poll(1);
  assert.deepEqual(await syncOnce(config),[]);
  const client=await connectSound(library);
  try{
    const {records}=await client.run('recent_mobile',{});
    assert.equal(records.length,1);
    const view=await client.run('open_capture',{mode:'pdf',target:records[0].target});
    assert.equal(view.record.page,3);
    assert.equal(view.record.excerpt,'这是手录的例子');
    assert.equal(view.notes[0].text,'这段像风吹过窗户');
  }finally{client.close()}
});

test('手机用本地 MP3 和 M4A 选段，电脑按同一 WAV 副本定位',async t=>{
  const {p,el,hit,action,count,poll,receive,root,library}=await ready(t);
  const tool=fileURLToPath(new URL('../../.tonggan/asr/bin/ffmpeg',import.meta.url));
  for(const [index,format] of ['mp3','m4a'].entries()){
    const path=join(root,'rain.'+format);
    await promisify(execFile)(existsSync(tool)?tool:'ffmpeg',['-v','error','-i',sample('open-sounds/rain.wav'),'-t','4',path]);
    await action('files');await p.getByText('WAV 音频',{exact:false}).click();
    await el('upload').setInputFiles(path);await el('sample').waitFor();
    await el('from').fill('0.45');await el('to').fill('2.25');
    await hit('preview');await hit('save');await count('waiting',index+1);
  }
  await receive();await poll(2);
  const client=await connectSound(library);
  try{
    const {records}=await client.run('recent_mobile',{});
    for(const row of records){
      assert.match(row.title,/WAV 副本/);
      const item=await client.run('open_sound',{intent:'listen',target:row.target});
      assert.deepEqual([item.start_ms,item.end_ms],[450,2250]);
    }
  }finally{client.close()}
});
