import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {fixture} from '../sound/browser-fixture.mjs';

const rain=fileURLToPath(new URL('../../../examples/open-sounds/rain.wav',import.meta.url));
const qq='https://y.qq.com/n/ryqq/songDetail/0039MnYb0qxYhV';
const id=({id,version})=>({id,version});
async function setup(t,mode,mic=false,init){
  const ctx=await fixture(t,{mode},mic===true?rain:mic||undefined);
  const {page,host,el,f,hit}=ctx;
  if(init)await page.addInitScript(init);
  page.setDefaultTimeout(18000);
  await page.goto(host.url);
  const ready=async()=>{await f.locator('#save:enabled').waitFor()};
  await ready();
  const run=(tool,args)=>host.client.run(tool,args);
  const save=async()=>{
    await hit('save');
    await f.locator('#status[data-error=true],#save[hidden]').first().waitFor({state:'attached'});
    if(await el('status').getAttribute('data-error')==='true')throw Error(await el('status').innerText());
    return JSON.parse(await page.locator('#summary').getAttribute('data-record'));
  };
  const reopen=async()=>{
    const before=host.client.tid;
    await page.locator('#reopen').click();
    await page.getByText('新 Codex 会话已取回原记录。').waitFor();
    await ready();
    assert.notEqual(before,host.client.tid);
  };
  return {...ctx,run,save,reopen,search:async query=>(await run('search_capture',{query})).matches};
}

test('公众号的多处摘录、点评与原文分别取回',async t=>{
  const {el,hit,save,reopen,search}=await setup(t,'article');
  await el('url').fill('https://mp.weixin.qq.com/s/article-example');
  await el('body').fill('清晨🌧下起小雨，街角一盏灯。');
  for(const [a,b] of [[4,8],[11,14]]){
    await el('body').evaluate((body,[a,b])=>body.setSelectionRange(a,b),[a,b]);
    await hit('mark');
  }
  await el('note').fill('让我想起了回家');
  const saved=await save();
  assert.equal(saved.items.length,2);
  await reopen();
  assert.equal((await search('回家'))[0].target.id,saved.id);
  assert.equal((await search('下起小雨'))[0].target.id,saved.items[0].id);
  assert.ok((await el('history').innerText()).includes('回家'));
  assert.equal(await el('body').inputValue(),'清晨🌧下起小雨，街角一盏灯。');
  assert.equal(await el('external').locator('a').getAttribute('href'),'https://mp.weixin.qq.com/s/article-example');
});

test('自写文字可直接保存，试图提交空白不会写入',async t=>{
  const {el,hit,save,reopen,search,f,run}=await setup(t,'text');
  const args={operation:'human-note',text:'没有照片也想记一句'};
  const direct=await run('remember_text',args);
  assert.deepEqual(await run('remember_text',args),direct);
  await hit('save');await f.locator('#status[data-error=true]').waitFor();
  await el('body').fill('雨点像在给夜路打拍子。');
  const saved=await save();await reopen();
  assert.equal((await search('打拍子'))[0].target.id,saved.id);
  assert.equal((await search('没有照片'))[0].target.id,direct.id);
  assert.equal(await el('body').inputValue(),'雨点像在给夜路打拍子。');
});

test('PDF 有字页划选与无字页手录，跨页共用原件',async t=>{
  const {page,host,el,hit,f,save,reopen,search,run}=await setup(t,'pdf');
  const bytes=samplePDF();
  await el('upload').setInputFiles({name:'A book.pdf',mimeType:'application/pdf',buffer:bytes});
  await f.getByText('共 3 页').waitFor();
  await el('body').evaluate(b=>b.setSelectionRange(0,13));
  await hit('mark');await hit('next');
  await f.getByText(/请对照原页/).waitFor();
  await hit('next');await f.getByText(/没有提取到文字/).waitFor();
  await el('manual').fill('影子像一根小木棍');
  await hit('copy');
  const saved=await save();await reopen();
  assert.equal(await el('page').inputValue(),'3');
  assert.ok((await el('history').innerText()).includes('手录'));
  assert.equal((await search('小木棍'))[0].target.id,saved.id);
  const {records}=await run('read_library',{view:'spans',...saved.asset});
  assert.deepEqual(records.map(r=>[r.page,r.manual]),[[1,false],[3,true]]);
  assert.equal(records[0].excerpt,'Street lights');
  const first=await host.client.run('open_capture',{mode:'pdf',target:saved.items[0]});
  assert.equal(first.record.page,1);
  const original=await run('capture_action',{action:'file',request_id:first.request_id,payload:{target:saved.asset}});
  assert.deepEqual(Buffer.from(original.data,'base64'),bytes);
});


