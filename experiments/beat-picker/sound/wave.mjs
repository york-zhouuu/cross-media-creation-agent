const $ = id=>document.getElementById(id);
const clamp=(x,a,b)=>Math.max(a,Math.min(x,b));
export const seconds = ms=>(ms/1000).toFixed(3).replace(/0$/,'');

export function waveform(message,validity,checkPlay){
  let left,right,duration,drag,loop=false,player,context,buf,frame,editable,locked=false;
  const percent=t=>100*t/duration+'%';
  function stop(){
    if(player){player.onended=null;player.stop();player.disconnect();player=null}
    cancelAnimationFrame(frame);
    $('cursor').hidden=true;
    $('play').textContent='试听选段';
  }
  function set(a,b,typing=false){
    stop();
    left=a;right=b;
    if(!typing){$('start').value=seconds(a);$('end').value=seconds(b)}
    $('length').textContent='选中 '+seconds(b-a)+' 秒';
    $('left').style.left=$('fill').style.left=percent(a);
    $('right').style.left=percent(b);
    $('fill').style.right=percent(duration-b);
    $('crop').setAttribute('x',720*a/duration);
    $('crop').setAttribute('width',720*(b-a)/duration);
    for(const [id,n,lo,hi] of [['left',a,0,b-1],['right',b,a+1,duration]]){
      const el=$(id);
      el.setAttribute('aria-valuenow',n);
      el.setAttribute('aria-valuemin',lo);
      el.setAttribute('aria-valuemax',hi);
      el.setAttribute('aria-valuetext',seconds(n)+' 秒');
    }
    validity(true);
  }
  function lock(value){
    locked=value;
    const frozen=!editable||locked;
    $('start').disabled=$('end').disabled=frozen;
    $('full').hidden=frozen;
    for(const edge of ['left','right'])$(edge).hidden=frozen;
    $('wave').style.pointerEvents=frozen?'none':'auto';
  }
  async function load(data,p,allow){
    stop();
    context??=new AudioContext();
    buf=await context.decodeAudioData(data);
    duration=p.duration_ms;
    editable=allow;
    // A discovery clip must revalidate every replay. Native looping bypasses the host.
    $('loop').hidden=$('loop').disabled=p.origin_ms!=null;
    if(p.origin_ms!=null){
      loop=false;
      $('loop').setAttribute('aria-pressed','false');
    }
    $('title').textContent=p.title;
    $('duration').textContent=p.origin_ms!=null
      ? '原声 '+seconds(p.origin_ms)+' – '+seconds(p.origin_ms+duration)+' 秒'
      : '全长 '+seconds(duration)+' 秒';
    $('start').max=$('end').max=duration/1000;
    const peaks=new Float32Array(240);
    for(let channel=0;channel<buf.numberOfChannels;channel++){
      const samples=buf.getChannelData(channel);
      for(let i=0;i<samples.length;i++){
        const j=Math.floor(i*240/samples.length);
        peaks[j]=Math.max(peaks[j],Math.abs(samples[i]));
      }
    }
    const gain=116/Math.max(.01,...peaks);
    $('peaks').innerHTML=Array.from(peaks,(v,i)=>{
      const h=Math.max(2,gain*v);
      return `<rect x="${i*3}" y="${64-h/2}" width="2.25" height="${h}" rx="1"/>`;
    }).join('');
    $('scale').innerHTML=Array.from({length:5},(_,i)=>'<span>'+Number((duration*i/4000).toFixed(2))+' s</span>').join('');
    $('sound').hidden=false;
    lock(false);
    set(p.start_ms??0,p.end_ms??duration);
  }
  function edge(id,at){
    if(locked||!editable)return;
    if(id==='left')set(clamp(at,0,right-1),right);
    else set(left,clamp(at,left+1,duration));
  }
  for(const id of ['start','end']){
    $(id).oninput=()=>{
      if(locked||!editable)return;
      const [a,b]=['start','end'].map(k=>Math.round($(k).valueAsNumber*1000));
      if(!$('start').validity.valid||!$('end').validity.valid||!(a>=0&&a<b&&b<=duration)){
        stop();validity(false);message('起点要早于终点，请在原声内输入，最多保留三位小数。',true);
        return;
      }
      set(a,b,true);
      message('可以先试听，再决定是否留下。');
    };
  }
  for(const id of ['left','right'])$(id).onkeydown=e=>{
    if(!['ArrowLeft','ArrowRight','ArrowUp','ArrowDown'].includes(e.key))return;
    e.preventDefault();
    edge(id,(id==='left'?left:right)+(['ArrowLeft','ArrowDown'].includes(e.key)?-1:1)*(e.shiftKey?100:1));
  };
  function time(e){
    const rect=$('wave').getBoundingClientRect();
    return Math.round((e.clientX-rect.left)*duration/rect.width);
  }
  $('wave').onpointerdown=e=>{
    if(locked||!editable)return;
    const at=time(e);
    const side=e.target.dataset.edge||(e.target.id==='fill'?'pair':Math.abs(left-at)<Math.abs(right-at)?'left':'right');
    drag={side,at,left,right};
    $('wave').setPointerCapture(e.pointerId);
    if(side!=='pair')edge(side,at);
  };
  $('wave').onpointermove=e=>{
    if(!drag||locked||!editable)return;
    if(drag.side==='pair'){
      const dx=clamp(time(e)-drag.at,-drag.left,duration-drag.right);
      set(drag.left+dx,drag.right+dx);
    }else edge(drag.side,time(e));
  };
  $('wave').onpointerup=$('wave').onpointercancel=$('wave').onlostpointercapture=()=>drag=null;
  $('full').onclick=()=>set(0,duration);
  $('loop').onclick=()=>{
    if($('loop').disabled)return;
    loop=!loop;$('loop').setAttribute('aria-pressed',String(loop));
    if(player){stop();$('play').click()}
  };
  $('play').onclick=async()=>{
    if(player)return stop();
    try{
      await context.resume();
      if(checkPlay && !(await checkPlay()))return;
      if(player||$('play').disabled)return;
      const node=context.createBufferSource();
      node.buffer=buf;node.connect(context.destination);
      node.loop=loop;node.loopStart=left/1000;node.loopEnd=right/1000;
      const started=context.currentTime;
      player=node;
      node.onended=()=>{if(player===node)stop()};
      if(loop)node.start(0,left/1000);else node.start(0,left/1000,(right-left)/1000);
      $('play').textContent='停止试听';$('cursor').hidden=false;
      function tick(){
        const t=(context.currentTime-started)*1000;
        $('cursor').style.left=percent(left+(loop?t%(right-left):Math.min(t,right-left)));
        frame=requestAnimationFrame(tick);
      }
      tick();
    }catch{stop();message('无法试听，请检查声音权限。',true)}
  };
  return {load,stop,lock,full:()=>set(0,duration),range:()=>({start_ms:left,end_ms:right}),destroy:()=>{stop();buf=null;context?.close();context=null}};
}
