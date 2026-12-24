const $=id=>document.getElementById(id);

// Preview and store the same local copy. Never re-encode an existing PCM WAV.
export async function localAudio(file){
  if(file.size>8388608)throw Error('文件过大，请选择 8 MiB 以内的短声音。');
  if(!/\.(mp3|m4a)$/i.test(file.name))return file;
  const audio=new Audio(),url=URL.createObjectURL(file);
  try{
    // Bound decoded memory before using Web Audio on a compressed file.
    const duration=await new Promise((resolve,reject)=>{
      const timer=setTimeout(()=>reject(Error('读取声音超时，请重新选择。')),10000);
      audio.onloadedmetadata=()=>{clearTimeout(timer);resolve(audio.duration)};
      audio.onerror=()=>{clearTimeout(timer);reject(Error('无法读取这段声音，请尝试导出 PCM WAV。'))};
      audio.preload='metadata';audio.src=url;
    });
    if(!Number.isFinite(duration)||duration>170)throw Error('请选择 170 秒以内的 MP3 或 M4A 片段。');
    const data=await wav(file).catch(()=>{throw Error('此浏览器无法转换这段声音，请尝试 PCM WAV。')});
    return new File([data],file.name+' · WAV 副本.wav',{type:'audio/wav'});
  }finally{
    audio.removeAttribute('src');URL.revokeObjectURL(url);
  }
}

async function wav(blob){
  const decoded=await new OfflineAudioContext(1,1,24000).decodeAudioData(await blob.arrayBuffer());
  const n=decoded.length;
  if(!n||n*2+44>8388608)throw Error('录音长度无效');
  const buffer=new ArrayBuffer(44+n*2), v=new DataView(buffer);
  const tag=(index,str)=>[...str].forEach((c,i)=>v.setUint8(index+i,c.charCodeAt(0)));
  const u16=(i,x)=>v.setUint16(i,x,true), u32=(i,x)=>v.setUint32(i,x,true);
  tag(0,'RIFF');u32(4,36+n*2);tag(8,'WAVEfmt ');u32(16,16);u16(20,1);u16(22,1);
  u32(24,decoded.sampleRate);u32(28,decoded.sampleRate*2);u16(32,2);u16(34,16);
  tag(36,'data');u32(40,n*2);
  const channels=Array.from({length:decoded.numberOfChannels},(_,i)=>decoded.getChannelData(i));
  for(let i=0;i<n;i++){
    let value=0;
    for(const samples of channels)value+=samples[i];
    v.setInt16(44+i*2,Math.max(-32768,Math.min(32767,Math.round(value*32768/channels.length))),true);
  }
  return buffer;
}

export function recorder({message,onRecording,stop,accept,onTake,onStart}){
  let current,take,url;
  function release(job){
    clearInterval(job.timer);
    for(const track of job.stream?.getTracks()||[])track.stop();
  }
  function reset(){
    const old=current;
    current=null;
    if(old){
      if(old.rec?.state==='recording')old.rec.stop();
      release(old);
    }
    if(url)URL.revokeObjectURL(url);
    url=take=null;
    onTake?.(null);
    $('take').pause();$('take').removeAttribute('src');
    $('review').hidden=true;
    $('timer').textContent='';
    $('rec').textContent='开始录音';
    $('rec').setAttribute('aria-pressed','false');
    onRecording(false);
  }
  function finish(job,interrupted){
    if(job!==current||job.ending)return;
    job.ending=true;
    job.interrupted=interrupted;
    if(job.rec?.state==='recording')job.rec.stop();
    release(job);
    $('rec').setAttribute('aria-pressed','false');
    $('rec').textContent='正在处理…';
  }
  function join(a,b){
    const out=new Uint8Array(a.byteLength+b.byteLength-44);
    if(out.length>8388608)throw Error('补录超出长度');
    out.set(new Uint8Array(a));out.set(new Uint8Array(b,44),a.byteLength);
    const header=new DataView(out.buffer);
    header.setUint32(4,out.length-8,true);header.setUint32(40,out.length-44,true);
    return out.buffer;
  }
  function preview(buffer){
    if(url)URL.revokeObjectURL(url);
    $('rec').setAttribute('aria-pressed','false');
    take=buffer;
    onTake?.(buffer);
    url=URL.createObjectURL(new Blob([take],{type:'audio/wav'}));
    $('take').src=url;
    $('review').hidden=false;
    $('accept').textContent=$('commentary').hidden?'收下录音':'留下口述';
    $('rec').textContent='重录';
    $('timer').textContent=((take.byteLength-44)/48000).toFixed(2)+' 秒';
  }
  async function review(job){
    release(job);
    if(job!==current)return;
    try{
      const buffer=await wav(new Blob(job.parts,{type:job.rec.mimeType}));
      if(job!==current)return;
      preview(job.prefix?join(job.prefix,buffer):buffer);
      message(job.interrupted?'录音中断，可以回听已录部分，再决定是否留下。':'先听一听，确认后才会保存。');
    }catch{
      if(job!==current)return;
      if(job.prefix)preview(job.prefix);else reset();
      message(job.prefix?'补录失败，已保留之前的录音。':'录音未能恢复，请重新录一段。',true);
    }finally{
      if(current===job){current=null;onRecording(false)}
    }
  }
  async function startRecording(append=false){
    if(current){
      if(current.rec)finish(current,false);
      else reset();
      return;
    }
    const prefix=append?take:null;
    if(!prefix)reset();else{$('take').pause();$('review').hidden=true}
    stop();
    const job=current={parts:[],prefix};
    onRecording(true);
    $('rec').textContent='放弃申请';
    message('请允许使用麦克风。');
    try{
      job.stream=await navigator.mediaDevices.getUserMedia({audio:true,video:false});
      if(job!==current){release(job);return}
      const rec=job.rec=new MediaRecorder(job.stream);
      rec.ondataavailable=e=>{if(e.data.size)job.parts.push(e.data)};
      rec.onstop=()=>review(job);
      rec.onerror=()=>finish(job,true);
      for(const track of job.stream.getTracks())track.onended=()=>finish(job,true);
      rec.start(250);
      const start=performance.now();
      onStart?.(start,Boolean(prefix));
      $('rec').textContent='停止录音';$('rec').setAttribute('aria-pressed','true');
      message(onTake?'正在录音，可以继续说。':$('commentary').hidden?'正在录下周围的声音。':'正在给上面这段声音录口述。');
      $('timer').textContent='0.0 秒';
      job.timer=setInterval(()=>{
        const seconds=(performance.now()-start)/1000;
        $('timer').textContent=seconds.toFixed(1)+' 秒';
        if(seconds>=120)finish(job,true);
      },100);
    }catch{
      if(job!==current)return;
      release(job);
      if(prefix){preview(prefix);current=null;onRecording(false)}else reset();
      const fallback=onTake?'可以继续保存或写一句。':$('commentary').hidden?'可以改选 WAV 文件。':'可以给原来的片段写一句。';
      message('麦克风未获授权或设备不可用。'+fallback,true);
    }
  }
  $('rec').onclick=()=>startRecording();
  if($('append'))$('append').onclick=()=>startRecording(true);
  $('discard').onclick=()=>{reset();message('试录已放弃，没有保存。')};
  $('accept').onclick=()=>{if(take){$('take').pause();accept(take)}};
  $('take').onplay=stop;
  return {reset};
}