test('QQ 音乐在线检查、时间点和补录音轨，仅访问公开示例', {skip:process.env.TEST_QQ!=='1'}, async t=>{
  const {el,f,hit,save,reopen,run,search}=await setup(t,'qq');
  await el('url').fill(qq);await el('title').fill('第 38 秒');
  await el('time').fill('0:38');await el('note').fill('像玻璃珠落在桌面');
  await hit('verify');await f.locator('#check:not(:empty)').waitFor();
  const status=await el('check').innerText();
  console.log('QQ 音乐实际状态',status);
  if(status==='暂时无法核实'){
    await hit('save');await f.locator('#status[data-error=true]').waitFor();
    assert.equal(await el('note').inputValue(),'像玻璃珠落在桌面');
    await el('unknown').check();
  }
  const saved=await save();await reopen();
  assert.equal(await el('time').inputValue(),'38');
  assert.equal(await el('url').inputValue(),qq);
  assert.deepEqual((await search('玻璃珠'))[0].target,id(saved));
  assert.equal(await f.locator('#wave').count(),0);
  // Independent fixture to exercise a manual alignment, not a recording of this track.
  await el('local').setInputFiles(rain);
  await el('localTime').fill('3');
  await el('compare').evaluate(a=>a.readyState?true:new Promise(ok=>a.onloadedmetadata=()=>ok(true)));
  await hit('seek');await el('match').check();
  const link=await save();
  const record=async target=>(await run('read_library',{view:'record',...id(target)})).records[0];
  const a=await record(saved), b=await record(link.items[0]);
  assert.equal(a.at_ms,38000);assert.equal(b.at_ms,3000);
  assert.equal(a.playable,false);assert.equal(b.playable,true);
  assert.deepEqual(a.alignments,b.alignments);
});


// A deterministic PDF with two text pages and a third page containing graphics only.
function samplePDF(){
  const objects=['<< /Type /Catalog /Pages 2 0 R >>','<< /Type /Pages /Kids [4 0 R 6 0 R 8 0 R] /Count 3 >>',
    '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>'];
  for(const text of ['Street lights in the rain','Second page','']){
    objects.push('<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 200] /Resources << /Font << /F 3 0 R >> >> /Contents '+(objects.length+2)+' 0 R >>');
    const stream=text?'BT /F 14 Tf 12 130 Td ('+text+') Tj ET':'12 120 180 10 re f';
    objects.push('<< /Length '+stream.length+' >>\nstream\n'+stream+'\nendstream');
  }
  let pdf='%PDF-1.4\n',xref='xref\n0 10\n0000000000 65535 f \n';
  objects.forEach((obj,i)=>{
    xref+=String(pdf.length).padStart(10,'0')+' 00000 n \n';
    pdf+=(i+1)+' 0 obj\n'+obj+'\nendobj\n';
  });
  return Buffer.from(pdf+xref+'trailer\n<< /Root 1 0 R /Size 10 >>\nstartxref\n'+pdf.length+'\n%%EOF\n');
}


