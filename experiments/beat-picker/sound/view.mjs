import {App} from '@modelcontextprotocol/ext-apps';
import {waveform,seconds} from './wave.mjs';
import {recorder,localAudio} from './recorder.mjs';

const $=id=>document.getElementById(id);
const app=new App({name:'tonggan-sound',version:'1.0.0'},{});
let page, busy=false, valid=false, recording=false, disposed=false;
const fields=()=>({request_id:page.request_id,selection_id:page.selection_id});
const title={collect:'留下哪一段？',create:'选一段试试看',record:'录下身边的声音',comment:'给这段声音补一句',listen:'听听当时的声音'};
function message(text,error=false){
  $('status').textContent=text;
  $('status').dataset.error=String(error);
}
async function call(name,args){
  const r=await app.callServerTool({name,arguments:args});
  if(r.isError)throw Error(r.content[0]?.text||'没有保存，请重试');
  return r;
}
function clearPreview(){
  wave.destroy();
  $('sound').hidden=true;
  $('title').textContent='';
  $('duration').textContent='';
  $('peaks').replaceChildren();
  $('scale').replaceChildren();
  $('start').value=$('end').value=$('length').textContent='';
  valid=false;
}
const wave=waveform(message,ok=>{valid=ok;controls()},async()=>{
  if(page.origin_ms==null)return true;
  const request=page.request_id;
  try{
    await call('read_sound_result',fields());
    return page.request_id===request && page.state==='pending';
  }catch{
    clearPreview();
    message('这次选择已失效，请重新打开。',true);
    return false;
  }
});
function controls(){
  if(!page)return;
  const ready=page.state==='pending', canPick=['collect','create','record'].includes(page.intent);
  const editing=ready&&canPick&&!!page.source;
  $('primary').hidden=$('secondary').hidden=!editing;
  $('primary').textContent=page.intent==='create'?'用这一段':'收藏选段';
  $('secondary').textContent=page.intent==='create'?'收藏选段':'收藏整首';
  $('cancel').hidden=!ready;
  $('cancel').textContent=page.intent==='listen'?'结束回听':'取消';
  $('again').hidden=!(canPick&&(page.selection?.record||(page.state==='cancelled'&&page.target)));
  $('recording').hidden=!ready||page.intent==='listen'||(page.intent!=='comment'&&!!page.source&&$('review').hidden);
  $('commentary').hidden=page.intent!=='comment';
  $('pick').hidden=page.intent==='comment'||recording||!$('review').hidden;
  for(const id of ['file','accept','rec','discard','send','cancel','again','note'])$(id).disabled=busy;
  $('send').disabled=busy||recording;
  $('primary').disabled=$('secondary').disabled=$('play').disabled=busy||!valid||recording;
  wave.lock(busy||!ready);
}
async function guarded(fn){
  if(busy)return;
  busy=true;controls();
  try{await fn()}catch(e){message(e.message||'操作未完成，请重试。',true)}
  finally{busy=false;controls()}
}
function base64(buffer){
  const bytes=new Uint8Array(buffer);
  let raw='';
  for(let i=0;i<bytes.length;i+=32768)raw+=String.fromCharCode(...bytes.subarray(i,i+32768));
  return btoa(raw);
}
async function display(info,buffer){
  page=info;
  $('library').textContent=info.library?'灵感库 · '+info.library:'';
  $('heading').textContent=title[page.intent];
  $('sound').hidden=true;
  valid=false;
  if(page.source){
    if(!buffer){
      const r=await call('sound_audio',{...fields(),source:page.source});
      buffer=Uint8Array.from(atob(r._meta.audio),c=>c.charCodeAt(0)).buffer;
    }
    if(disposed)return;
    await wave.load(buffer,page,!['listen','comment'].includes(page.intent));
    if(disposed){clearPreview();return}
  }
  message({create:'“用这一段”只用于这次创作。',comment:'说一句或写一句，都会留在上面这段声音下。',
    record:'点开始录音后才会申请麦克风。停止后可以先回听。',
    listen:'这是保存时的范围。'}[page.intent]||
    (page.source?'拖动两端，或直接输入秒数。试听不会新增收藏。':'可选 8 MiB 内的 PCM WAV。MP3、M4A 最长 170 秒，收下的是本机转换的 WAV 副本。'));
}
async function stage(buffer,title,recording){
  if(buffer.byteLength>8388608)throw Error('文件过大，请使用 8 MiB 以内的 WAV。');
  const r=await call('stage_sound',{...fields(),audio:base64(buffer),title,recording});
  return r.structuredContent;
}
async function commit(action,values={}){
  wave.stop();
  message(action==='use'?'正在确认…':'正在保存…');
  const args={...fields(),source:page.source,action,...values};
  let failure;
  try{await call('confirm_sound',args)}catch(error){failure=error}
  const saved=(await call('read_sound_result',fields())).structuredContent;
  if(failure&&saved.state!=='confirmed')throw failure;
  const s=saved.selection;
  if(saved.request_id!==page.request_id||saved.selection_id!==page.selection_id||
     saved.source.id!==page.source.id||saved.source.version!==page.source.version||
     !s||s.action!==action||(!s.temporary&&!s.record)||
     (values.start_ms!==undefined&&(s.start_ms!==values.start_ms||s.end_ms!==values.end_ms))){
    throw Error('确认结果与选择不符，请重新核对。');
  }
  page=saved;
  const range=s.start_ms===undefined?'':seconds(s.start_ms)+'–'+seconds(s.end_ms)+' 秒';
  const summary={use:'已选 '+range+'，仅用于本次创作。',span:'已收藏 '+range+'，可以从原声再选一段。',
    whole:'已收下完整声音，可以继续选段。',text:'已记在这段声音下。',voice:'口述已保留在原片段下。'}[action];
  if(action==='whole'&&!$('sound').hidden)wave.full();
  message(summary);
  if(app.getHostCapabilities()?.updateModelContext){
    try{await app.updateModelContext({content:[{type:'text',text:summary+' '+JSON.stringify({...fields(),selection:s})}]})}catch{}
  }
}
$('file').onchange=()=>guarded(async()=>{
  const selected=$('file').files[0];$('file').value='';
  if(!selected)return;
  const file=await localAudio(selected);
  const bytes=await file.arrayBuffer();
  const initial=page;
  try{await display(await stage(bytes,file.name,false),bytes)}
  catch(e){page=initial;throw e}
});
$('primary').onclick=()=>guarded(()=>commit(page.intent==='create'?'use':'span',wave.range()));
$('secondary').onclick=()=>guarded(()=>page.intent==='create'?commit('span',wave.range()):commit('whole'));
$('send').onclick=()=>guarded(async()=>{
  const text=$('note').value;
  if(!text.trim())throw Error('请先写一句话。');
  await commit('text',{text});
  mic.reset();
});
$('again').onclick=()=>guarded(async()=>{
  const r=await call('open_sound',{intent:'collect',target:page.selection?.source||page.source});
  await display(r.structuredContent);
});
$('cancel').onclick=()=>guarded(async()=>{
  mic.reset();wave.stop();
  if(page.origin_ms!=null)clearPreview();
  page=(await call('close_sound',{...fields(),cancel:true})).structuredContent;
  $('sound').hidden=true;message('已结束，本次没有新增收藏。');
});
let pendingTake;
const mic=recorder({
  message, onRecording:v=>{recording=v;if($('review').hidden)pendingTake=null;controls()}, stop:wave.stop,
  accept:buffer=>guarded(async()=>{
    if(page.intent==='comment')await commit('voice',{voice:base64(buffer)});
    else{
      const initial=page;
      if(!pendingTake||pendingTake.buffer!==buffer){
        pendingTake={buffer,info:await stage(buffer,'我的录音',true)};
      }
      page=pendingTake.info;
      try{await commit('whole')}catch(e){page=initial;throw e}
      pendingTake=null;
      await wave.load(buffer.slice(0),page,true);
    }
    mic.reset();
  })
});
function shutdown(){
  disposed=true;mic.reset();
  if(page?.origin_ms!=null)clearPreview();else wave.destroy();
}
window.addEventListener('pagehide',shutdown);
app.onteardown=async()=>{shutdown();return {}};
app.ontoolresult=r=>{
  if(!page)guarded(()=>display(r.structuredContent));
};
app.connect().then(()=>{$('host').textContent='本机保存'}).catch(()=>message('请从通感声音工具重新打开。',true));
