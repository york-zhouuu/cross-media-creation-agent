import {App} from "@modelcontextprotocol/ext-apps";
const tracks=__SOURCE_DATA__;
const $=id=>document.getElementById(id);
let idx=0, start=1000,end=9000,drag=null,loop=false,ctx,playing,frame,connected=false,pending=false,dirty=false,app,initResult=false;
const round=ms=>Math.round(ms/10)*10;
const seconds=ms=>(ms/1000).toFixed(2);
const clamp=(v,a,b)=>Math.max(a,Math.min(v,b));
const msg=(text,kind="")=>{ $("feedback").textContent=text;$("feedback").className="feedback "+kind };
const hint="拖动两端或输入秒数。点确认后，Codex 可以按素材 ID 读取选段。";
function album(i){
 const colors=i?["#ffe4c3","#ef9063","#bd482f"]:["#9ae1ca","#138477","#143d4a"];
 const pos=i?[7,14,24,38,58,86]:[7,35,55,69,79,86];
 return `<svg viewBox="0 0 94 94" aria-hidden="true"><rect width="94" height="94" fill="${colors[2]}"/><circle cx="${i?19:78}" cy="31" r="31" fill="${colors[1]}"/>${pos.map((x,j)=>`<path d="M${x} ${16+16*Math.sin(.8*j)} V77" stroke="${colors[0]}" stroke-width="3" stroke-linecap="round"/><circle cx="${x}" cy="${50-13*Math.cos(j*.9)}" r="3.4" fill="#fff4d9"/>`).join("")}</svg>`
}
$("tracks").innerHTML=tracks.map((t,i)=>`<button class="source" data-track="${i}">${album(i)}<span><b>${t.title}</b><small>${i?"先密后疏":"先疏后密"} · 12 秒</small></span><span class="dot"></span></button>`).join("");
function draw(){
 const t=tracks[idx];
 document.querySelectorAll("[data-track]").forEach((el,i)=>el.setAttribute("aria-pressed",String(i===idx)));
 const slats=Array.from({length:240},(_,i)=>{
  const peak=Math.max(...t.peaks.slice(i*5,i*5+5));
  const h=Math.max(2,peak*230);
  return `<rect x="${3*i}" y="${64-h/2}" width="2.4" height="${h}" rx="1.1"/>`
 }).join("");
 $("peaks").innerHTML=`<defs><clipPath id="range"><rect id="crop" y="0" width="720" height="128"/></clipPath><g id="slats">${slats}</g></defs>${[0,120,240,360,480,600,720].map(x=>`<path d="M${x} 1v126" stroke="#a2bcb7" opacity=".5" stroke-dasharray="3 6"/>`).join('')}<use href="#slats" fill="#95a8a5"/><use href="#slats" clip-path="url(#range)" fill="#07826d"/>`;
 update()
}
function update(){
 const t=tracks[idx],percent=n=>100*n/t.duration_ms+"%";
 $("left").style.left=percent(start);$("right").style.left=percent(end);
 $("fill").style.left=percent(start);$("fill").style.right=percent(t.duration_ms-end);
 $("crop").setAttribute('x',720*start/t.duration_ms);$("crop").setAttribute('width',720*(end-start)/t.duration_ms);
 for(const [id,ms,lo,hi] of [['left',start,0,end-10],['right',end,start+10,t.duration_ms]]){
  for(const [key,n] of Object.entries({min:lo,max:hi,now:ms}))$(id).setAttribute('aria-value'+key,String(n));
  $(id).setAttribute('aria-valuetext',seconds(ms)+' 秒')
 }
 $("start").value=seconds(start);$("end").value=seconds(end);
 const n=t.events.filter(v=>v>=start&&v<end).length;
 $("stats").textContent=`选中 ${seconds(end-start)} 秒　·　${n} 下鼓点`;
 $("confirm").disabled=!connected||pending;
}
function change(a,b){
 if(pending)return;
 stop();dirty=true;start=a;end=b;update();msg(connected?hint:"正在连接选段工具…")
}
function edge(k,val){
 k==='left'?change(clamp(round(val),0,end-10),end):change(start,clamp(round(val),start+10,tracks[idx].duration_ms))
}
function switchTrack(i){
 if(pending)return;
 idx=i;change(tracks[i].start_ms,tracks[i].end_ms);draw()
}
$("tracks").onclick=e=>{const b=e.target.closest("button");if(b)switchTrack(+b.dataset.track)};
$("full").onclick=()=>change(0,tracks[idx].duration_ms);
$("reset").onclick=()=>switchTrack(idx);
for(const [id,k]of [['start','left'],['end','right']]){
 $(id).onchange=()=>{const value=$(id).valueAsNumber*1000;
  if(!Number.isFinite(value)||value<0||value>tracks[idx].duration_ms||(id==='start'?value>=end:value<=start)){update();msg("起点要早于终点，且都要在原声范围内。","error");return}
  edge(k,value)
 };
 $(k).onkeydown=e=>{if(['ArrowLeft','ArrowRight','ArrowUp','ArrowDown'].includes(e.key)){e.preventDefault();edge(k,(k==='left'?start:end)+(['ArrowLeft','ArrowDown'].includes(e.key)?-1:1)*(e.shiftKey?500:10))}}
}
function timeAt(e){const box=$('wave').getBoundingClientRect();return round((e.clientX-box.left)*tracks[idx].duration_ms/box.width)}
$('wave').onpointerdown=e=>{
 if(pending)return;
 const at=timeAt(e);
 const side=e.target.dataset.drag||(e.target.id==='fill'?'pair':Math.abs(start-at)<Math.abs(end-at)?'left':'right');
 drag={side,at,start,end};$('wave').setPointerCapture(e.pointerId);
 if(side!=='pair')edge(side,at)
};
$('wave').onpointermove=e=>{
 if(!drag||pending)return;
 const v=timeAt(e);
 if(drag.side==='pair'){const dx=clamp(v-drag.at,-drag.start,tracks[idx].duration_ms-drag.end);change(drag.start+dx,drag.end+dx)}
 else edge(drag.side,v)
};
$('wave').onpointercancel=$('wave').onpointerup=$('wave').onlostpointercapture=()=>drag=null;
function stop(){
 cancelAnimationFrame(frame);
 if(playing){const old=playing;playing=null;old.onended=null;old.stop();old.disconnect()}
 $('cursor').style.display="none";$('listen').textContent="试听选段"
}
let loading=false;
$('listen').onclick=async()=>{
 if(playing){stop();return}
 if(loading)return;
 loading=true; const wanted=idx;
 try{
  ctx??=new AudioContext();await ctx.resume();
  const bytes=Uint8Array.from(atob(tracks[wanted].data),ch=>ch.charCodeAt(0));
  const buffer=await ctx.decodeAudioData(bytes.buffer);
  if(wanted!==idx)return;
  const s=ctx.createBufferSource();s.buffer=buffer;s.connect(ctx.destination);
  s.loop=loop;s.loopStart=start/1000;s.loopEnd=end/1000;
  const duration=(end-start)/1000,begin=ctx.currentTime;
  playing=s;s.onended=()=>{if(playing===s)stop()};
  if(loop)s.start(0,start/1000);else s.start(0,start/1000,duration);
  $('listen').textContent='停止试听';$('cursor').style.display='block';
  function tick(){if(playing!==s)return;const t=ctx.currentTime-begin;
   $('cursor').style.left=100*(start+1000*(s.loop?t%duration:Math.min(t,duration)))/tracks[idx].duration_ms+'%';frame=requestAnimationFrame(tick)}
  tick()
 }catch{stop();msg('无法播放，请检查当前客户端的声音权限。','error')}finally{loading=false}
};
$('loop').onclick=()=>{loop=!loop;$('loop').setAttribute('aria-pressed',String(loop));if(playing){stop();$('listen').click()}};
function initialize(sc){
 if(initResult||dirty)return;
 initResult=true;
 const last=sc?.selection,t=tracks.findIndex(r=>r.id===(sc?.track_id||last?.source_id));
 idx=t<0?0:t;
 [start,end]=last&&last.source_id===tracks[idx].id?[last.start_ms,last.end_ms]:[tracks[idx].start_ms,tracks[idx].end_ms];draw();
 if(last&&last.source_id===tracks[idx].id)msg('已恢复上次确认的选段。可以调整后重新确认。','ok')
}
$('confirm').onclick=async()=>{
 if(!connected||pending)return;
 stop();pending=true;update();msg('正在保存选段…');
 try{
  const values={track_id:tracks[idx].id,start_ms:start,end_ms:end};
  const res=await app.callServerTool({name:'save_beat_selection',arguments:values});
  const s=res.structuredContent?.selection;
  if(res.isError||!s||s.start_ms!==start||s.end_ms!==end||s.source_id!==values.track_id)throw Error('选段尚未确认，请重试');
  const saved=`已确认${s.title} · ${seconds(start)}–${seconds(end)} 秒 · ${s.beat_count} 下鼓点`;
  msg(saved+'。已写入通感，Codex 可读取。','ok');
  const state=s.selection_id;
  if(app.getHostCapabilities()?.updateModelContext){
   try{await app.updateModelContext({content:[{type:'text',text:saved+'。选段 ID '+state+'，可调用 read_beat_selection 核实。'}]})}catch{}
  }
 }catch(e){msg("保存未获确认，请重新读取或再试一次。","error")}
 finally{pending=false;update()}
};
draw();
async function connect(){
 app=new App({name:"Tonggan music",version:"1.0.0"},{});
 app.ontoolresult=r=>initialize(r.structuredContent);
 await app.connect();
 const name=app.getHostVersion()?.name;
 $('host').textContent=name==='tonggan-preview'?'本地 MCP Apps 预览':(name||'MCP Apps')+' · 已连接';
 connected=!!app.getHostCapabilities()?.serverTools;update();
 if(!connected)msg('当前宿主未开放工具回传。','error');
 else if(!initResult&&!dirty)msg(hint);
}
connect().catch(()=>{msg('请从支持 MCP Apps 的宿主打开，或使用本地预览。','error');$('host').textContent='等待宿主'});
