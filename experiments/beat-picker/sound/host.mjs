import {AppBridge,PostMessageTransport} from '@modelcontextprotocol/ext-apps/app-bridge';
const iframe=document.querySelector('iframe'), info=document.querySelector('#summary');
const reopen=document.querySelector('#reopen');
const channel=crypto.randomUUID();
let receipt;
async function post(url,data={}){
  const r=await fetch(url,{method:'POST',headers:{'content-type':'application/json',
    'x-session':location.hash.slice(1),'x-view':channel},body:JSON.stringify(data)});
  if(!r.ok)throw Error('请重新打开本机操作链接');
  const response=await r.json();
  if(response.error)throw Error(response.error);
  return response;
}
let bridge;
async function mount(url){
  if(bridge)await bridge.close();
  const {html,result}=await post(url,receipt);
  if(result.isError)throw Error(result.content[0].text);
  info.textContent=url==='/restart'?(result.structuredContent?.mode?'新 Codex 会话已取回原记录。':'新 Codex 会话已从收藏取回这段声音。'):'Codex 已连接';
  reopen.hidden=true;
  bridge=new AppBridge(null,{name:'tonggan-session',version:'1.0.0'},
    {serverTools:{},logging:{}},{hostContext:{displayMode:'inline',availableDisplayModes:['inline']}});
  bridge.oncalltool=async request=>{
    const response=await post('/tool',request);
    const page=response.structuredContent, selection=page?.selection;
    if(!response.isError&&request.name==='capture_action'&&page?.state==='saved'){
      receipt={request_id:request.arguments.request_id};
      info.textContent='Codex 已读回收藏记录。';
      info.dataset.record=JSON.stringify(page.record);
      reopen.hidden=false;
    }
    if(!response.isError&&request.name==='read_sound_result'&&selection){
      info.textContent=selection.temporary?'Codex 已收到临时选段。':
        'Codex 已读回'+(selection.duration_ms?' '+selection.duration_ms+' 毫秒':'这句话')+'。';
      receipt={request_id:page.request_id,selection_id:page.selection_id};
      info.dataset.selection=JSON.stringify(selection);
      reopen.hidden=!selection.record;
    }
    return response;
  };
  bridge.oninitialized=async()=>{
    await bridge.sendToolInput({arguments:{}});
    await bridge.sendToolResult(result);
  };
  bridge.onsizechange=({height})=>{if(height)iframe.style.height=Math.ceil(height+5)+'px'};
  await bridge.connect(new PostMessageTransport(iframe.contentWindow,iframe.contentWindow));
  iframe.srcdoc=html;
}
function error(e){info.textContent=e.message}
reopen.onclick=()=>mount('/restart').catch(error);
window.addEventListener('pagehide',e=>{
  if(!e.persisted)fetch('/release',{method:'POST',keepalive:true,headers:{'x-session':location.hash.slice(1),'x-view':channel}}).catch(()=>{});
});
mount('/open').catch(error);
