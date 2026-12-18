// Local Codex client. No model turn, no general-purpose RPC endpoint.
import {spawn} from 'node:child_process';
import {createInterface} from 'node:readline';
import {fileURLToPath} from 'node:url';
import {uri} from './catalog.mjs';
const name='tonggan_music';
export async function openSession(serverName,options=[]){
 const args=['app-server','--listen','stdio://',...options];
 const proc=spawn('codex',args,{cwd:fileURLToPath(new URL('.',import.meta.url)),stdio:['pipe','pipe','ignore']});
 const pending=new Map(); let next=0;
 function send(v){proc.stdin.write(JSON.stringify({jsonrpc:'2.0',...v})+'\n')}
 function rpc(method,params){
  return new Promise((ok,no)=>{
   const id=++next,timer=setTimeout(()=>{pending.delete(id);no(Error(method+' timeout'))},40000);
   pending.set(id,r=>{clearTimeout(timer);r.error?no(Error(r.error.message)):ok(r.result)});send({method,params,id})
  })
 }
 createInterface({input:proc.stdout}).on('line',line=>{
   let event;try{event=JSON.parse(line)}catch{return}
   if(event.method){if(event.id!=null)send({id:event.id,error:{code:-32601,message:'Unsupported request'}});return}
   const resolve=pending.get(event.id);if(!resolve)return;pending.delete(event.id);resolve(event)
 });
 proc.on('exit',()=>{pending.forEach(fn=>fn({error:{message:'Codex app-server closed'}}));pending.clear()});
 const close=()=>{proc.stdin.end();proc.kill()};
 try{
  await rpc('initialize',{clientInfo:{name:'tonggan_mcp_check',title:'通感音乐选段验证',version:'1.0.0'},capabilities:{experimentalApi:true}});
  send({method:'initialized'});
  const tid=(await rpc('thread/start',{cwd:fileURLToPath(new URL('.',import.meta.url)),ephemeral:true})).thread.id;
  const data=(await rpc('mcpServerStatus/list',{threadId:tid,serverName,detail:'full'})).data;
  const server=data.find(s=>s.name===serverName);
  if(!server)throw Error('当前 Codex 环境未发现 '+serverName);
  return {tid,server,rpc,close}
 }catch(e){close();throw e}
}
export async function connect({testDir=null,enabled=false}={}){
 const args=[];
 if(enabled)args.push('--enable','enable_mcp_apps');
 if(testDir)args.push('-c','mcp_servers.tonggan_music.env.TONGGAN_PICKER_DIR='+JSON.stringify(testDir));
 const {tid,server,rpc,close}=await openSession(name,args);
 try{
  const desc=server.tools.open_beat_picker;
  if(!desc)throw Error('未发现打开选段工具。'+JSON.stringify(Object.keys(server.tools)));
  const declared=desc._meta?.ui?.resourceUri||desc._meta?.['ui/resourceUri'];
  if(declared!==uri)throw Error('MCP 资源声明错误 '+JSON.stringify(desc._meta));
  async function call(tool,values={}){
   if(!['open_beat_picker','save_beat_selection','read_beat_selection'].includes(tool))throw Error('Unknown tool');
   return rpc('mcpServer/tool/call',{threadId:tid,server:name,tool,arguments:values});
  }
  async function widget(){
   const r=await rpc('mcpServer/resource/read',{threadId:tid,server:name,uri:declared});
   const c=r.contents.find(x=>x.uri===uri);
   if(!c?.text||c.mimeType!=='text/html;profile=mcp-app')throw Error('Resource unavailable');
   return c.text;
  }
  return {desc,server,call,widget,close}
 }catch(e){close();throw e}
}