test('截图圈两处，改变窗口宽度，重新定位第二处',async t=>{
  const {page,el,f,hit,save,reopen,search,run}=await setup(t,'image');
  const png=await page.evaluate(()=>{
    const c=document.createElement('canvas');c.width=640;c.height=420;
    const g=c.getContext('2d');g.fillStyle='#143d4a';g.fillRect(0,0,640,420);
    g.fillStyle='#ffbd67';g.fillRect(75,80,140,100);g.fillRect(345,175,160,140);
    return c.toDataURL().split(',')[1];
  });
  await el('upload').setInputFiles({name:'风景.png',mimeType:'image/png',buffer:Buffer.from(png,'base64')});
  await el('photo').waitFor();
  const b=await el('photo').boundingBox();
  for(const [x,y] of [[.1,.1],[.5,.4]]){
    await page.mouse.move(b.x+x*b.width,b.y+y*b.height);await page.mouse.down();
    await page.mouse.move(b.x+(x+.32)*b.width,b.y+(y+.3)*b.height,{steps:4});await page.mouse.up();
  }
  await el('meta').locator('summary').click();
  await el('url').fill('https://example.org/video');await el('videoTime').fill('1.8');
  await el('location').fill('杭州');await el('note').fill('两盏灯');
  const saved=await save();assert.equal(saved.items.length,2);
  await page.setViewportSize({width:370,height:900});await reopen();
  assert.equal(await f.locator('.box').count(),2);
  const selected=await f.locator('.selected').boundingBox();
  const image=await el('photo').boundingBox();
  assert.ok(Math.abs((selected.x-image.x)/image.width-.5)<.02);
  assert.equal((await search('两盏灯'))[0].target.id,saved.items[1].id);
  const result=await run('read_library',{view:'spans',...saved.asset});
  assert.equal(result.records[0].original.video_ms,1800);
  assert.equal(result.records[0].original.location,'杭州');
  assert.deepEqual(result.records.map(r=>r.expressions.length),[0,1]);
});

test('拍照说一句，快门不断音，中断后补录，重开可听',async t=>{
  const {page,el,f,hit,save,reopen,run}=await setup(t,'image',true,()=>{
    const get=navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
    window.tracks=[];
    navigator.mediaDevices.getUserMedia=async args=>{
      const stream=await get(args);
      tracks.push(...stream.getTracks());return stream;
    };
  });
  await hit('talk');await f.getByText('停止录音').waitFor();
  await el('timer').filter({hasText:/[1-9]\d*\.\d 秒/}).waitFor();
  await hit('shutter');await el('photo').waitFor();
  const states=await el('rec').evaluate(()=>window.tracks.map(t=>[t.kind,t.readyState]));
  assert.deepEqual(states,[['video','ended'],['audio','live']]);
  await page.waitForTimeout(550);
  await el('rec').evaluate(()=>window.tracks.at(-1).dispatchEvent(new Event('ended')));
  await f.getByText(/录音中断/).waitFor();
  const duration=await el('take').evaluate(a=>a.duration);
  assert.equal(await el('transcribe').isChecked(),false);
  await el('transcribe').check();
  await hit('append');await f.getByText('停止录音').waitFor();
  await page.waitForTimeout(1100);await hit('rec');await el('review').waitFor();
  assert.equal(await el('transcribe').isChecked(),false);
  assert.ok(await el('rec').evaluate(()=>window.tracks.every(t=>t.readyState==='ended')));
  const receipt=await save();await reopen();
  await el('history').locator('audio').evaluate(async a=>{await a.play();a.pause()});
  const {records:[voice]}=await run('read_library',{view:'record',...receipt.notes[0]});
  assert.equal(voice.auto_transcribe,undefined);
  assert.ok(voice.shutter_ms>0&&voice.shutter_ms<voice.duration_ms);
  assert.ok(voice.duration_ms>duration*1000);
  console.log('快门与最终录音毫秒',voice.shutter_ms,voice.duration_ms);
});

test('相机和麦克风分别拒绝，仍能单拍或选相册',async t=>{
  const {el,f,hit,save,run}=await setup(t,'image',true,()=>{
    const get=navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
    let first=true;
    navigator.mediaDevices.getUserMedia=args=>{
      if(first||args.audio){first=false;return Promise.reject(new DOMException('拒绝','NotAllowedError'))}
      return get(args);
    };
  });
  await hit('camera');await f.getByText(/相机不可用/).waitFor();
  assert.ok(await el('upload').isEnabled());
  await hit('talk');await f.getByText(/麦克风未获授权/).waitFor();
  await hit('shutter');await el('photo').waitFor();
  const saved=await save();
  assert.deepEqual(saved.notes,[]);
  assert.deepEqual(saved.asset,id(saved));
  assert.deepEqual((await run('read_library',{view:'spans',...saved.asset})).records,[]);
});


