import test from 'node:test';
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {mkdtemp,rm,writeFile} from 'node:fs/promises';
import {existsSync,readFileSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {fileURLToPath} from 'node:url';
import {setTimeout as sleep} from 'node:timers/promises';
import {Client} from '@modelcontextprotocol/sdk/client/index.js';
import {StdioClientTransport} from '@modelcontextprotocol/sdk/client/stdio.js';
import {connectSound} from './client.mjs';
import {fixture} from './browser-fixture.mjs';

const python=process.env.PYTHON_BIN||'python3';
const seed=root=>JSON.parse(execFileSync(python,[
  fileURLToPath(new URL('../../../tests/discovery_demo.py',import.meta.url)),root]));
const find=(client,options)=>client.run('discover_inspirations',{operation:crypto.randomUUID(),mode:'search',...options});
const args=(p,action,more={})=>({session_id:p.session_id,revision:p.revision,operation:crypto.randomUUID(),action,...more});
const step=(client,...inputs)=>client.run('continue_discovery',args(...inputs));
const ids=p=>p.groups.map(g=>g.target);
const handles=p=>p.groups.map(g=>g.handle);
const pick=(c,p)=>step(c,p,'select',{items:handles(p)});
const use=(c,p,use,opts={})=>step(c,p,'consume',{selection_id:p.selection_id,use,...opts});
const query='上周在展厅拍的、有移动感的窗户';
async function scratch(t){
  const dir=await mkdtemp(join(tmpdir(),'tg-p3-'));
  t.after(()=>rm(dir,{recursive:true,force:true}));
  return dir;
}
async function audio(c,p,slot,note){
  const info=await c.run('open_sound',{intent:'listen',discovery_id:p.selection_id,slot,note});
  const {request_id,selection_id,source}=info;
  const input={request_id,selection_id,source};
  const r=await c.call('sound_audio',input);
  assert.ok(r._meta?.audio);
  assert.ok(!r.structuredContent);
  const buf=Buffer.from(r._meta.audio,'base64');
  assert.equal(buf.toString('ascii',0,4),'RIFF');
  assert.equal((buf.length-44)*1000/buf.readUInt32LE(28),info.duration_ms);
  return {info,input};
}

test('P3 · 两个 Codex 进程从手机接收、搜索、关联、换伴到保存并重新发现',{timeout:60000},async t=>{
  const dir=await scratch(t);
  const sample=seed(dir);
  const a=await connectSound(dir);
  t.after(()=>a.close());
  const b=await connectSound(dir);
  t.after(()=>b.close());
  assert.deepEqual((await a.run('recent_mobile',{})).records[0].target,sample.w);
  const result=await find(a,{query});
  assert.deepEqual(ids(result),[sample.w]);
  assert.equal((await step(b,result,'next')).status,'expired');
  const image=await pick(a,result);
  const view=await a.run('open_capture',{mode:'image',discovery_id:image.selection_id});
  const file={request_id:view.request_id,action:'file',payload:{target:view.discovery.asset}};
  const png=await a.call('capture_action',file);
  assert.ok(png._meta?.data.startsWith('iVBOR'));
  assert.equal(view.discovery.position.region.x,0.1);
  const {info}=await audio(a,image,0,sample.voice);
  assert.deepEqual(info.target,sample.voice);
  const h=await step(a,image,'pivot',{mode:'related',items:handles(image),page_size:5});
  assert.ok(ids(h).some(r=>r.id===sample.c.id));
  const oldFile=await a.call('capture_action',file);
  assert.ok(oldFile.isError&&!oldFile._meta?.data);
  const anchor=h.anchor.handle;
  const prior=h.groups.find(g=>g.target.id===sample.a.id).handle;
  const changed=await step(a,h,'pivot',{items:[anchor,prior],mode:'explore',locked:0,replace:1,
    filters:{media:['sound']}});
  assert.deepEqual(ids(changed),[sample.w,sample.b]);
  const old=await step(a,changed,'back');
  assert.deepEqual(ids(old),[sample.w,sample.a]);
  const combo=await use(a,await pick(a,old),'together');
  assert.equal(combo.hint,null);
  const send=await use(a,combo,'handoff');
  assert.deepEqual(send.handoff.map(item=>item.target),ids(old));
  assert.deepEqual(send.handoff[1].position,{start_ms:1000,end_ms:9000});
  const clip=await audio(a,send,1);
  assert.equal(clip.info.origin_ms,1000);
  assert.equal(clip.info.duration_ms,8000);
  const hintOperation=crypto.randomUUID();
  const hinted=await use(a,send,'hint',{confirmed:true,operation:hintOperation});
  assert.ok(hinted.hint);
  const text='我把窗户留给最后一盏灯';
  const save=args(hinted,'consume',{selection_id:hinted.selection_id,use:'keep',confirmed:true,text,hint_operation:hintOperation});
  const saved=await a.run('continue_discovery',save);
  assert.equal(saved.saved.author,'child');
  assert.deepEqual((await a.run('continue_discovery',save)).saved,saved.saved);
  await step(a,saved,'close');
  const expired=await a.call('sound_audio',clip.input);
  assert.ok(expired.isError&&!expired._meta?.audio);
  const next=await find(b,{query:text,filters:{expressions_only:true}});
  assert.deepEqual(ids(next),[saved.saved.record]);
  assert.equal(next.groups[0].proposed_by,hinted.producer);
  assert.equal(next.groups[0].rewritten_by,'child');
  const links=await step(b,next,'pivot',{items:handles(next),mode:'related'});
  for(const id of [sample.w.id,sample.a.id])assert.ok(ids(links).some(r=>r.id===id));
});

test('P3 · 原框位置、原声范围及缓存重播撤权',{timeout:50000},async t=>{
  for(const image of [true,false]){
    let sample,selected,connection;
    const host=await fixture(t,{...(image?{mode:'image'}:{intent:'listen'}),
      selectDiscovery:async c=>{
        connection=c;
        selected=await pick(c,await find(c,{direct:image?sample.w:sample.a}));
        return {discovery_id:selected.selection_id};
      }});
    sample=seed(host.root);
    if(image){
      await host.page.goto(host.host.url);
      const box=host.f.locator('#history .box.selected');
      await box.waitFor();
      assert.match(await box.getAttribute('style'),/left: 10%/);
      assert.match(await host.el('history').textContent(),/往后跑/);
      await host.hit('cancel');
      await box.waitFor({state:'detached'});
      continue;
    }
    await host.visit();
    assert.match(await host.el('duration').innerText(),/原声 1.*9/);
    await host.hit('play');
    await host.shown('cursor');
    assert.ok(await host.el('loop').isDisabled());
    assert.ok(await host.el('loop').isHidden());
    await host.hit('play');
    await step(connection,selected,'close');
    await host.hit('play');
    await host.el('sound').waitFor({state:'hidden'});
    assert.equal(await host.el('title').innerText(),'');
    assert.equal(await host.el('peaks').innerHTML(),'');
    await host.hit('cancel');
    await host.el('cancel').waitFor({state:'hidden'});
  }
});


async function server(t,dir,executable,env={}){
  const client=new Client({name:'p3-integration',version:'1'});
  const transport=new StdioClientTransport({command:process.execPath,
    args:[fileURLToPath(new URL('server.mjs',import.meta.url)),dir,executable],
    env:{...process.env,...env}});
  await client.connect(transport);
  t.after(()=>client.close());
  const run=async(name,input,signal)=>{
    const r=await client.callTool({name,arguments:input},undefined,{signal});
    if(r.isError)throw Error(r.content[0].text);
    return r.structuredContent;
  };
  return {run,call:(name,input)=>client.callTool({name,arguments:input}),client};
}

test('P3 · 关闭发现工具后仍能用原入口查询',{timeout:15000},async t=>{
  const root=await scratch(t);
  seed(root);
  const c=await server(t,root,python,{TONGGAN_DISCOVERY:'0'});
  const names=(await c.client.listTools()).tools.map(t=>t.name);
  assert.ok(!names.includes('discover_inspirations')&&!names.includes('continue_discovery'));
  assert.ok((await c.run('search_capture',{query:'窗户'})).matches.length);
});

test('P3 · 实际 MCP 在串行工作进程返回前取消提示与慢查询',{timeout:20000},async t=>{
  const dir=await scratch(t);
  const {w,a}=seed(dir);
  const worker=join(dir,'delay');
  await writeFile(worker,`#!/usr/bin/env `+python+`
import sys,os,time
from pathlib import Path
sys.path.insert(0,os.getcwd())
sys.argv=sys.argv[3:]
from tonggan.traits.session import TraitSession
from tonggan.discovery.session import Discovery
from tonggan.sound import serve
def barrier(name):
    root=Path(__file__).parent
    (root/name).touch()
    deadline=time.monotonic()+4
    while not (root/(name+'.release')).exists() and time.monotonic()<deadline:
        time.sleep(.01)
    (root/(name+'.done')).touch()
mix=TraitSession.mix
discover=Discovery.discover
def delayed(self,*args,**kw):
    if kw.get("style")=="imagine":barrier("swap" if kw.get("intent")=="swap" else "hint")
    return mix(self,*args,**kw)
def slow(self,*args,**kw):
    if kw.get("query")=="慢查询":barrier("slow")
    return discover(self,*args,**kw)
TraitSession.mix=delayed
Discovery.discover=slow
serve()
`,{mode:0o700});
  async function started(name){
    for(let i=0;i<200&&!existsSync(join(dir,name));i++)await sleep(10);
    assert.ok(existsSync(join(dir,name)));
  }
  const c=await server(t,dir,worker);
  const p=await find(c,{query});
  const h=await step(c,p,'pivot',{items:handles(p),mode:'related',page_size:5});
  const x=await step(c,h,'pivot',{items:[h.anchor.handle,h.groups.find(g=>g.target.id===a.id).handle],
    mode:'explore',locked:0,replace:1,filters:{media:['sound']}});
  const pair=await use(c,await pick(c,await step(c,x,'back')),'together');
  const hint=args(pair,'consume',{selection_id:pair.selection_id,use:'hint',confirmed:true});
  const pending=c.run('continue_discovery',hint);
  await started('hint');
  assert.equal((await c.run('continue_discovery',hint)).status,'pending');
  assert.equal((await c.run('continue_discovery',{...hint,intent:'不同'})).status,'stale');
  const stale=step(c,{...pair,revision:pair.revision-1},'swap',{replace:1});
  const cancelOp=args(pair,'cancel_hint',{hint_operation:hint.operation});
  const cancel=c.run('continue_discovery',cancelOp);
  assert.deepEqual(await pending,{status:'cancelled'});
  assert.ok(!existsSync(join(dir,'hint.done')));
  await writeFile(join(dir,'hint.release'),'');
  assert.equal((await stale).status,'stale');
  const resumed=await cancel;
  assert.equal(resumed.locked,0);
  assert.deepEqual(ids(resumed),[w,a]);
  assert.ok(!resumed.hint);
  assert.equal((await audio(c,resumed,1)).info.duration_ms,8000);
  const signal=new AbortController();
  const slow=c.run('discover_inspirations',{operation:'slow',mode:'search',query:'慢查询'},signal.signal);
  await started('slow');
  signal.abort();
  await assert.rejects(slow);
  assert.ok(!existsSync(join(dir,'slow.done')));
  const fresh=find(c,{direct:w});
  await writeFile(join(dir,'slow.release'),'');
  assert.deepEqual(ids(await fresh),[w]);
  assert.equal((await audio(c,resumed,1)).info.duration_ms,8000);
  const newer=await use(c,resumed,'hint',{confirmed:true,operation:'newer'});
  assert.ok(newer.hint);
  assert.equal((await c.run('continue_discovery',cancelOp)).status,'stale');
  assert.equal((await use(c,resumed,'hint',{confirmed:true,operation:'newer'})).replayed,true);
  const late=use(c,newer,'hint',{confirmed:true,intent:'swap'});
  await started('swap');
  const changed=step(c,newer,'restart',{confirmed:true});
  assert.deepEqual(await late,{status:'cancelled'});
  assert.ok(!existsSync(join(dir,'swap.done')));
  await writeFile(join(dir,'swap.release'),'');
  const after=await changed;
  assert.deepEqual(ids(after)[0],w);
  assert.notDeepEqual(ids(after)[1],a);
  assert.ok(!after.hint&&!after.selection_id);
  assert.ok(!(await step(c,after,'back')).hint);

  // Deliver the second response first. Only the accepted revision carries new handles.
  const first=await find(c,{mode:'explore',count:2});
  const actions=await Promise.all([0,1].map(()=>step(c,first,'swap',{replace:1})));
  assert.equal(actions.filter(r=>r.status==='stale').length,1);
  let screen=first;
  for(const page of actions.reverse()){
    if(page.groups&&page.revision>screen.revision)screen=page;
  }
  assert.equal(screen.revision,first.revision+1);
  assert.deepEqual(ids(await pick(c,screen)),ids(screen));
});



test('P3 · 当前会话中文件、页码和声音逐次检查权限',{timeout:20000},async t=>{
  const root=await scratch(t);
  const {w,a}=seed(root);
  const worker=join(root,'reader');
  // Only the test worker changes the local permission view. There is no MCP override.
  await writeFile(worker,`#!/usr/bin/env `+python+`
import os,sys
from pathlib import Path
sys.path.insert(0,os.getcwd())
sys.argv=sys.argv[3:]
from tonggan.records import Library,ref
from tonggan.sound import serve
from tonggan.discovery.session import Discovery
from base64 import b64encode
with Library(sys.argv[1]) as lib:
    data=Path("docs/inspiration-library-architecture.pdf").read_bytes()
    lib.save("pdf","bundle",mode="pdf",payload=dict(data=b64encode(data).decode(),
        marks=[dict(page=3,manual=True,excerpt="第三页样本")]))
expire=Discovery.expire
def refresh(self):
    deny=Path(sys.argv[1])/"deny"
    self.lib.blocked={deny.read_text()} if deny.exists() else set()
    expire(self)
Discovery.expire=refresh
serve()
`,{mode:0o700});
  const c=await server(t,root,worker);
  for(const [action,options] of [['file',{direct:w}],['page',{query:'第三页样本'}],['audio',{direct:a}]]){
    const sel=await pick(c,await find(c,options));
    const item=sel.groups[0];
    const discovery_id=sel.selection_id;
    let tool,params,field;
    if(action==='audio'){
      tool='sound_audio';
      params=(await audio(c,sel,0)).input;
      field='audio';
    }else{
      const {request_id}=await c.run('open_capture',{mode:item.mode,discovery_id});
      tool='capture_action';
      params={request_id,action,payload:action==='file'?{target:item.asset}:{page:3}};
      field=action==='file'?'data':'png';
    }
    const allowed=await c.call(tool,params);
    const media=allowed._meta[field];
    assert.ok(media.length>40);
    assert.ok(!JSON.stringify(allowed.content).includes(media.slice(0,40)));
    await writeFile(join(root,'deny'),item.target.id);
    for(let i=0;i<2;i++){
      const denied=await c.call(tool,params);
      assert.ok(denied.isError&&!denied.structuredContent&&!denied._meta?.[field]);
      assert.ok(!JSON.stringify(denied).includes(media.slice(0,40)));
      await rm(join(root,'deny'),{force:true});
    }
  }
});


test('P3 · 三件一起选时可读第三件，取用不能跨到选择之外',{timeout:12000},async t=>{
  const dir=await scratch(t);
  seed(dir);
  const c=await server(t,dir,python);
  for(const text of ['渡口的风','渡口的雨','渡口的光']){
    await c.run('remember_text',{text,operation:crypto.randomUUID()});
  }
  const result=await find(c,{query:'渡口'});
  assert.equal(result.groups.length,3);
  const selected=await pick(c,result);
  const read=await use(c,selected,'read',{slot:2});
  assert.deepEqual(read.opened.target,ids(result)[2]);
  assert.match(read.opened.text,/渡口/);
  assert.equal((await use(c,read,'read',{slot:3})).status,'clarify');
  await assert.rejects(use(c,read,'read',{slot:5}));
});

test('P3 · 图片取件失败及 PDF 关闭后迟到，不显示原预览',{timeout:35000},async t=>{
  for(const mode of ['image','pdf']){
    let sample,connection,selection;
    const ui=await fixture(t,{mode,selectDiscovery:async c=>{
      connection=c;
      if(mode==='pdf'){
        const data=readFileSync(new URL('../../../docs/inspiration-library-architecture.pdf',import.meta.url)).toString('base64');
        const {request_id}=await c.run('open_capture',{mode:'pdf'});
        await c.run('capture_action',{request_id,action:'save',payload:{
          data,marks:[{page:3,manual:true,excerpt:'第几页的云'}]}});
      }
      selection=await pick(c,await find(c,mode==='image'?{direct:sample.w}:{query:'第几页的云'}));
      return {discovery_id:selection.selection_id};
    }});
    sample=seed(ui.root);
    let complete,release;
    const entered=new Promise(r=>{complete=r});
    const resume=new Promise(r=>{release=r});
    await ui.page.route('**/tool',async route=>{
      const action=route.request().postDataJSON().arguments.action;
      if(action==='file'){
        await step(connection,selection,'close');
        await route.continue();
      }else if(action==='page'){
        const response=await route.fetch();
        assert.ok((await response.json())._meta.png);
        complete();
        await resume;
        await route.fulfill({response});
      }else await route.continue();
    });
    await ui.page.goto(ui.host.url);
    if(mode==='image'){
      await ui.f.locator('#status[data-error=true]').waitFor();
    }else{
      await entered;
      await ui.hit('cancel');
      await ui.el('cancel').waitFor({state:'hidden'});
      const pending=ui.page.waitForResponse(r=>r.url().endsWith('/tool')&&
        r.request().postDataJSON().arguments.action==='page');
      release();
      await (await pending).finished();
      await ui.page.waitForLoadState('networkidle');
    }
    assert.equal(await ui.el('history').innerHTML(),'');
    assert.equal(await ui.el('heading').textContent(),'已结束回看');
  }
});
