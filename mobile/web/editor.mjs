import {image} from '../../experiments/beat-picker/capture/image.mjs';
import {words} from '../../experiments/beat-picker/capture/words.mjs';
import {recorder,localAudio} from '../../experiments/beat-picker/sound/recorder.mjs';

const $=id=>document.getElementById(id);
function encode(buffer){
  const bytes=new Uint8Array(buffer);
  let raw='';
  for(let i=0;i<bytes.length;i+=32768)raw+=String.fromCharCode(...bytes.subarray(i,i+32768));
  return btoa(raw);
}
function blob(data,type){
  return new Blob([Uint8Array.from(atob(data),c=>c.charCodeAt(0))],{type});
}
function check(ok,message){if(!ok)throw Error(message)}
function point(str){
  if(!str)return null;
  check(/^(?:\d+:)?\d+(?:\.\d{1,3})?$/.test(str),'请输入秒数或分:秒，例如 0:38。');
  const t=str.split(':').map(Number);
  check(t.length===1||t[1]<60,'秒数应小于 60');
  const result=Math.round(1000*(t.length===1?t[0]:t[0]*60+t[1]));
  check(Number.isSafeInteger(result),'请核对时间点');
  return result;
}
function validQQ(value){
  try{
    const u=new URL(value);
    const key=k=>!!u.searchParams.get(k);
    if(!/^https?:$/.test(u.protocol)||u.username||u.password||u.port||
       !['y.qq.com','i.y.qq.com','i2.y.qq.com','c.y.qq.com'].includes(u.hostname))return false;
    return /^\/(?:n\/ryqq(?:_v2)?\/songDetail|a\/song|n\/yqq\/song)\/[A-Za-z0-9]+(?:\.html)?\/?$/.test(u.pathname)||
      (/^\/base\/fcgi-bin\/u\/?$/.test(u.pathname)&&key('__'))||
      (['/v8/playsong.html','/n/ryqq/songDetail','/n2/m/share/details/song.html','/n3/other/pages/playsong/index.html'].includes(u.pathname)&&
       ['id','songid','songmid'].some(key));
  }catch{return false}
}

