import {createServer} from 'node:http';
import {randomBytes} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {connectSound} from './client.mjs';

const shell=`<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>通感 · 声音收藏</title><link rel="icon" href="data:,">
<style>*{box-sizing:border-box}body{margin:auto;max-width:820px;padding:clamp(8px,3vw,24px);background:#edf5f2;font:14px/1.5 "PingFang SC",sans-serif;color:#486660}iframe{width:100%;border:0;border-radius:18px;background:white;height:530px;display:block}footer{margin:14px 4px;display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}button{color:#087766;font:inherit;border:1px solid #bbd5ce;background:white;cursor:pointer;padding:8px 12px;border-radius:8px}</style>
<body><iframe title="通感选段页" allow="microphone; autoplay"></iframe>
<footer><span id="summary" role="status">正在连接 Codex…</span><button id="reopen" hidden>在新 Codex 会话取回</button></footer>
<script type="module" src="/host.js"></script></body></html>`;
const hostJS=readFileSync(new URL('../dist/sound-host.js',import.meta.url));
const built=readFileSync(new URL('../dist/sound.html',import.meta.url),'utf8');
const allowed=new Set(['stage_sound','sound_audio','confirm_sound','read_sound_result','close_sound','open_sound']);

export async function preview({root,file,intent='collect',target,port=0,mode,selectDiscovery}){
  const nonce=randomBytes(24).toString('hex');
  const views=new Map();
  const address=()=> '127.0.0.1:'+server.address().port;
  function close(){
    for(const view of views.values())view.client.close();
    server.close();server.closeAllConnections();
  }
  const server=createServer(async(req,res)=>{
    function finish(code,body='',type='application/json'){
      res.writeHead(code,{'Content-Type':type+'; charset=utf-8','Cache-Control':'no-store',
        'X-Frame-Options':'DENY','X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer',
        'Content-Security-Policy':"default-src 'none'; script-src 'self' 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; frame-src 'self'; media-src blob:; img-src data: blob:"});
      res.end(body);
    }
    if(req.headers.host!==address() || (req.headers.origin && req.headers.origin!=='http://'+address()))return finish(403);
    if(req.method==='GET'&&req.url==='/')return finish(200,mode?shell.replace('声音收藏','素材收藏')
      .replace('通感选段页','通感收藏页').replace('microphone; autoplay','camera; microphone; autoplay'):shell,'text/html');
    if(req.method==='GET'&&req.url==='/host.js')return finish(200,hostJS,'text/javascript');
    if(req.method!=='POST'||req.headers['x-session']!==nonce)return finish(403);
    try{
      let raw='';
      req.setEncoding('utf8');
      for await(const part of req){
        if(raw.length+part.length>(mode?36:12)*1024*1024)return finish(413);
        raw+=part;
      }
      const channel=req.headers['x-view'];
      if(!/^[a-f0-9-]{36}$/.test(channel))return finish(403);
      if(req.url==='/release'){
        views.get(channel)?.client.close();
        views.delete(channel);
        return finish(204);
      }
      if(req.url==='/open'&&!views.has(channel)){
        views.set(channel,{client:await connectSound(root,file),requests:new Set(),sources:new Set()});
      }
      const view=views.get(channel);
      if(!view)return finish(403);
      const {requests,sources}=view;
      if(mode){
        const capture=JSON.parse(raw);
        if(req.url==='/open'||req.url==='/restart'){
          let focus=target;
          if(req.url==='/restart'){
            if(!requests.has(capture.request_id))return finish(403);
            const saved=await view.client.run('capture_result',{request_id:capture.request_id});
            if(saved.state!=='saved')return finish(400);
            focus={id:saved.record.id,version:saved.record.version};
            view.client.close();requests.clear();
            view.client=await connectSound(root);
          }
          const input=selectDiscovery?{mode,...await selectDiscovery(view.client)}:{mode,target:focus};
          const result=await view.client.call('open_capture',input);
          if(!result.isError)requests.add(result.structuredContent.request_id);
          return finish(200,JSON.stringify({html:await view.client.widget(mode),result}));
        }
        if(req.url!=='/tool'||capture.name!=='capture_action'||!requests.has(capture.arguments?.request_id))
          return finish(403);
        return finish(200,JSON.stringify(await view.client.call(capture.name,capture.arguments)));
      }
      async function open(args){
        const result=await view.client.call('open_sound',args);
        if(!result.isError)requests.add(result.structuredContent.request_id);
        return result;
      }
      if(req.url==='/open'||req.url==='/restart'){
        let args=selectDiscovery?{intent,...await selectDiscovery(view.client)}:{intent,target};
        if(req.url==='/restart'){
          const ticket=JSON.parse(raw);
          if(!requests.has(ticket.request_id))return finish(403);
          const {selection:last}=await view.client.run('read_sound_result',ticket);
          if(!last?.record)return finish(400);
          const old=view.client.tid;
          view.client.close();requests.clear();sources.clear();
          view.client=await connectSound(root);
          if(old===view.client.tid)throw Error('未建立新会话');
          const {records}=await view.client.run('read_library',{view:'record',...last.record});
          const [r]=records;
          if(!r.playable||r.id!==last.record.id||r.version!==last.record.version||
             (r.kind==='span' && (r.start_ms!==last.start_ms||r.end_ms!==last.end_ms||
              r.asset.id!==last.source.id||r.asset.version!==last.source.version)))throw Error('取回结果不符');
          args={intent:'listen',target:last.record};
        }
        const html=await view.client.widget();
        if(html!==built)throw Error('声音组件版本不一致，请重新构建');
        return finish(200,JSON.stringify({html,result:await open(args)}));
      }
      if(req.url!=='/tool')return finish(404);
      const {name,arguments:args}=JSON.parse(raw);
      if(!allowed.has(name))return finish(403);
      if(name==='open_sound'){
        if(args.intent!=='collect'||!sources.has(args.target?.id+'@'+args.target?.version))return finish(403);
        return finish(200,JSON.stringify(await open(args)));
      }
      if(!requests.has(args.request_id))return finish(403);
      const result=await view.client.call(name,args);
      const s=result.structuredContent?.selection;
      if(name==='read_sound_result'&&s?.record)sources.add(s.source.id+'@'+s.source.version);
      return finish(200,JSON.stringify(result));
    }catch(e){finish(200,JSON.stringify({error:e.message.slice(0,200)}))}
  });
  await new Promise((ok,no)=>{server.once('error',no);server.listen(port,'127.0.0.1',ok)});
  return {
    url:'http://'+address()+'/#'+nonce,
    get client(){return views.values().next().value?.client},
    close
  };
}

if(process.argv[1]&&import.meta.url===pathToFileURL(resolve(process.argv[1])).href){
  const {TONGGAN_LIBRARY:root,TONGGAN_FILE:file,TONGGAN_INTENT:intent,TONGGAN_TARGET:target}=process.env;
  if(!root)throw Error('请通过 TONGGAN_LIBRARY 指定本机库');
  const host=await preview({root,file,intent,mode:process.env.TONGGAN_MODE,
    target:target?.startsWith('{')?JSON.parse(target):target||(file?'provided':undefined)});
  console.log('电脑灵感库',root);
  console.log(host.url);
  for(const sig of ['SIGTERM','SIGINT'])process.once(sig,()=>{host.close();process.exit(0)});
}
