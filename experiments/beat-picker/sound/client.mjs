import {fileURLToPath} from 'node:url';
import {resolve} from 'node:path';
import {openSession} from '../codex-bridge.mjs';

export async function connectSound(root, file) {
  const name='tonggan_sound';
  const argv=[fileURLToPath(new URL('server.mjs',import.meta.url)),resolve(root),
              process.env.PYTHON_BIN || 'python3',...(file ? [resolve(file)] : [])];
  const {server,tid,rpc,close}=await openSession(name,[
    '-c','mcp_servers.'+name+'.command='+JSON.stringify(process.execPath),
    '-c','mcp_servers.'+name+'.args='+JSON.stringify(argv)
  ]);
  const uri=server.tools.open_sound?._meta?.ui?.resourceUri;
  if (!uri) {close();throw Error('未发现通感声音操作页')}
  const call = (tool,args={})=>rpc('mcpServer/tool/call',{threadId:tid,server:name,tool,arguments:args});
  async function run(tool,args) {
    const r=await call(tool,args);
    if(r.isError)throw Error(r.content[0].text);
    return r.structuredContent || r._meta;
  }
  async function widget(mode){
    const uri=server.tools[mode?'open_capture':'open_sound']._meta.ui.resourceUri;
    const r=await rpc('mcpServer/resource/read',{threadId:tid,server:name,uri});
    const html=r.contents.find(x=>x.uri===uri && x.mimeType==='text/html;profile=mcp-app')?.text;
    if(!html)throw Error('通感组件未构建');
    return html;
  }
  return {tid,call,run,widget,close};
}