async function attachment({mode,objectURL,safe,existing}){
  const pdf=mode==='pdf';
  $('heading').textContent=pdf?'收下 PDF':'选一段声音';
  $('editor').innerHTML=`<label class="pick">${pdf?'选择 PDF':'选择 WAV、MP3 或 M4A'}<input id="upload" type="file" accept="${pdf?'.pdf,application/pdf':'.wav,audio/wav,.mp3,.m4a'}"></label>
    <p id="filename" class="hint"></p>
    <div id="loaded" hidden>
      ${pdf?'<a id="openPDF" target="_blank" rel="noopener">查看文件</a><label>页码（摘录时填写）<input id="page" type="number" min="1" inputmode="numeric"></label><label>手动摘录（选填）<textarea id="manual"></textarea></label>':
      '<audio id="sample" controls></audio><label>开始时间（秒）<input type="text" inputmode="decimal" id="from"></label><label>结束时间（秒）<input type="text" inputmode="decimal" id="to"></label><button id="preview">试听选段</button>'}
    </div>
    <p class="hint">${pdf?'最多 16 MiB。可先收整份文件，到电脑再划选。':'最多 8 MiB。MP3、M4A 最长 170 秒，收下的是本机转换的 WAV 副本。起止留空会收下整段。'}</p>`;
  let data,title,duration;
  if(pdf&&existing){
    ({data,title}=existing.payload);
    const mark=existing.payload.marks?.[0];
    $('upload').parentElement.hidden=true;
    $('openPDF').href=objectURL(blob(data,'application/pdf'));
    $('filename').textContent=title+(existing.pages?' · 共 '+existing.pages+' 页':'');
    $('page').value=mark?.page||'';
    if(existing.pages)$('page').max=existing.pages;
    $('manual').value=mark?.excerpt||'';
    $('loaded').hidden=false;
    $('heading').textContent=existing.pages?'修正页码后重新发送':'继续摘录 PDF';
  }
  function range(){
    const start=point($('from').value),end=point($('to').value);
    if(start===null&&end===null)return null;
    check(start!==null&&end!==null&&start<end&&end<=duration,'请核对声音的起点和终点。');
    return {start_ms:start,end_ms:end};
  }
  if(!pdf)$('preview').onclick=safe(async()=>{
    const selected=range(),a=$('sample');
    a.currentTime=(selected?.start_ms||0)/1000;
    a.ontimeupdate=()=>{if(selected&&a.currentTime*1000>=selected.end_ms){a.pause();a.ontimeupdate=null}};
    await a.play();
  });
  $('upload').onchange=safe(async()=>{
    const selected=$('upload').files[0];if(!selected)return;
    data=null;$('loaded').hidden=true;
    const file=pdf?selected:await localAudio(selected);
    if($('upload')?.files[0]!==selected)return;
    check(file.size>0&&file.size<=(pdf?16:8)*1048576,'文件为空或过大，请重选。');
    const buf=await file.arrayBuffer();
    if($('upload')?.files[0]!==selected)return;
    if(pdf){
      check(new TextDecoder().decode(buf.slice(0,1024)).includes('%PDF-'),'请选择 PDF 文件。');
      $('openPDF').href=objectURL(new Blob([buf],{type:'application/pdf'}));
      $('manual').value=$('page').value='';
    }else{
      const v=new DataView(buf);
      const tag=i=>String.fromCharCode(...new Uint8Array(buf,i,4));
      let pos=12,size=0,rate=0;
      check(buf.byteLength>=44&&tag(0)==='RIFF'&&tag(8)==='WAVE','请选择可播放的 WAV 文件。');
      while(pos+8<=v.byteLength){
        const n=v.getUint32(pos+4,true);
        check(pos+8+n<=v.byteLength,'文件不完整，请重选。');
        if(tag(pos)==='fmt '&&n>=16){
          check(v.getUint16(pos+8,true)===1&&[1,2].includes(v.getUint16(pos+10,true))&&v.getUint16(pos+22,true)===16,'请使用单声道或双声道 16 位 PCM WAV。');
          rate=v.getUint32(pos+12,true)*v.getUint16(pos+10,true)*2;
        }
        if(tag(pos)==='data')size=n;
        pos+=8+n+(n%2);
      }
      duration=Math.floor(size*1000/rate);
      check(rate>0&&duration>0,'没有可用声音');
      $('from').value=$('to').value='';
      $('sample').src=objectURL(file);
    }
    title=file.name;data=encode(buf);
    $('filename').textContent=title;$('loaded').hidden=false;
  });
  return {payload(){
    check(data,'请先选择文件。');
    if(!pdf)return {source:'file',title,data,position:range()};
    const excerpt=$('manual').value.trim(),page=Number($('page').value);
    if(excerpt||page)check(excerpt&&Number.isInteger(page)&&page>0,'请同时填写页码和手录内容，或全部留空。');
    if(existing?.pages)check(page<=existing.pages&&page>=1&&excerpt,'请填写 1 到 '+existing.pages+' 之间的页码和摘录。');
    return {...existing?.payload,title,data,marks:excerpt?[{page,excerpt,manual:true}]:[]};
  }};
}