test('快门后重录清除旧时刻，取消新任务不留素材',async t=>{
  const {el,hit,page,f,save,run}=await setup(t,'image',true);
  await hit('talk');await f.getByText('停止录音').waitFor();
  await page.waitForTimeout(450);await hit('shutter');await el('picture').waitFor();
  await page.waitForTimeout(450);await hit('rec');await el('review').waitFor();
  await hit('rec');await f.getByText('停止录音').waitFor();
  await page.waitForTimeout(950);await hit('rec');await el('review').waitFor();
  const saved=await save();
  const {records:[voice]}=await run('read_library',{view:'record',...saved.notes[0]});
  assert.ok(!('shutter_ms' in voice));
  const p=await run('open_capture',{mode:'image'});
  await run('capture_action',{request_id:p.request_id,action:'cancel'});
  assert.equal((await run('capture_result',{request_id:p.request_id})).state,'cancelled');
  assert.equal((await run('read_library',{view:'favorites',kind:'asset'})).records.length,1);
});


test('同一个本机库跨媒介保存，重开后用共同点评找回每种素材',async t=>{
  const {page,host,run}=await setup(t,'text');
  const png=await page.evaluate(()=>document.createElement('canvas').toDataURL().split(',')[1]);
  const captures=[];
  for(const [mode,values] of [
    ['image',{mime:'image/png',data:png,regions:[{x:.1,y:.2,w:.6,h:.2}]}],
    ['text',{text:'雨滴和霓虹'}],
    ['article',{url:'https://mp.weixin.qq.com/s/demo',text:'车窗里的光'}],
    ['pdf',{data:samplePDF().toString('base64'),marks:[{manual:true,page:3,excerpt:'长长的光'}]}],
  ]){
    const {request_id}=await run('open_capture',{mode});
    const payload={...values,note:'同一场雨'};
    const saved=await run('capture_action',{request_id,action:'save',payload});
    assert.deepEqual(await run('capture_action',{request_id,action:'save',payload}),saved);
    captures.push({mode,target:id(saved.record),request_id});
  }
  const old=host.client.tid;
  await page.reload();
  await page.frameLocator('iframe').locator('#save:enabled').waitFor();
  assert.notEqual(host.client.tid,old);
  const hits=(await run('search_capture',{query:'同一场雨'})).matches;
  assert.equal(hits.length,captures.length);
  for(const {mode,target,request_id} of captures){
    await assert.rejects(run('capture_result',{request_id}));
    assert.ok(hits.some(m=>m.mode===mode&&m.target.id===target.id));
    const r=await run('open_capture',{mode,target});
    assert.equal(r.notes[0].text,'同一场雨');
    assert.deepEqual(id(r.record),target);
  }
});

const speech=fileURLToPath(new URL('../../../.tonggan/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2024-07-17/test_wavs/zh.wav',import.meta.url));
test('桌面语音经允许后离线转写，回看纠正会更新检索依据', {
  skip:!existsSync(speech)&&'先运行 python3.11 scripts/setup-voice.py 安装模型样例'
},async t=>{
  const {page,el,f,hit,save,reopen,run,search}=await setup(t,'image',speech);
  await hit('talk');await f.getByText('停止录音').waitFor();
  await page.waitForTimeout(2100);await hit('shutter');await el('photo').waitFor();
  await page.waitForTimeout(3420);await hit('rec');await el('review').waitFor();
  await el('transcribe').check();
  const saved=await save(),target=saved.notes[0];
  for(let i=0;i<60;i++){
    const {job}=await run('read_traits',{target});
    if(job.state==='ready')break;
    assert.ok(['pending','running'].includes(job.state),JSON.stringify(job));
    await page.waitForTimeout(250);
  }
  await reopen();
  await f.getByText('纠正转写',{exact:true}).click();
  const text=f.getByLabel('纠正这段转写');
  assert.match(await text.inputValue(),/下午5点/);
  await text.fill('车一开，窗上的光往后跑');
  await f.getByText('保存纠正',{exact:true}).click();
  await f.getByText(/已纠正的转写/).waitFor();
  assert.equal((await search('下午5点')).length,0);
  const [match]=await search('有移动感的照片');
  assert.deepEqual(match.target,id(saved));
  assert.equal(match.traits[0].evidence[0].quote,'往后跑');
});
