import {App} from '@modelcontextprotocol/ext-apps';
import {recorder} from '../sound/recorder.mjs';
import {music} from './music.mjs';

import {image} from './image.mjs';
import {words} from './words.mjs';
const modes={qq:music,image,text:words,article:words,pdf:words};
const $=id=>document.getElementById(id);
const app=new App({name:'tonggan-capture',version:'1.0.0'},{});
let page,editor,voice,active=false,saving=false,finished=false;
const urls=[];
const tell=(msg,error=false)=>{$('status').textContent=msg;$('status').dataset.error=String(error)};
const safe=fn=>async(...args)=>{try{return await fn(...args)}catch(e){tell(e.message||'未完成，请重试。',true)}};
function encode(buffer){
  const bytes=new Uint8Array(buffer);
  let raw='';
  for(let i=0;i<bytes.length;i+=32768)raw+=String.fromCharCode(...bytes.subarray(i,i+32768));
  return btoa(raw);
}
function objectURL(blob){
  const url=URL.createObjectURL(blob);urls.push(url);return url;
}
function link(url,label,parent){
  const a=document.createElement('a');
  if(!/^https?:\/\//i.test(url))return;
  a.href=url;a.target='_blank';a.rel='noreferrer noopener';a.textContent=label;parent.append(a);
}
async function call(action,payload={}){
  const r=await app.callServerTool({name:'capture_action',arguments:{request_id:page.request_id,action,payload}});
  if(r.isError)throw Error(r.content[0].text);
  return r.structuredContent??r._meta;
}
async function file(target){
  const {mime,data}=await call('file',{target:{id:target.id,version:target.version}});
  return new Blob([Uint8Array.from(atob(data),ch=>ch.charCodeAt(0))],{type:mime});
}
function controls(){
  $('save').disabled=active||saving||finished||!editor;
  $('form').disabled=saving||finished;
  $('cancel').disabled=saving||finished;
}
const mic=recorder({message:tell,stop:()=>editor?.stop?.(),accept:()=>{},
  onTake:take=>{voice=take;editor?.onTake?.(take)},
  onStart:(time,append)=>editor?.onStart?.(time,append),
  onRecording:v=>{active=v;controls();editor?.recording?.(v)}
});
function cleanup(){
  mic.reset();editor?.destroy?.();
  for(const url of urls.splice(0))URL.revokeObjectURL(url);
}
function done(text){
  finished=true;cleanup();controls();$('form').hidden=true;
  $('save').hidden=$('cancel').hidden=true;tell(text);
}
async function submit(p){
  if(saving||active||finished)return;
  saving=true;controls();
  try{
    tell('正在保存…');
    const r=await call('save',p);
    const verified=await call('result');
    if(r.state!=='saved'||verified.record.id!==r.record.id)throw Error('未能核对结果，请重试。');
    done(r.record.refreshed?'已更新链接状态。':'已收下，可以在新会话重新打开。');
    $('heading').textContent=r.record.refreshed?'已检查出处':'已保存到灵感库';
  }finally{saving=false;controls()}
}
$('save').onclick=safe(async()=>{
  const p=await editor.payload();
  if(!$('commentary').hidden){
    if($('note').value.trim())p.note=$('note').value;
    if(voice)p.voice=encode(voice);
  }
  await submit(p);
});
$('cancel').onclick=safe(async()=>{
  cleanup();
  await call('cancel');
  done('已取消，没有新增收藏。');
});
async function history(){
  $('history').hidden=false;
  for(const note of page.notes){
    if(note.text){
      const text=document.createElement('blockquote');text.textContent=note.text;$('history').append(text);
    }else{
      const audio=document.createElement('audio');audio.controls=true;
      audio.src=objectURL(await file(note));$('history').append(audio);
      if(note.shutter_ms!=null){
        const at=document.createElement('button');
        at.textContent='快门在 '+note.shutter_ms/1000+' 秒';
        at.onclick=()=>{audio.currentTime=note.shutter_ms/1000;audio.play()};
        $('history').append(at);
      }
    }
  }
}
app.ontoolresult=safe(async r=>{
  if(page)return;
  page=r.structuredContent;
  if(page.record)await history();
  $('form').hidden=false;tell('');
  editor=await modes[page.mode]({$,page,tell,safe,call,submit,link,file,encode,objectURL,mic});
  controls();
});
window.addEventListener('pagehide',cleanup);
app.onteardown=async()=>{cleanup();return {}};
app.connect().catch(()=>tell('请从通感工具重新打开。',true));
