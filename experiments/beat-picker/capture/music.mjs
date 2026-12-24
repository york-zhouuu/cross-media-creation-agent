import {localAudio} from '../sound/recorder.mjs';
const states={available:'可打开曲目页',unknown:'暂时无法核实',unavailable:'链接已失效'};
function parseTime(value){
  if(!value.trim())return null;
  if(!/^(?:\d+:)?\d+(?:\.\d{1,3})?$/.test(value))throw Error('请输入秒数或分:秒，例如 0:38。');
  const parts=value.split(':').map(Number);
  if(parts.length===2&&parts[1]>=60)throw Error('秒数应小于 60。');
  const n=Math.round((parts.length===1?parts[0]:parts[0]*60+parts[1])*1000);
  if(!Number.isSafeInteger(n))throw Error('时间点太大，请检查。');
  return n;
}
export async function music({$,page,tell,safe,call,submit,link,file,objectURL,encode}){
  const saved=page.record, song=page.original;
  $('heading').textContent=saved?(song.title||'QQ 音乐'):'留住歌里的这一刻';
  $('editor').innerHTML=`<label>QQ 音乐曲目链接<input id="url" type="url" placeholder="粘贴单曲或分享链接"></label>
  <div class="row"><button id="verify">检查链接</button><span id="check" class="hint"></span></div>
  <label id="keep" hidden><input type="checkbox" id="unknown"> 仍要保留这条未核实的出处</label>
  <div class="pair"><label>曲名（选填）<input id="title" maxlength="180"></label>
  <label>时间点（选填）<input id="time" placeholder="0:38"></label></div>
  <div id="source"></div>`;
  let checked;
  $('url').oninput=()=>{checked=null;$('check').textContent='';$('keep').hidden=true;$('unknown').checked=false};
  $('verify').onclick=safe(async()=>{
    const url=$('url').value.trim();
    $('verify').disabled=true;
    try{
      tell('正在检查曲目页…');
      checked=await call('verify',{url});
      if($('url').value.trim()!==url)return;
      $('check').textContent=states[checked.status];
      $('keep').hidden=saved||checked.status!=='unknown';
      $('unknown').checked=false;
      tell('这里保留出处和标记，试听请到 QQ 音乐。');
      if(saved)await submit({refresh:true});
    }finally{$('verify').disabled=false}
  });
  if(!saved){
    tell('先检查链接，再决定要不要留下。');
    return {payload(){
      const url=$('url').value.trim();
      if(!checked||checked.url!==url)throw Error('请先检查当前链接。');
      return {url,title:$('title').value.trim(),at_ms:parseTime($('time').value),keep_unknown:$('unknown').checked};
    }};
  }
  $('url').value=song.url;$('title').value=song.title||'';
  $('time').value=saved.at_ms==null?'':String(saved.at_ms/1000);
  for(const id of ['url','title','time'])$(id).readOnly=true;
  $('commentary').hidden=true;
  $('verify').textContent='重新检查';
  $('check').textContent=states[saved.verification.status];
  link(song.url,'去 QQ 音乐听原曲',$('source'));
  for(const a of saved.alignments||[]){
    const audio=document.createElement('audio');audio.controls=true;
    audio.src=objectURL(await file(a.local_asset));
    audio.onloadedmetadata=()=>{audio.currentTime=a.local_ms/1000};
    const label=document.createElement('p');label.textContent='本地音频 · '+a.local_ms/1000+' 秒';
    $('source').append(label,audio);
  }
  $('source').insertAdjacentHTML('beforeend',`<h2>补上同一版本的声音</h2>
    <label class="pick">选择本地声音<input type="file" accept=".wav,.mp3,.m4a" id="local"></label>
    <p class="hint">限 8 MiB。MP3、M4A 最长 170 秒，会转成 WAV 副本，请按副本位置确认。</p>
    <audio controls hidden id="compare"></audio>
    <label>本地对应时间<input id="localTime" placeholder="请输入本地秒数"></label>
    <button id="seek">从这里试听</button>
    <label><input id="match" type="checkbox" disabled> 已比较原曲，确认版本和时间点</label>`);
  $('save').textContent='确认关联';
  let current,listened=null;
  $('local').onchange=safe(async()=>{
    const selected=$('local').files[0];
    current=listened=null;$('match').checked=false;$('match').disabled=true;
    $('compare').pause();$('compare').hidden=true;
    if(!selected)return;
    const file=await localAudio(selected);
    if($('local').files[0]!==selected)return;
    current=file;$('compare').src=objectURL(current);$('compare').hidden=false;
  });
  $('localTime').oninput=()=>{listened=null;$('match').checked=false;$('match').disabled=true};
  $('seek').onclick=safe(async()=>{
    const ms=parseTime($('localTime').value);
    if(!current||ms==null||!(ms/1000<$('compare').duration))throw Error('请在本地声音范围内指定位置。');
    const selected=current;
    $('compare').currentTime=ms/1000;
    await $('compare').play();
    if(selected===current&&ms===parseTime($('localTime').value)){
      listened=ms;$('match').disabled=false;tell('正在试听，核对后请勾选确认。');
    }
  });
  return {async payload(){
    const ms=parseTime($('localTime').value);
    if(!current||ms==null||listened!==ms||!$('match').checked)throw Error('请先从对应位置试听，并确认版本。');
    if(current.size>8388608)throw Error('请选择 8 MiB 以内的 WAV 文件。');
    return {matched:true,listened:true,local_ms:ms,audio:encode(await current.arrayBuffer()),local_title:current.name};
  }};
}