export async function editor(action,existing,send,exit){
  const mode=action==='wav'?'sound':action;
  const urls=[];
  const objectURL=data=>{const url=URL.createObjectURL(data);urls.push(url);return url};
  function tell(text,error=false){$('feedback').textContent=text;$('feedback').dataset.error=String(error)}
  const safe=fn=>async(...args)=>{try{return await fn(...args)}catch(e){tell(e.message,true)}};
  let form,voice,recordedAt,active=false,busy=false,closed=false;
  function controls(){
    $('draft').disabled=$('save').disabled=busy||active||!form;
    $('form').disabled=$('back').disabled=busy;
  }
  $('heading').textContent='';
  $('editor').replaceChildren();
  $('note').value='';
  $('commentary').hidden=false;
  $('mic').hidden=!!existing;
  $('draft').hidden=!!existing?.pages;
  tell('');
  const mic=recorder({
    message:tell,accept:()=>{},stop:()=>form?.stop?.(),
    onStart:(t,append)=>{if(!append)recordedAt=new Date().toISOString();form?.onStart?.(t,append)},
    onTake:take=>{
      $('voiceChoice').hidden=!take||action==='sound';
      $('transcribe').checked=false;
      voice=take;form?.onTake?.(take)},
    onRecording:v=>{active=v;controls();form?.recording?.(v)}
  });
  mic.reset();
  const shared={$,page:{mode},objectURL,tell,safe,encode,mic};
  if(existing){
    const p=existing.payload;
    $('voiceChoice').hidden=!p.voice;
    $('transcribe').checked=p.transcribe===true;
    $('heading').textContent='继续补充草稿';
    $('note').value=p.note||'';
    const text=document.createElement('blockquote');
    text.textContent=p.text||p.url||p.title||'已暂存的照片';
    $('editor').append(text);
    if(mode==='image'){
      const img=document.createElement('img');img.src=objectURL(blob(p.data,p.mime));$('editor').append(img);
    }
    for(const data of [mode==='sound'&&p.data,p.voice].filter(Boolean)){
      const audio=document.createElement('audio');audio.controls=true;
      audio.src=objectURL(blob(data,'audio/wav'));$('editor').append(audio);
    }
    form=mode==='pdf'?await attachment({mode,objectURL,safe,existing}):{payload:()=>({...p})};
  }else if(mode==='image')form=await image(shared);
  else if(mode==='text'||mode==='article'){
    form=await words(shared);
    if(mode==='text')$('body').focus();
  }else if(mode==='qq'){
    $('heading').textContent='记住歌里的那一刻';
    $('editor').innerHTML=`<label>QQ 音乐单曲链接<input id="url" type="url" placeholder="粘贴分享链接"></label>
      <label>曲名（选填）<input id="title"></label><label>时间点（选填）<input id="time" placeholder="0:38"></label>
      <label><input id="unknown" type="checkbox"> 先收下未核实的出处，回电脑再检查</label>`;
    form={payload(){
      const url=$('url').value.trim();
      check(validQQ(url),'请粘贴 QQ 音乐的单曲或分享链接。');
      check($('unknown').checked,'请确认保留未核实的链接。');
      return {url,title:$('title').value.trim(),at_ms:point($('time').value),keep_unknown:true};
    }};
  }else if(action==='sound'){
    $('heading').textContent='录下身边的声音';
    $('editor').innerHTML='<label>名字（选填）<input id="title" placeholder="例如，窗外的雨"></label><p class="hint">点开始后才会申请麦克风。最长两分钟，可以先回听。</p>';
    form={payload(){
      check(voice,'请先录一段声音。');
      return {data:encode(voice),source:'recording',captured_at:recordedAt,title:$('title').value||'手机录音'};
    }};
  }else form=await attachment({mode,objectURL,safe});
  function destroy(){
    closed=true;mic.reset();form?.destroy?.();
    for(const url of urls)URL.revokeObjectURL(url);
    $('editor').replaceChildren();$('note').value='';
  }
  async function finish(draft){
    if(active||busy||closed||draft&&existing?.pages)return;
    busy=true;controls();
    try{
      const payload=await form.payload();
      if(mode==='text'||mode==='article')check(payload.text?.trim(),'先写下一句话。');
      if(mode==='article'){
        const u=new URL(payload.url);
        check(['https:','http:'].includes(u.protocol)&&u.hostname==='mp.weixin.qq.com'&&!u.username&&!u.password&&
          (/^\/s\/[\w-]+\/?$/.test(u.pathname)||u.pathname==='/s'&&u.searchParams.get('__biz')&&u.searchParams.get('mid')),
          '请粘贴公众号文章原链接。');
      }
      if(mode==='image'&&payload.url)check(/^https?:\/\/[^\s]+$/i.test(payload.url),'请检查视频或文章链接。');
      if($('note').value.trim())payload.note=$('note').value;else delete payload.note;
      if(action!=='sound'&&voice)payload.voice=encode(voice);
      if(payload.voice&&$('transcribe').checked)payload.transcribe=true;
      else delete payload.transcribe;
      if(closed)return;
      await send({schema:1,mode,payload,collectedAt:existing?.collectedAt||new Date().toISOString()},draft);
      destroy();exit();
    }finally{busy=false;controls()}
  }
  $('save').onclick=safe(()=>finish(false));
  $('draft').onclick=safe(()=>finish(true));
  $('back').onclick=()=>{if(!busy){destroy();exit()}};
  controls();
  return destroy;
}
