import {createServer} from 'node:http';
import {randomBytes} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {connect} from './codex-bridge.mjs';
import {request} from './storage.mjs';

const port=Number(process.env.TONGGAN_PORT||17432),host='127.0.0.1';
const address=host+':'+port;
const nonce=randomBytes(20).toString('hex');
const page=`<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><link rel="icon" href="data:,"><title>通感 · 音乐选段 | MCP Apps</title>
<style>*{box-sizing:border-box}body{margin:0 auto;max-width:850px;padding:clamp(10px,3vw,28px);background:#f3f6f5;color:#395651;font:14px/1.5 "PingFang SC",system-ui,sans-serif}main{box-shadow:0 3px 15px #1734380a;border:1px solid #d5e4df;border-radius:17px;overflow:hidden;background:white}iframe{width:100%;height:580px;display:block;border:0}footer{display:flex;align-items:center;justify-content:space-between;gap:10px;margin-top:16px;font-size:13px;flex-wrap:wrap}button{background:#fff;border:1px solid #c7dbd5;font:inherit;color:#147666;border-radius:7px;padding:6px 10px;cursor:pointer}small{font-size:12px;color:#61726f}</style>
<body data-nonce="${nonce}"><main><iframe title="音乐选段" sandbox="allow-scripts" allow="autoplay"></iframe></main>
<footer><span id="summary" role="status">正在通过 Codex 读取组件…</span><button id="refresh">重新读取</button></footer>
<p><small>本机测试页 · 由 MCP Apps 宿主加载，只有确认后的选段会保存在本机。不会写入 Ardot。</small></p>
<script type="module" src="/host.js"></script></body></html>`;
const testDir=process.env.TONGGAN_TEST_DIR||null;
const client=await connect({testDir});
const hostJs=readFileSync(new URL('dist/host.js',import.meta.url));
const html=await client.widget();
if(html!==readFileSync(new URL('dist/widget.html',import.meta.url),'utf8')){client.close();throw Error("本地组件和 MCP 资源不一致")}
const server=createServer(async(req,res)=>{
 const finish=(code,text='',mime='text/plain')=>{res.writeHead(code,{'Content-Type':mime+'; charset=utf-8','Cache-Control':'no-store','X-Frame-Options':'DENY','Referrer-Policy':'no-referrer','X-Content-Type-Options':'nosniff'});res.end(text)};
 if(req.headers.host!==address||req.headers.origin&&req.headers.origin!=='http://'+address)return finish(403);
 if(req.method==='GET'&&req.url==='/')return finish(200,page,'text/html');
 if(req.method==='GET'&&req.url==='/host.js')return finish(200,hostJs,'text/javascript');
 if(req.method!=='POST'||req.headers['x-tonggan-session']!==nonce)return finish(403);
 try{
  let raw='';
  for await(const b of req){if(raw.length+b.length>1024)return finish(413);raw+=b}
  let answer;
  if(req.url==='/open'){
   answer={html,result:await client.call('open_beat_picker')};console.log('MCP resource served')
  }else if(req.url==='/read')answer=await client.call('read_beat_selection');
  else if(req.url==='/confirm'){
   const input=request.parse(JSON.parse(raw));
   const saved=await client.call('save_beat_selection',input);
   if(saved.isError)answer=saved;
   else{
    answer=await client.call('read_beat_selection');
    if(!saved.structuredContent?.selection||answer.structuredContent?.selection?.selection_id!==saved.structuredContent.selection.selection_id)throw Error('保存后读回结果不一致');
    console.log('Codex confirmed',JSON.stringify(answer.structuredContent.selection))
   }
  }else return finish(404);
  finish(200,JSON.stringify(answer),'application/json')
 }catch(e){console.error('请求失败',e.message.slice(0,200));finish(400)}
});
server.on('error',err=>{client.close();throw err});
server.listen(port,host,()=>console.log('Ready: http://'+address+'/'));
for(const sig of ['SIGTERM','SIGINT'])process.on(sig,()=>{server.close();client.close();process.exit(0)});
