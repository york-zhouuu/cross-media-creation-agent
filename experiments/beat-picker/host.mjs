import {AppBridge,PostMessageTransport} from '@modelcontextprotocol/ext-apps/app-bridge';
const view=document.querySelector('iframe'), info=document.querySelector('#summary');
const initial=await fetch('/open',{method:'POST',headers:{'X-Tonggan-Session':document.body.dataset.nonce}}).then(r=>r.json());
const bridge=new AppBridge(null,{name:'tonggan-preview',version:'1.0.0'},{serverTools:{},logging:{}},{hostContext:{displayMode:'inline',availableDisplayModes:['inline']}});
function display(selection){
 if(!selection){info.textContent='Codex 还没有读到已确认的选段。';return}
 info.textContent='Codex 读回　'+selection.source_id+'　'+selection.start_ms+' – '+selection.end_ms+' ms　·　'+selection.beat_count+' 次声响';
 info.dataset.id=selection.selection_id;
}
display(initial.result.structuredContent?.selection);
async function post(url,data){
 const r=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json','X-Tonggan-Session':document.body.dataset.nonce},body:JSON.stringify(data)});
 if(!r.ok)throw Error('本机服务暂不可用');return r.json()
}
bridge.oncalltool=async request=>{
 if(request.name!=='save_beat_selection')throw Error('仅允许保存选段');
 const result=await post('/confirm',request.arguments);
 if(!result.isError){
   display(result.structuredContent.selection);
 }
 return result
};
bridge.oninitialized=async()=>{await bridge.sendToolInput({arguments:{}});await bridge.sendToolResult(initial.result)};
bridge.onsizechange=({height})=>{if(height)view.style.height=Math.ceil(height+3)+'px'};
const transport=new PostMessageTransport(view.contentWindow,view.contentWindow);
await bridge.connect(transport);view.srcdoc=initial.html;
document.getElementById('refresh').onclick=async()=>{
 try{display((await post('/read',{})).structuredContent.selection)}catch{info.textContent='读取失败，请检查本机服务。'}
};
