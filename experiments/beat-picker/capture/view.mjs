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
  onTake:take=>{
      $('voiceChoice').hidden=!take;
      $('transcribe').checked=false;
      voice=take;editor?.onTake?.(take)},
  onStart:(time,append)=>editor?.onStart?.(time,append),
  onRecording:v=>{active=v;controls();editor?.recording?.(v)}
});
function cleanup(){
  if(page?.discovery){
    page.discovery=null;
    $('history').replaceChildren();
    $('heading').textContent='已结束回看';
  }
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
    done(r.record.refreshed?'已更新链接状态。':p.transcribe?'已收下，电脑会在后台转写。重新打开可查看结果。':'已收下，可以在新会话重新打开。');
    $('heading').textContent=r.record.refreshed?'已检查出处':'已保存到灵感库';
  }finally{saving=false;controls()}
}
$('save').onclick=safe(async()=>{
  const p=await editor.payload();
  if(!$('commentary').hidden){
    if($('note').value.trim())p.note=$('note').value;
    if(voice){
      p.voice=encode(voice);
      if($('transcribe').checked)p.transcribe=true;
    }
  }
  await submit(p);
});
$('cancel').onclick=safe(async()=>{
  cleanup();
  await call('cancel');
  done('已取消，没有新增收藏。');
});
function showTranscript(note){
  const panel=document.createElement('div');
  $('history').append(panel);
  const target={id:note.id,version:note.version};
  function button(title,action,fields=()=>({})){
    const b=document.createElement('button');
    b.textContent=title;
    b.onclick=safe(async()=>{
      b.disabled=true;
      try{render(await call(action,{target,...fields()}))}
      finally{b.disabled=false}
    });
    panel.append(b);
  }
  function render(result){
    const p=document.createElement('p');
    panel.replaceChildren(p);
    if(result.text){
      p.textContent=(result.producer==='child'?'已纠正的转写':'电脑转写')+' · '+result.text;
      const labels=document.createElement('p');
      labels.textContent=result.labels.length?'可以试着搜「'+result.labels.join('」「')+'」':'可以按这句话找回照片。';
      panel.append(labels);
      const edit=document.createElement('textarea');
      edit.value=result.text;edit.maxLength=8000;edit.hidden=true;
      edit.setAttribute('aria-label','纠正这段转写');
      const change=document.createElement('button');
      change.textContent='纠正转写';
      change.onclick=()=>{
        change.remove();edit.hidden=false;edit.focus();
        button('保存纠正','correct_transcript',()=>({trait:result.trait,text:edit.value}));
        button('取消修改','transcript');
      };
      panel.append(change,edit);
    }else{
      p.textContent=result.detail||(note.auto_transcribe?'正在准备转写，原声可以回听。':'未授权转写，原声可以回听。');
      if(note.auto_transcribe&&['failed','unavailable'].includes(result.state))
        button('重试离线转写','retry_transcript');
      if(['running','pending','not_indexed'].includes(result.state))button('查看转写进度','transcript');
    }
  }
  render(note.transcription);
}
async function history(){
  $('history').hidden=false;
  for(const note of page.notes){
    if(note.text){
      const text=document.createElement('blockquote');text.textContent=note.text;$('history').append(text);
    }else{
      const audio=document.createElement('audio');audio.controls=true;
      audio.src=objectURL(await file(note));$('history').append(audio);
      if(note.transcription)showTranscript(note);
      if(note.shutter_ms!=null){
        const at=document.createElement('button');
        at.textContent='快门在 '+note.shutter_ms/1000+' 秒';
        at.onclick=()=>{audio.currentTime=note.shutter_ms/1000;audio.play()};
        $('history').append(at);
      }
    }
  }
}
async function showSelection(item){
  const panel=$('history');
  panel.hidden=false;
  $('save').hidden=true;
  $('cancel').textContent='结束回看';
  $('heading').textContent='正在回看…';
  const pos=item.position;
  let data;
  try{
    if(item.mode==='image')data=await file(item.asset);
    if(item.mode==='pdf')data=await call('page',{page:pos.page??1});
  }catch{
    if(page.discovery!==item)return;
    cleanup();
    tell('这次选择已失效，请重新打开。',true);
    return;
  }
  // Closing or tearing down the page discards any late file or PDF reply.
  if(page.discovery!==item)return;
  $('heading').textContent=item.title||'当时留下的内容';
  const line=(text,tag='p')=>{
    const el=document.createElement(tag);
    el.textContent=text;
    panel.append(el);
    return el;
  };
  line([item.historical?'历史版本':'',item.location,item.captured_at].filter(Boolean).join(' · '),'small');
  if(item.mode==='image'){
    const wrap=line('','div');
    wrap.style.cssText='position:relative;display:table;margin:14px auto;max-width:100%';
    const img=document.createElement('img');
    img.alt=item.title||'原图';
    img.style.cssText='max-width:100%;max-height:56vh;display:block;border-radius:10px';
    img.src=objectURL(data);
    wrap.append(img);
    if(pos.region){
      const {x,y,w,h}=pos.region;
      const box=document.createElement('div');
      box.className='box selected';
      Object.assign(box.style,{position:'absolute',left:x*100+'%',top:y*100+'%',width:w*100+'%',height:h*100+'%'});
      wrap.append(box);
    }
  }
  if(item.mode==='pdf'){
    const page=pos.page??1;
    line('第 '+page+' 页'+(pos.manual?' · 手录':''));
    const {png}=data;
    const img=line('','img');
    img.alt='第 '+page+' 页';img.style.maxWidth='100%';
    img.src='data:image/png;base64,'+png;
  }
  if(item.text)line(item.text,'blockquote');
  if(item.url)link(item.url,'查看原出处'+(pos.at_ms!=null?' · '+pos.at_ms/1000+' 秒':''),panel);
  for(const n of item.notes){
    if(n.text)line(n.text,'blockquote');
    if(n.transcript)line((n.transcript.producer==='child'?'本人纠正':'电脑转写')+' · '+n.transcript.text);
    if(n.shutter_ms!=null)line('快门在录音第 '+n.shutter_ms/1000+' 秒','small');
  }
  tell(item.notes.some(n=>!n.text)?'可以说“听当时的原声”。':'');
}
app.ontoolresult=safe(async r=>{
  if(page)return;
  page=r.structuredContent;
  $('library').textContent=page.library?'灵感库 · '+page.library:'';
  if(page.discovery)return showSelection(page.discovery);
  if(page.record)await history();
  $('form').hidden=false;tell('');
  editor=await modes[page.mode]({$,page,tell,safe,call,submit,link,file,encode,objectURL,mic});
  controls();
});
window.addEventListener('pagehide',cleanup);
app.onteardown=async()=>{cleanup();return {}};
app.connect().catch(()=>tell('请从通感工具重新打开。',true));
